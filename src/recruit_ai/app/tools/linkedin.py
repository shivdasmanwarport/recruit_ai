import logging
import os
import re

import requests
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()

logger = logging.getLogger(__name__)

PDL_ENRICH_URL = "https://api.peopledatalabs.com/v5/person/enrich"

# A URL match scores high; below this the record may be a different person.
MIN_LIKELIHOOD = 6

# Professional fields only; contact details are deliberately not requested.
DATA_INCLUDE = ",".join(
    [
        "full_name",
        "headline",
        "summary",
        "job_title",
        "job_company_name",
        "location_name",
        "industry",
        "inferred_years_experience",
        "skills",
        "experience",
        "education",
        "certifications",
        "languages",
        "linkedin_url",
    ]
)

MAX_SKILLS = 40
MAX_EXPERIENCE = 10
MAX_EDUCATION = 5

PROFILE_URL = re.compile(
    r"^(?:https?://)?(?:[a-z]{2,3}\.|www\.)?linkedin\.com/in/([A-Za-z0-9%_\-]{3,100})/?(?:[?#].*)?$",
    re.IGNORECASE,
)


def normalize_linkedin_url(url: str) -> str | None:
    """Canonical https://www.linkedin.com/in/<slug>, or None if not a profile URL."""

    match = PROFILE_URL.match((url or "").strip())

    if not match:
        return None

    return f"https://www.linkedin.com/in/{match.group(1)}"


def _name(value) -> str | None:
    if isinstance(value, dict):
        return value.get("name")

    return value


def _experience(item: dict) -> dict:
    locations = item.get("location_names") or []

    return {
        "title": _name(item.get("title")),
        "company": _name(item.get("company")),
        "start": item.get("start_date"),
        "end": item.get("end_date"),
        "current": bool(item.get("is_primary")) or item.get("end_date") is None,
        "location": locations[0] if locations else None,
        "summary": item.get("summary"),
    }


def _education(item: dict) -> dict:
    return {
        "school": _name(item.get("school")),
        "degrees": item.get("degrees") or [],
        "majors": item.get("majors") or [],
        "start": item.get("start_date"),
        "end": item.get("end_date"),
    }


def _result(status: str, linkedin_url: str | None, message: str, **extra) -> dict:
    return {
        "status": status,
        "linkedin_url": linkedin_url,
        "message": message,
        **extra,
    }


@tool
def get_linkedin_profile(linkedin_url: str) -> dict:
    """
    Retrieve a candidate's professional LinkedIn profile (headline, current
    role, experience, education, skills) from their LinkedIn URL, which is
    usually listed on the resume.

    Use this when the recruiter asks about the candidate's LinkedIn profile,
    work history, or wants to compare the resume with their LinkedIn.
    """

    canonical = normalize_linkedin_url(linkedin_url)

    if not canonical:
        logger.warning("Rejected non-profile LinkedIn URL: %r", linkedin_url)
        return _result(
            "invalid_url",
            None,
            "That is not a LinkedIn profile URL (expected linkedin.com/in/<name>).",
        )

    api_key = os.getenv("PDL_API_KEY")

    # LinkedIn blocks automated access, so profiles come from a licensed data
    # provider instead of scraping.
    if not api_key:
        logger.info("PDL_API_KEY not set; cannot fetch %s", canonical)
        return _result(
            "not_configured",
            canonical,
            "LinkedIn profile lookup is not set up on the server: PDL_API_KEY is "
            "missing. LinkedIn does not allow direct access, so the profile can "
            "be opened at the URL but not read automatically.",
        )

    logger.info("Fetching LinkedIn profile via People Data Labs for %s", canonical)

    try:
        response = requests.get(
            PDL_ENRICH_URL,
            headers={"X-Api-Key": api_key},
            params={
                "profile": canonical,
                "min_likelihood": MIN_LIKELIHOOD,
                "data_include": DATA_INCLUDE,
                "titlecase": "true",
            },
            timeout=20,
        )
    except requests.RequestException as e:
        logger.warning("LinkedIn data provider request failed: %s", e)
        return _result(
            "unavailable",
            canonical,
            "The LinkedIn data provider could not be reached. Try again later.",
        )

    if response.status_code == 404:
        return _result(
            "not_found",
            canonical,
            "The data provider has no confident match for this LinkedIn profile.",
        )

    if response.status_code in (401, 403):
        logger.error("LinkedIn data provider rejected the API key (%s)", response.status_code)
        return _result(
            "not_configured",
            canonical,
            "The LinkedIn data provider rejected the server's API key.",
        )

    if response.status_code == 402:
        return _result(
            "quota_exceeded",
            canonical,
            "The LinkedIn data provider account is out of credits.",
        )

    if response.status_code == 429:
        return _result(
            "rate_limited",
            canonical,
            "The LinkedIn data provider is rate limiting requests. Try again shortly.",
        )

    if response.status_code != 200:
        logger.warning("LinkedIn data provider returned %s", response.status_code)
        return _result(
            "unavailable",
            canonical,
            f"The LinkedIn data provider returned an unexpected error ({response.status_code}).",
        )

    payload = response.json()
    data = payload.get("data") or {}

    skills = data.get("skills") or []
    experience = data.get("experience") or []
    education = data.get("education") or []

    return _result(
        "ok",
        data.get("linkedin_url") or canonical,
        "Retrieved from a licensed data provider (People Data Labs), not directly "
        "from LinkedIn, so it can be out of date. Compare it with the resume.",
        match_likelihood=payload.get("likelihood"),
        full_name=data.get("full_name"),
        headline=data.get("headline"),
        summary=data.get("summary"),
        current_title=data.get("job_title"),
        current_company=data.get("job_company_name"),
        location=data.get("location_name"),
        industry=data.get("industry"),
        inferred_years_experience=data.get("inferred_years_experience"),
        skills=skills[:MAX_SKILLS],
        experience=[_experience(e) for e in experience[:MAX_EXPERIENCE]],
        education=[_education(e) for e in education[:MAX_EDUCATION]],
        certifications=[
            _name(c) for c in (data.get("certifications") or [])[:10]
        ],
        languages=[_name(lang) for lang in (data.get("languages") or [])[:10]],
    )
