import json
import logging
import os

from recruit_ai.app.llm.client import get_openai_client

logger = logging.getLogger(__name__)


PROFILE_PROMPT = """
You are an expert recruitment assistant.

Extract a structured candidate profile from the resume below.

Return ONLY valid JSON.

The JSON must contain:

{
    "name": "",
    "email": "",
    "phone": "",
    "location": "",
    "current_role": "",
    "years_of_experience": 0,
    "github_username": "",
    "linkedin_url": "",
    "skills": [],
    "education": [],
    "experience": [],
    "projects": [],
    "certifications": []
}

Rules:
- Do not invent information.
- If information is unavailable, use an empty string, empty list, or 0.
- Preserve important technical skills exactly.
- Estimate years_of_experience only when it can reasonably be derived from the resume.
- Keep experience and projects concise.
"""


def extract_profile(resume_text: str) -> dict:
    logger.info("Extracting profile from resume text (%d chars)", len(resume_text))

    client = get_openai_client()

    response = client.responses.create(
        model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
        instructions=PROFILE_PROMPT,
        input=resume_text,
    )

    content = response.output_text

    if not content:
        raise ValueError("LLM returned an empty response")

    # Models sometimes wrap the JSON in code fences or add prose around it.
    start, end = content.find("{"), content.rfind("}")

    if start == -1 or end <= start:
        raise ValueError("LLM did not return a JSON profile")

    profile = json.loads(content[start : end + 1])
    logger.info("Profile extracted with %d top-level fields", len(profile))

    return profile