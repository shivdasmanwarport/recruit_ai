import os
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel
from langchain_openai import AzureChatOpenAI
from langchain_core.messages import SystemMessage
from langgraph.graph import MessagesState

load_dotenv()


llm = AzureChatOpenAI(
    azure_deployment=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    temperature=0,
)


class SupervisorDecision(BaseModel):
    next_agent: Literal[
        "resume_agent",
        "research_agent",
        "action_agent",
    ]


structured_llm = llm.with_structured_output(SupervisorDecision)


SUPERVISOR_PROMPT = """
You are the supervisor of an AI recruitment assistant.

Your job is ONLY to decide which specialist agent should handle
the recruiter's request.

Available agents:

resume_agent:
- Questions about the candidate's resume
- Skills
- Experience
- Education
- Projects
- Certifications
- Other information already available in the candidate profile

research_agent:
- External research about the candidate
- GitHub
- LeetCode
- LinkedIn
- Public technical profiles
- Other external information

action_agent:
- Sending emails
- Scheduling interviews
- Updating candidate status
- Other actions that cause side effects

Rules:
- Do not answer the recruiter.
- Select exactly one specialist.
"""


class RecruiterState(MessagesState):
    candidate_id: str
    next_agent: Literal[
        "resume_agent",
        "research_agent",
        "action_agent",
    ]


def supervisor(state: RecruiterState):
    messages = [
        SystemMessage(content=SUPERVISOR_PROMPT)
    ] + state["messages"]

    decision = structured_llm.invoke(messages)

    return {
        "next_agent": decision.next_agent
    }