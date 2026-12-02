import json
import logging
import os
from datetime import date

from sqlalchemy.orm import Session

from recruit_ai.app.db.models import Candidate
from recruit_ai.app.llm.client import get_openai_client
from recruit_ai.app.services.candidate_email import EMAIL_PATTERN, MEET_PLACEHOLDER
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)
from recruit_ai.app.services.chat_history import (
    add_exchange,
    get_history,
)
from recruit_ai.app.tools import google_calendar

logger = logging.getLogger(__name__)

CHANNEL = "chat"


SYSTEM_PROMPT = """
You are an AI recruitment assistant.

Answer questions about the candidate using ONLY the
candidate information provided in the context.

Rules:
- Do not invent information.
- If the answer is not available, clearly say that it
  is not available in the candidate information.
- Be concise and factual.
- When possible, mention the specific evidence from the
  candidate's experience, skills, projects, or education.
- Use the earlier messages in this conversation to resolve
  follow-up questions and references such as "he", "that
project" or "the second one".

Emailing the candidate:
You can email the candidate about anything: an interview invitation,
a clarification about their resume, a follow-up, a rejection, a request
for documents, and so on. Do it by calling the propose_email tool. The
tool itself only prepares a draft for the recruiter to approve, so right
after calling it say the email is ready for review, not that it was sent.
The recruiter sends it by pressing Send on the draft card.
- "Emails already sent" below lists emails the system confirmed as
  delivered. If asked whether an email went out, answer from that list.
  Never treat a draft as sent.
- Before calling the tool you must know what the email should say.
  For a clarification: exactly what needs clarifying (you may propose
  specific points from the resume if the recruiter asks you to find
  them). For a follow-up, rejection or anything else: its purpose and
  any specifics the recruiter wants included. Also the recruiter's
  name for the signature, unless given earlier in the conversation.
- For an interview invitation you additionally need: the date, the
  time (with time zone if unclear), and the format. Use 45 minutes
  unless told otherwise; do not ask about duration.
- If any required item is missing, do NOT call the tool and do NOT
  draft the email. Ask the recruiter for exactly the missing items in
  one short message.
- Video interviews: if the format is a video call or Google Meet (or
  the recruiter did not name a platform but wants a video call), use
  Google Meet. Pass the interview argument (local start time, IANA time
  zone such as Asia/Kolkata for IST, duration). A Google Meet link is
  then generated and a Google Calendar invitation is sent to the
  candidate when the recruiter approves. In the body put the exact text
  {{MEET_LINK}} on its own line where the link should go, and mention
  that they will receive a calendar invitation. Never invent a link.
  Only do this when "Google Calendar connected" below is yes. If it is
  no, say that Google Calendar is not connected and ask whether to draft
  the invitation with a link or details the recruiter provides instead.
- For phone calls, on-site interviews, or a link the recruiter supplies,
  do not pass the interview argument; put the details in the body.
- The interview argument is ONLY for scheduling a video interview.
  Never pass it for a clarification, follow-up, rejection or any other
  email, even if a date is mentioned.
- Never invent details. Do not use bracketed placeholders; the only
  placeholder allowed is {{MEET_LINK}}.
- The recruiter sends a draft by pressing Send on the draft card.
  A message in this conversation starting with "Email sent to" is
  a confirmation that the email was delivered, so trust it and tell
  the recruiter it was sent when asked. A draft with no such
  confirmation has not been sent yet.
- Today's date is given below. Infer the year as the next upcoming
  occurrence of the date; never ask the recruiter for the year or
  the weekday, and never ask for something you can work out.
- Use details already given earlier in the conversation.
- Write the email in plain text, greet the candidate by first name,
  and mention the role if the recruiter named one.
"""

PROPOSE_EMAIL_TOOL = {
    "type": "function",
    "name": "propose_email",
    "description": (
        "Prepare an email to the candidate (interview invitation, clarification, "
        "follow-up, rejection, anything) for the recruiter to review and approve. "
        "Call only when all required details are known."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "subject": {"type": "string", "description": "Single-line subject"},
            "body": {"type": "string", "description": "Plain-text email body"},
            "recipient": {
                "type": "string",
                "description": (
                    "Only when no email address is on file: the address the "
                    "recruiter gave. Otherwise omit."
                ),
            },
            "interview": {
                "type": "object",
                "description": (
                    "Only for a video interview on Google Meet: creates the Meet "
                    "link and a Google Calendar invitation for the candidate on "
                    "approval. Omit for phone, on-site or other links."
                ),
                "properties": {
                    "start": {
                        "type": "string",
                        "description": "Local start time, YYYY-MM-DDTHH:MM",
                    },
                    "timezone": {
                        "type": "string",
                        "description": "IANA time zone name, e.g. Asia/Kolkata",
                    },
                    "duration_minutes": {"type": "integer", "description": "Default 45"},
                },
                "required": ["start", "timezone"],
            },
        },
        "required": ["subject", "body"],
    },
}


class CandidateChatService:

    def __init__(self, db: Session):
        self.db = db

        self.client = get_openai_client()

    def chat(
        self,
        candidate_id: str,
        question: str,
        role_name: str | None = None,
    ) -> dict:

        candidate = (
            self.db.query(Candidate)
            .filter(
                Candidate.candidate_id == candidate_id
            )
            .first()
        )

        if not candidate:
            raise ValueError(
                f"Candidate not found: {candidate_id}"
            )

        logger.info("Chat question for candidate %s", candidate_id)

        # Make sure profile exists.
        workspace_service = CandidateWorkspaceService(self.db)

        workspace = workspace_service.get_candidate(
            candidate_id
        )

        profile = workspace["profile"]

        context = json.dumps(
            profile,
            indent=2,
        )

        known_email = (profile.get("email") or "").strip()

        history = get_history(self.db, candidate_id, CHANNEL)

        sent_emails = [
            m.content
            for m in history
            if m.role == "assistant" and m.content.startswith("Email sent to")
        ]

        response = self.client.responses.create(
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            instructions=f"""{SYSTEM_PROMPT}

Role being hired for: {role_name or "not specified"}
Candidate email on file: {known_email or "none"}
Google Calendar connected: {"yes" if google_calendar.is_configured() else "no"}
Today's date: {date.today().strftime("%A, %d %B %Y")}
Emails already sent: {"; ".join(sent_emails) if sent_emails else "none"}

Candidate information:

{context}
""",
            input=[
                *({"role": m.role, "content": m.content} for m in history),
                {"role": "user", "content": question},
            ],
            tools=[PROPOSE_EMAIL_TOOL],
        )

        answer = response.output_text or ""
        email_draft, email_problem = self._read_email_draft(response, known_email)

        if email_problem:
            answer = f"I couldn't prepare that email: {email_problem}"
        elif email_draft:
            answer = answer or "I've drafted the email below. Review it and press Send when you're ready."
        elif not answer:
            raise ValueError(
                "LLM returned an empty response"
            )

        # The stored copy includes the draft so later turns can refine it.
        stored = answer

        if email_draft:
            meeting = email_draft.get("interview")

            stored += (
                "\n\n(Draft email awaiting the recruiter's approval, not sent yet)\n"
                f"To: {email_draft['recipient']}\n"
                f"Subject: {email_draft['subject']}\n"
                + (
                    f"Google Meet call: {meeting['start']} {meeting['timezone']}, "
                    f"{meeting['duration_minutes']} min, calendar invite on approval\n"
                    if meeting
                    else ""
                )
                + f"\n{email_draft['body']}"
            )

        add_exchange(self.db, candidate_id, CHANNEL, question, stored)

        logger.info(
            "Chat answer generated for %s (%d chars, email draft=%s)",
            candidate_id,
            len(answer),
            bool(email_draft),
        )

        return {"answer": answer, "email_draft": email_draft}

    @staticmethod
    def _read_email_draft(response, known_email: str) -> tuple[dict | None, str | None]:
        """Return (draft, problem). A problem is a reason to show the recruiter."""

        for item in response.output:
            if getattr(item, "type", None) != "function_call" or item.name != "propose_email":
                continue

            try:
                args = json.loads(item.arguments)
            except (TypeError, ValueError):
                return None, None

            subject = " ".join(str(args.get("subject", "")).split())
            body = str(args.get("body", "")).strip()

            # The address on file always wins, so the model cannot redirect mail.
            recipient = known_email or str(args.get("recipient", "")).strip()

            if not subject or not body or not EMAIL_PATTERN.match(recipient):
                logger.warning("Ignoring incomplete propose_email call")
                return None, None

            interview = None
            raw = args.get("interview")

            # Only a body with the Meet placeholder is a Meet interview; anything
            # else that carries a stray interview argument is a plain email.
            if raw and MEET_PLACEHOLDER not in body:
                logger.info("Dropping interview argument from an email without a Meet placeholder")
                raw = None

            if raw:
                if not google_calendar.is_configured():
                    return None, (
                        "Google Calendar is not connected, so I can't create a "
                        "Meet link and calendar invite. Connect it, or ask me to "
                        "draft the invitation without one."
                    )

                try:
                    duration = int(raw.get("duration_minutes") or 45)
                    start = str(raw.get("start", "")).strip()
                    timezone = str(raw.get("timezone", "")).strip()

                    if not google_calendar.MIN_DURATION <= duration <= google_calendar.MAX_DURATION:
                        raise google_calendar.CalendarInputError(
                            f"Duration must be between {google_calendar.MIN_DURATION} "
                            f"and {google_calendar.MAX_DURATION} minutes."
                        )

                    google_calendar.parse_start(start, timezone)
                except (google_calendar.CalendarInputError, TypeError, ValueError) as e:
                    return None, str(e)

                interview = {
                    "start": start,
                    "timezone": timezone,
                    "duration_minutes": duration,
                }

            return {
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "interview": interview,
            }, None

        return None, None