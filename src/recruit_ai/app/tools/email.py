from langchain_core.tools import tool


@tool
def send_email(
    recipient: str,
    subject: str,
    body: str,
) -> dict:
    """Send an email to a candidate."""

    print("\n" + "=" * 60)
    print("EMAIL SENT")
    print("=" * 60)

    print(f"To: {recipient}")
    print(f"Subject: {subject}")
    print(f"Body:\n{body}")

    print("=" * 60)

    return {
        "status": "sent",
        "recipient": recipient,
        "subject": subject,
    }