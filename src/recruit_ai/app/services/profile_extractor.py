import json
import os

from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()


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


def get_azure_client() -> AzureOpenAI:
    return AzureOpenAI(
        api_key=os.getenv("AZURE_OPENAI_API_KEY"),
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
        azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    )


def extract_profile(resume_text: str) -> dict:
    client = get_azure_client()

    response = client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
        messages=[
            {
                "role": "system",
                "content": PROFILE_PROMPT,
            },
            {
                "role": "user",
                "content": resume_text,
            },
        ],
        temperature=0,
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError("LLM returned an empty response")

    return json.loads(content)