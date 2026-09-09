import os
import json

from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

load_dotenv()


llm = AzureChatOpenAI(
    azure_deployment=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    temperature=0,
)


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

    return response.content