import json
import os

from openai import AzureOpenAI
from sqlalchemy.orm import Session

from recruit_ai.app.db.models import Candidate
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)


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
"""


class CandidateChatService:

    def __init__(self, db: Session):
        self.db = db

        self.client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        )

    def chat(
        self,
        candidate_id: str,
        question: str,
    ) -> str:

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

        response = self.client.chat.completions.create(
            model=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": f"""
Candidate information:

{context}

Recruiter's question:

{question}
""",
                },
            ],
        )

        answer = response.choices[0].message.content

        if not answer:
            raise ValueError(
                "LLM returned an empty response"
            )

        return answer