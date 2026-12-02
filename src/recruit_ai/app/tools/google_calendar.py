import html
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"

MIN_DURATION = 15
MAX_DURATION = 480


class CalendarNotConfigured(Exception):
    """Google credentials are missing."""


class CalendarError(Exception):
    """Google rejected the request or could not be reached."""


class CalendarInputError(CalendarError):
    """The requested time, zone or duration is invalid."""


_token_lock = threading.Lock()
_token: dict = {"value": None, "expires_at": 0.0}


def is_configured() -> bool:
    return all(
        os.getenv(name)
        for name in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    )


def _access_token() -> str:
    if not is_configured():
        raise CalendarNotConfigured(
            "Google Calendar is not connected. Set GOOGLE_CLIENT_ID, "
            "GOOGLE_CLIENT_SECRET and GOOGLE_REFRESH_TOKEN in .env "
            "(run `python -m recruit_ai.app.tools.google_auth` to get the token)."
        )

    with _token_lock:
        if _token["value"] and time.time() < _token["expires_at"] - 60:
            return _token["value"]

        try:
            response = requests.post(
                TOKEN_URL,
                data={
                    "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                    "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                    "refresh_token": os.getenv("GOOGLE_REFRESH_TOKEN"),
                    "grant_type": "refresh_token",
                },
                timeout=20,
            )
        except requests.RequestException as e:
            raise CalendarError(f"Could not reach Google to sign in: {e}") from e

        body = response.json() if response.content else {}

        if response.status_code != 200:
            reason = body.get("error", response.status_code)
            logger.error("Google token refresh failed: %s", reason)

            if reason == "invalid_grant":
                raise CalendarError(
                    "Google access has expired or was revoked. Run "
                    "`python -m recruit_ai.app.tools.google_auth` again and "
                    "update GOOGLE_REFRESH_TOKEN."
                )

            raise CalendarError(f"Google rejected the stored credentials ({reason}).")

        _token["value"] = body["access_token"]
        _token["expires_at"] = time.time() + int(body.get("expires_in", 3600))

        return _token["value"]


def parse_start(start: str, timezone: str) -> tuple[datetime, ZoneInfo]:
    """Parse a local 'YYYY-MM-DDTHH:MM' time and an IANA zone, rejecting the past."""

    try:
        tz = ZoneInfo(timezone)
    except (KeyError, ValueError, OSError) as e:
        raise CalendarInputError(
            f"Unknown time zone {timezone!r}. Use an IANA name such as Asia/Kolkata."
        ) from e

    try:
        local = datetime.fromisoformat(start.strip())
    except ValueError as e:
        raise CalendarInputError(
            f"Invalid start time {start!r}. Use the local time as YYYY-MM-DDTHH:MM."
        ) from e

    if local.tzinfo is not None:
        raise CalendarInputError(
            "Give the start as local time without an offset, plus a separate time zone."
        )

    if local.replace(tzinfo=tz) <= datetime.now(tz):
        raise CalendarInputError("The interview start time is in the past.")

    return local.replace(second=0, microsecond=0), tz


def _meet_link(event: dict) -> str | None:
    if event.get("hangoutLink"):
        return event["hangoutLink"]

    for point in (event.get("conferenceData") or {}).get("entryPoints") or []:
        if point.get("entryPointType") == "video" and point.get("uri"):
            return point["uri"]

    return None


def create_interview_event(
    *,
    candidate_email: str,
    candidate_name: str,
    title: str,
    start: str,
    duration_minutes: int,
    timezone: str,
    description: str = "",
) -> dict:
    """Create a Google Calendar event with a Google Meet link and invite the candidate.

    Google emails the invitation and the event appears on the candidate's calendar.
    """

    if not MIN_DURATION <= duration_minutes <= MAX_DURATION:
        raise CalendarInputError(
            f"Duration must be between {MIN_DURATION} and {MAX_DURATION} minutes."
        )

    local_start, _ = parse_start(start, timezone)
    local_end = local_start + timedelta(minutes=duration_minutes)

    token = _access_token()
    calendar_id = quote(os.getenv("GOOGLE_CALENDAR_ID", "primary"), safe="")

    body = {
        "summary": title[:200],
        # The description may be rendered as HTML by Google Calendar.
        "description": html.escape(description[:2000]),
        "start": {"dateTime": local_start.isoformat(), "timeZone": timezone},
        "end": {"dateTime": local_end.isoformat(), "timeZone": timezone},
        "attendees": [
            {
                "email": candidate_email,
                **({"displayName": candidate_name} if candidate_name else {}),
            }
        ],
        "conferenceData": {
            "createRequest": {
                "requestId": uuid.uuid4().hex,
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
        "guestsCanSeeOtherGuests": False,
        "guestsCanInviteOthers": False,
    }

    headers = {"Authorization": f"Bearer {token}"}
    url = EVENTS_URL.format(calendar_id=calendar_id)

    try:
        response = requests.post(
            url,
            headers=headers,
            params={"conferenceDataVersion": 1, "sendUpdates": "all"},
            json=body,
            timeout=30,
        )
    except requests.RequestException as e:
        raise CalendarError(f"Could not reach Google Calendar: {e}") from e

    if response.status_code != 200:
        detail = ""

        try:
            detail = response.json().get("error", {}).get("message", "")
        except ValueError:
            pass

        logger.error("Calendar insert failed: %s %s", response.status_code, detail)

        if response.status_code in (401, 403):
            raise CalendarError(
                "Google refused to create the event. Check that the Google "
                "Calendar API is enabled and the authorised account may edit "
                f"this calendar. {detail}".strip()
            )

        raise CalendarError(f"Google Calendar error ({response.status_code}). {detail}".strip())

    event = response.json()
    meet_link = _meet_link(event)

    # Meet links are created asynchronously, so the first response can lack one.
    for _ in range(5):
        if meet_link:
            break

        time.sleep(1)

        try:
            fetched = requests.get(f"{url}/{quote(event['id'], safe='')}", headers=headers, params={"conferenceDataVersion": 1}, timeout=20)
            if fetched.status_code == 200:
                event = fetched.json()
                meet_link = _meet_link(event)
        except requests.RequestException:
            break

    if not meet_link:
        logger.warning("Event %s was created without a Meet link", event.get("id"))

    logger.info("Calendar event created for %s (meet=%s)", candidate_email, bool(meet_link))

    return {
        "event_id": event.get("id"),
        "calendar_link": event.get("htmlLink"),
        "meet_link": meet_link,
        "start": local_start.isoformat(),
        "end": local_end.isoformat(),
        "timezone": timezone,
        "duration_minutes": duration_minutes,
    }
