"""MCP server exposing Recruit-AI to any MCP client (VS Code, Claude Desktop, ...).

Run over stdio (default):   python -m recruit_ai.app.mcp_server
Run over HTTP on localhost: python -m recruit_ai.app.mcp_server --transport streamable-http
"""

import argparse
import logging
import re
import threading
from contextlib import contextmanager
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from recruit_ai.app.logging_config import setup_logging

# Logging goes to stderr; stdout is reserved for the stdio protocol.
setup_logging()

from recruit_ai.app.db.database import SessionLocal, init_db
from recruit_ai.app.rag.loader import extract_text
from recruit_ai.app.services import roles as role_service
from recruit_ai.app.services.candidate_email import (
    CandidateEmailService,
    EmailError,
    Interview,
    MEET_PLACEHOLDER,
)
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
    RESUME_DIR,
    find_resume_file,
)
from recruit_ai.app.tools import google_calendar
from recruit_ai.app.tools.github import get_github_user
from recruit_ai.app.tools.leetcode import get_leetcode_user
from recruit_ai.app.tools.linkedin import (
    get_linkedin_profile as fetch_linkedin_profile,
    normalize_linkedin_url,
)
from recruit_ai.app.tools.mailer import (
    EmailDeliveryError,
    EmailNotConfigured,
    is_configured,
)

logger = logging.getLogger(__name__)

init_db()

INSTRUCTIONS = """
Recruit-AI helps a recruiter find, evaluate and contact candidates.

Typical flow: search_candidates -> get_candidate_profile (and optionally
get_github_profile / get_leetcode_profile / get_linkedin_profile) -> shortlist_candidates for a
role -> send_email_to_candidate.

Candidates are identified by candidate_id (the resume file name without its
extension), as returned by search_candidates.

Each role has its own shortlist; the same candidate can be shortlisted for
several roles independently. Use list_roles / create_role first.

send_email_to_candidate contacts a real person and cannot be undone. Always call
it first with confirm=false to get a preview, show the preview to the user,
and only call it again with confirm=true after the user explicitly approves.
Never invent details; ask the user for anything missing.
""".strip()

mcp = MCPServer(
    name="recruit-ai",
    title="Recruit-AI",
    version="0.1.0",
    instructions=INSTRUCTIONS,
)


@contextmanager
def db_session():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# Building the search index loads every resume, so do it on first use only.
_search_lock = threading.Lock()
_search_service = None


def _get_search_service():
    global _search_service

    with _search_lock:
        if _search_service is None:
            from recruit_ai.app.services.candidate_search import (
                CandidateSearchService,
            )

            _search_service = CandidateSearchService(
                resume_dir=str(RESUME_DIR)
            )

        return _search_service


CandidateId = Annotated[
    str,
    Field(
        min_length=1,
        max_length=200,
        description="Candidate id, as returned by search_candidates",
    ),
]

RoleRef = Annotated[
    str,
    Field(
        min_length=1,
        max_length=80,
        description="Role name or numeric role id (see list_roles)",
    ),
]


def _as_value_error(error: Exception) -> ToolError:
    # ToolError messages are shown to the model; other exceptions are hidden.
    return ToolError(str(error))


# ---------------------------------------------------------------- candidates


@mcp.tool(
    annotations=ToolAnnotations(
        title="Search candidates",
        read_only_hint=True,
        open_world_hint=False,
    ),
)
def search_candidates(
    query: Annotated[
        str,
        Field(
            min_length=1,
            max_length=500,
            description="Natural-language description of the ideal candidate",
        ),
    ],
    top_k: Annotated[
        int,
        Field(ge=1, le=20, description="How many candidates to return"),
    ] = 5,
) -> dict[str, Any]:
    """Search the resume database with hybrid (semantic + keyword) retrieval
    and reranking. Returns the best matches first, each with a short excerpt.
    Use get_candidate_profile for the full structured profile."""

    query = query.strip()

    if not query:
        raise ToolError("query cannot be empty")

    results = _get_search_service().search(
        query=query,
        top_k=top_k,
        retrieval_k=20,
    )

    return {
        "query": query,
        "count": len(results),
        "candidates": [
            {
                "candidate_id": r["candidate_id"],
                "file_name": r["file_name"],
                "relevance_score": round(float(r.get("reranker_score", 0)), 3),
                "excerpt": r["resume_text"][:500],
            }
            for r in results
        ],
    }


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get candidate profile",
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
def get_candidate_profile(candidate_id: CandidateId) -> dict[str, Any]:
    """Get a candidate's structured profile: contact details, skills,
    experience, projects, education and certifications. The first request for a
    candidate extracts the profile from the resume (takes a few seconds) and
    caches it."""

    with db_session() as db:
        try:
            return CandidateWorkspaceService(db).get_candidate(candidate_id)
        except (ValueError, FileNotFoundError) as e:
            raise _as_value_error(e) from e


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get resume text",
        read_only_hint=True,
        open_world_hint=False,
    ),
)
def get_resume_text(candidate_id: CandidateId) -> str:
    """Get the raw text of a candidate's resume, for details the structured
    profile may have left out."""

    resume = find_resume_file(candidate_id)

    if resume is None:
        raise ToolError(f"Candidate not found: {candidate_id}")

    text = extract_text(resume)
    limit = 30000

    if len(text) > limit:
        return text[:limit] + "\n\n[resume truncated]"

    return text


# --------------------------------------------------------- roles & shortlists


@mcp.tool(
    annotations=ToolAnnotations(
        title="List roles",
        read_only_hint=True,
        open_world_hint=False,
    ),
)
def list_roles() -> dict[str, Any]:
    """List the roles being hired for, with the number of shortlisted
    candidates in each."""

    with db_session() as db:
        return {"roles": role_service.list_roles(db)}


@mcp.tool(
    annotations=ToolAnnotations(
        title="Create role",
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=False,
    ),
)
def create_role(
    name: Annotated[
        str,
        Field(min_length=1, max_length=80, description="Role name, e.g. Senior GenAI Engineer"),
    ],
) -> dict[str, Any]:
    """Create a role. Each role keeps its own separate shortlist."""

    with db_session() as db:
        try:
            return role_service.create_role(db, name)
        except role_service.RoleError as e:
            raise _as_value_error(e) from e


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get role shortlist",
        read_only_hint=True,
        open_world_hint=False,
    ),
)
def get_role_shortlist(role: RoleRef) -> dict[str, Any]:
    """List the candidates shortlisted for one role."""

    with db_session() as db:
        try:
            found = role_service.find_role(db, role)

            return {
                "role": {"id": found.id, "name": found.name},
                "candidates": role_service.get_shortlist(db, found.id),
            }
        except role_service.RoleError as e:
            raise _as_value_error(e) from e


@mcp.tool(
    annotations=ToolAnnotations(
        title="Shortlist candidates",
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=True,
        open_world_hint=False,
    ),
)
def shortlist_candidates(
    role: RoleRef,
    candidate_ids: Annotated[
        list[str],
        Field(min_length=1, max_length=50, description="Candidate ids to add"),
    ],
) -> dict[str, Any]:
    """Add candidates to one role's shortlist. Shortlists are per role, so this
    does not affect any other role. Adding someone already shortlisted for the
    role is harmless."""

    with db_session() as db:
        try:
            found = role_service.find_role(db, role)

            entries, unknown = [], []

            for candidate_id in dict.fromkeys(candidate_ids):
                resume = find_resume_file(candidate_id)

                if resume is None:
                    unknown.append(candidate_id)
                else:
                    entries.append(
                        {"candidate_id": candidate_id, "file_name": resume.name}
                    )

            result = (
                role_service.add_to_shortlist(db, found.id, entries)
                if entries
                else {
                    "role_id": found.id,
                    "shortlisted": [],
                    "already_shortlisted": [],
                    "count": 0,
                }
            )
        except role_service.RoleError as e:
            raise _as_value_error(e) from e

    return {**result, "role": found.name, "unknown_candidate_ids": unknown}


# ------------------------------------------------------------ public research

GITHUB_USERNAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
LEETCODE_USERNAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get GitHub profile",
        read_only_hint=True,
        open_world_hint=True,
    ),
)
def get_github_profile(
    username: Annotated[str, Field(description="GitHub username")],
) -> dict[str, Any]:
    """Get a candidate's public GitHub presence: profile, top languages and
    their repositories (description, stars, last activity, README excerpts)."""

    username = username.strip()

    if not GITHUB_USERNAME.match(username):
        raise ToolError(f"Not a valid GitHub username: {username!r}")

    return get_github_user.invoke({"username": username})


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get LeetCode profile",
        read_only_hint=True,
        open_world_hint=True,
    ),
)
def get_leetcode_profile(
    username: Annotated[str, Field(description="LeetCode username")],
) -> dict[str, Any]:
    """Get a candidate's public LeetCode stats: ranking and problems solved by
    difficulty."""

    username = username.strip()

    if not LEETCODE_USERNAME.match(username):
        raise ToolError(f"Not a valid LeetCode username: {username!r}")

    return get_leetcode_user.invoke({"username": username})


@mcp.tool(
    annotations=ToolAnnotations(
        title="Get LinkedIn profile",
        read_only_hint=True,
        open_world_hint=True,
    ),
)
def get_linkedin_profile(
    linkedin_url: Annotated[
        str,
        Field(
            max_length=300,
            description="LinkedIn profile URL, e.g. linkedin.com/in/name (listed in get_candidate_profile)",
        ),
    ],
) -> dict[str, Any]:
    """Get a candidate's LinkedIn headline, current role, experience, education
    and skills from a licensed data provider (LinkedIn blocks direct access).
    Check the status field: anything other than ok means nothing was retrieved
    and message says why. Data may be out of date, so compare it with the
    resume."""

    if not normalize_linkedin_url(linkedin_url):
        raise ToolError("Not a LinkedIn profile URL (expected linkedin.com/in/<name>)")

    return fetch_linkedin_profile.invoke({"linkedin_url": linkedin_url})


# --------------------------------------------------------------------- email


@mcp.tool(
    annotations=ToolAnnotations(
        title="Send email to candidate",
        read_only_hint=False,
        destructive_hint=True,
        idempotent_hint=False,
        open_world_hint=True,
    ),
)
def send_email_to_candidate(
    candidate_id: CandidateId,
    subject: Annotated[
        str,
        Field(min_length=1, max_length=200, description="Single-line subject"),
    ],
    body: Annotated[
        str,
        Field(
            min_length=1,
            max_length=10000,
            description=(
                "Plain-text message. With interview set, put the exact text "
                "{{MEET_LINK}} where the Google Meet link should go."
            ),
        ),
    ],
    confirm: Annotated[
        bool,
        Field(
            description=(
                "false returns a preview and sends nothing. Set true only after "
                "the user has seen the preview and explicitly approved it."
            )
        ),
    ] = False,
    interview_start: Annotated[
        str | None,
        Field(
            max_length=25,
            description=(
                "Only for a video interview: local start time as "
                "YYYY-MM-DDTHH:MM. Creates a Google Meet link and sends the "
                "candidate a Google Calendar invitation. Needs interview_timezone."
            ),
        ),
    ] = None,
    interview_timezone: Annotated[
        str | None,
        Field(
            max_length=64,
            description="IANA time zone for interview_start, e.g. Asia/Kolkata",
        ),
    ] = None,
    interview_minutes: Annotated[
        int,
        Field(ge=15, le=480, description="Interview length in minutes"),
    ] = 45,
    recipient: Annotated[
        str | None,
        Field(
            max_length=254,
            description=(
                "Only for candidates with no email on file; otherwise the "
                "address from their profile is always used."
            ),
        ),
    ] = None,
) -> dict[str, Any]:
    """Email a candidate about anything: an interview invitation, a clarification,
    a follow-up, a rejection, a request for documents. SENDS A REAL EMAIL AND
    CANNOT BE UNDONE when confirm is true; with confirm=false it only returns a
    preview. The email goes to the address in the candidate's profile.

    For a video interview, also set interview_start and interview_timezone: on
    confirm=true a Google Meet link is created and put into the email in place of
    {{MEET_LINK}}, and Google sends the candidate a calendar invitation so the
    interview appears on their Google Calendar. Requires Google Calendar to be
    connected (the preview says whether it is)."""

    subject = subject.strip()

    if "\r" in subject or "\n" in subject:
        raise ToolError("Subject must be a single line")

    if not body.strip():
        raise ToolError("Body cannot be empty")

    interview = None

    if interview_start or interview_timezone:
        if not (interview_start and interview_timezone):
            raise ToolError(
                "Give both interview_start (YYYY-MM-DDTHH:MM) and interview_timezone."
            )

        try:
            google_calendar.parse_start(interview_start, interview_timezone)
        except google_calendar.CalendarInputError as e:
            raise _as_value_error(e) from e

        interview = Interview(
            start=interview_start,
            timezone=interview_timezone,
            duration_minutes=interview_minutes,
        )

    with db_session() as db:
        try:
            profile = CandidateWorkspaceService(db).get_candidate(
                candidate_id
            )["profile"]
        except (ValueError, FileNotFoundError) as e:
            raise _as_value_error(e) from e

        on_file = (profile.get("email") or "").strip()
        to = on_file or (recipient or "").strip()

        if not to:
            raise ToolError(
                "No email address on file for this candidate. "
                "Ask the user for one and pass it as recipient."
            )

        if not confirm:
            preview = {
                "status": "preview",
                "sent": False,
                "to": to,
                "subject": subject,
                "body": body,
                "email_configured": is_configured(),
                "next_step": (
                    "Show this preview to the user. If they approve, call "
                    "send_email_to_candidate again with the same arguments and "
                    "confirm=true."
                ),
            }

            if interview:
                preview["google_meet_invite"] = {
                    "start": interview.start,
                    "timezone": interview.timezone,
                    "duration_minutes": interview.duration_minutes,
                    "calendar_connected": google_calendar.is_configured(),
                    "has_meet_link_placeholder": MEET_PLACEHOLDER in body,
                    "note": (
                        "On confirm a Meet link is created and Google emails the "
                        "candidate a calendar invitation."
                    ),
                }

            return preview

        try:
            result = CandidateEmailService(db).send(
                candidate_id, to, subject, body, interview
            )
        except (
            EmailError,
            EmailNotConfigured,
            EmailDeliveryError,
            google_calendar.CalendarError,
            google_calendar.CalendarNotConfigured,
        ) as e:
            raise _as_value_error(e) from e

    logger.info("Email sent to %s via MCP (meet=%s)", to, bool(interview))

    response = {"status": "sent", "sent": True, "to": to, "subject": subject}

    if result["event"]:
        response["google_calendar"] = {
            "meet_link": result["event"]["meet_link"],
            "calendar_link": result["event"]["calendar_link"],
            "start": result["event"]["start"],
            "timezone": result["event"]["timezone"],
        }

    return response


# ------------------------------------------------------------------- prompts


@mcp.prompt(
    title="Screen candidates for a role",
    description="Find, compare and recommend candidates for a role.",
)
def screen_candidates_for_role(
    role_description: str,
    shortlist_role: str = "",
    count: int = 5,
) -> str:
    target = (
        f"Then, after I approve, shortlist the ones I pick for the role "
        f'"{shortlist_role}".'
        if shortlist_role
        else "Then ask me which role to shortlist the ones I pick for."
    )

    return (
        f"Find the best {count} candidates for this role:\n\n"
        f"{role_description}\n\n"
        "Use search_candidates, then get_candidate_profile for each strong "
        "match, and get_github_profile where a GitHub username is listed. "
        "Compare them on the skills and experience the role needs, using only "
        "evidence from their profiles. Present a short ranked comparison with "
        "strengths and gaps for each, and recommend who to shortlist. "
        "Do not shortlist anyone yet. " + target
    )


@mcp.prompt(
    title="Schedule an interview",
    description="Draft an interview invitation with a Google Meet link and calendar invite, and send it after approval.",
)
def schedule_interview(candidate_id: str, details: str = "") -> str:
    return (
        f"Schedule an interview with candidate {candidate_id}.\n\n"
        f"Details so far: {details or 'none'}\n\n"
        "First call get_candidate_profile. An interview needs the date, the "
        "time with time zone, and my name for the signature. Ask me for "
        "anything that is missing; do not guess. Use a Google Meet video call "
        "unless I say otherwise: write a short, warm plain-text email with the "
        f"exact text {MEET_PLACEHOLDER} on its own line where the link goes, and call "
        "send_email_to_candidate with interview_start (YYYY-MM-DDTHH:MM), "
        "interview_timezone (IANA name) and confirm=false to preview. Show me "
        "the preview and wait. Only call it again with confirm=true after I "
        "explicitly approve; that creates the Meet link and sends the candidate "
        "a Google Calendar invitation."
    )


@mcp.prompt(
    title="Email a candidate",
    description="Write and send any email to a candidate (clarification, follow-up, rejection...) after approval.",
)
def email_candidate(candidate_id: str, purpose: str) -> str:
    return (
        f"Email candidate {candidate_id}. Purpose: {purpose}\n\n"
        "First call get_candidate_profile, and get_resume_text if you need to "
        "point to specifics in the resume. If you do not know enough to write "
        "the email (for example what exactly to clarify) or my name for the "
        "signature, ask me. Never invent details. Write a short, professional "
        "plain-text email and call send_email_to_candidate with confirm=false "
        "to preview it. Show me the preview and wait. Only call it again with "
        "confirm=true after I explicitly approve."
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="recruit-ai-mcp",
        description="Recruit-AI MCP server",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    if args.transport == "stdio":
        mcp.run("stdio")
        return

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        logger.warning(
            "Listening on %s without authentication: anyone who can reach this "
            "port can search candidates and send email.",
            args.host,
        )

    mcp.run(args.transport, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
