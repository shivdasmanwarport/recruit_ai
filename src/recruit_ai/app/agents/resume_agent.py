import json
import logging

from langchain_core.messages import SystemMessage, HumanMessage

from recruit_ai.app.llm.client import get_chat_model


llm = get_chat_model()

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """
You are an AI recruitment assistant specializing in resume analysis.

Answer the recruiter's question using ONLY the candidate information
provided in the context.

Rules:
- Do not invent information.
- Do not make assumptions that are not supported by the profile.
- If the information is unavailable, clearly say so.
- Be concise and factual.
- When possible, mention the relevant evidence from the candidate profile.
"""


def resume_agent(candidate_profile: dict, messages: list) -> str:
    logger.info("Resume agent handling conversation with %d message(s)", len(messages))

    context = json.dumps(candidate_profile, indent=2)

    prompt_messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(
            content=f"""
Candidate profile:

{context}

Use the conversation history below to understand the recruiter's
current question and any references such as "that", "which one",
"her previous experience", etc.

Conversation history:
"""
        ),
    ]

    prompt_messages.extend(messages)

    response = llm.invoke(prompt_messages)

    if not response.content:
        raise ValueError("LLM returned an empty response")

    logger.info("Resume agent produced an answer (%d chars)", len(str(response.content)))

    return response.content