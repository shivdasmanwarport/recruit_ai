from langchain_core.tools import tool

from recruit_ai.app.tools.mailer import deliver_email


@tool
def send_email(
    recipient: str,
    subject: str,
    body: str,
) -> dict:
    """Send an email to a candidate."""

    deliver_email(recipient, subject, body)

    return {
        "status": "sent",
        "recipient": recipient,
        "subject": subject,
    }
