import json
import logging
import os
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from recruit_ai.app.llm.client import get_openai_client
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)
from recruit_ai.app.services.chat_history import add_message
from recruit_ai.app.tools import google_calendar
from recruit_ai.app.tools.mailer import EmailDeliveryError, deliver_email, is_configured

logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$")

# Where the generated Google Meet link goes in the message.
MEET_PLACEHOLDER = "{{MEET_LINK}}"

EMAIL_TYPES = {
    "interview": "an interview invitation",
    "clarification": "a request for clarification about something in the candidate's resume or application",
    "follow_up": "a follow-up message",
    "rejection": "a polite, respectful rejection that thanks them for their time",
    "other": "an email on the topic the recruiter describes",
}

DRAFT_PROMPT = """
You help a recruiter write an email to a candidate.

Return ONLY valid JSON: {"subject": "", "body": ""}

Rules:
- Professional, warm and concise. Plain text only, no Markdown.
- Greet the candidate by first name.
- The email is: {kind}.
- Use only the details the recruiter provides. Never invent details,
  dates, links, names, commitments or facts about the candidate.
- For anything the email normally needs but was not provided, write a
  clear bracketed placeholder such as [date and time] or [your name].
- Mention the role if one is given.
- For an interview invitation, ask the candidate to confirm availability
  by replying.
- For a clarification, state precisely what you need clarified and ask
  them to reply.
{meet_rule}
"""

MEET_RULE = """- A Google Meet video link is generated automatically when the email is
  sent. Put the exact text {{MEET_LINK}} on its own line where the link
  should appear. Do not invent a link. The interview is also added to
  the candidate's Google Calendar, so mention that they will receive a
  calendar invitation.
"""


class EmailError(ValueError):
    """Invalid email request."""


@dataclass
class Interview:
    """A scheduled call: local start time (YYYY-MM-DDTHH:MM), IANA zone and length."""

    start: str
    timezone: str
    duration_minutes: int = 45
    title: str = ""


class CandidateEmailService:

    def __init__(self, db: Session):
        self.db = db

    def _profile(self, candidate_id: str) -> dict:
        return CandidateWorkspaceService(self.db).get_candidate(
            candidate_id
        )["profile"]

    def draft(
        self,
        candidate_id: str,
        instructions: str,
        role_name: str | None,
        email_type: str = "other",
        interview: Interview | None = None,
    ) -> dict:
        profile = self._profile(candidate_id)

        kind = EMAIL_TYPES.get(email_type, EMAIL_TYPES["other"])

        details = f"""
Candidate name: {profile.get("name", "")}
Candidate current role: {profile.get("current_role", "")}
Role being hired for: {role_name or "not specified"}
"""

        if interview:
            details += (
                f"Interview: {interview.start} ({interview.timezone}), "
                f"{interview.duration_minutes} minutes, video call on Google Meet\n"
            )

        details += f"\nRecruiter's notes for the email:\n{instructions.strip() or 'none provided'}\n"

        response = get_openai_client().responses.create(
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            instructions=DRAFT_PROMPT.replace("{kind}", kind).replace(
                "{meet_rule}", MEET_RULE if interview else ""
            ),
            input=details,
        )

        content = response.output_text or ""

        # Models sometimes wrap the JSON in code fences.
        start, end = content.find("{"), content.rfind("}")

        if start == -1 or end <= start:
            raise ValueError("The model did not return an email draft")

        draft = json.loads(content[start : end + 1])

        body = str(draft.get("body", "")).strip()

        # Make sure the link has a home even if the model forgot the placeholder.
        if interview and MEET_PLACEHOLDER not in body:
            body += f"\n\nJoin the video call: {MEET_PLACEHOLDER}"

        logger.info("Email draft generated for %s (%s)", candidate_id, email_type)

        return {
            "recipient": profile.get("email") or "",
            "subject": str(draft.get("subject", "")).strip(),
            "body": body,
            "email_configured": is_configured(),
            "calendar_configured": google_calendar.is_configured(),
        }

    def send(
        self,
        candidate_id: str,
        recipient: str,
        subject: str,
        body: str,
        interview: Interview | None = None,
    ) -> dict:
        profile = self._profile(candidate_id)
        known = (profile.get("email") or "").strip()
        recipient = recipient.strip()

        # Only the candidate's own address is allowed, so the endpoint cannot
        # be used to send mail to arbitrary people.
        if known and recipient.lower() != known.lower():
            raise EmailError(
                "Recipient must match the candidate's email address"
            )

        if not EMAIL_PATTERN.match(recipient):
            raise EmailError("Enter a valid recipient email address")

        if "\r" in subject or "\n" in subject:
            raise EmailError("Subject must be a single line")

        subject = subject.strip()
        event = None

        if interview:
            # Check everything that can fail cheaply before contacting anyone.
            if not google_calendar.is_configured():
                raise google_calendar.CalendarNotConfigured(
                    "Google Calendar is not connected, so a Meet link and calendar "
                    "invite cannot be created. Connect it or send without the "
                    "calendar invite."
                )

            if not is_configured():
                raise EmailError(
                    "Email is not configured. Set the SMTP settings in .env."
                )

            google_calendar.parse_start(interview.start, interview.timezone)

            event = google_calendar.create_interview_event(
                candidate_email=recipient,
                candidate_name=profile.get("name") or "",
                title=interview.title or self._default_title(profile, subject),
                start=interview.start,
                duration_minutes=interview.duration_minutes,
                timezone=interview.timezone,
                description=f"Interview with {profile.get('name') or 'the candidate'}.",
            )

            link = event["meet_link"] or event["calendar_link"] or ""
            body = self._insert_link(body, link)

        try:
            deliver_email(recipient, subject, body)
        except Exception as e:
            if event:
                # The Google invitation (with the Meet link) already reached them.
                raise EmailDeliveryError(
                    "The calendar invite was created and Google has notified the "
                    f"candidate, but the email could not be sent: {e}"
                ) from e
            raise

        note = f"Email sent to {recipient} with subject: {subject} (delivered, approved by the recruiter)"

        if event:
            note += (
                f". Google Calendar invite with a Meet link was also sent for "
                f"{event['start']} {event['timezone']}"
            )

        # Lets the chat assistant know the message already went out.
        add_message(self.db, candidate_id, "chat", "assistant", note)

        return {"event": event}

    @staticmethod
    def _default_title(profile: dict, subject: str) -> str:
        name = profile.get("name") or "Candidate"
        return f"Interview: {name}"

    @staticmethod
    def _insert_link(body: str, link: str) -> str:
        if not link:
            # No link came back; do not leave a placeholder in a real email.
            return body.replace(MEET_PLACEHOLDER, "(the video link is in your Google Calendar invitation)")

        if MEET_PLACEHOLDER in body:
            return body.replace(MEET_PLACEHOLDER, link)

        return f"{body}\n\nJoin the video call: {link}"
