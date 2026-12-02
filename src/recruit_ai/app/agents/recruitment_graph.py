import logging

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage

import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from recruit_ai.app.agents.supervisor import (
    RecruiterState,
    supervisor,
)


from recruit_ai.app.agents.research_agent import research_graph
from recruit_ai.app.agents.resume_agent import resume_agent as run_resume_agent

from recruit_ai.app.db.database import SessionLocal
from recruit_ai.app.services.candidate_workspace import (
    CandidateWorkspaceService,
)

logger = logging.getLogger(__name__)


def get_question(state: RecruiterState) -> str:
    return state["messages"][-1].content


def run_resume(state: RecruiterState):

    db = SessionLocal()

    try:
        workspace_service = CandidateWorkspaceService(db)

        workspace = workspace_service.get_candidate(
            state["candidate_id"]
        )

        question = get_question(state)

        logger.info("Running resume agent for candidate %s", state["candidate_id"])

        answer = run_resume_agent(
            candidate_profile=workspace["profile"],
            messages=state["messages"],
        )

        return {
            "messages": [
                {
                    "role": "assistant",
                    "content": answer,
                }
            ]
        }

    finally:
        db.close()


def run_research(state: RecruiterState):

    db = SessionLocal()

    try:
        workspace_service = CandidateWorkspaceService(db)

        workspace = workspace_service.get_candidate(
            state["candidate_id"]
        )

        profile = workspace["profile"]

        question = get_question(state)

        context = f"""
Candidate information:

{profile}

Recruiter's question:

{question}
"""

        result = research_graph.invoke(
            {
                "messages": [
                    HumanMessage(content=context)
                ]
            }
        )

        logger.info("Research agent finished for candidate %s", state["candidate_id"])

        final_message = result["messages"][-1]

        return {
            "messages": [final_message]
        }

    finally:
        db.close()


def run_action(state: RecruiterState):

    logger.info("Action agent selected (execution not yet implemented)")

    return {
        "messages": [
            {
                "role": "assistant",
                "content": "Action Agent selected. Action execution will be implemented next.",
            }
        ]
    }


def route_to_agent(state: RecruiterState):

    logger.info("Routing to %s", state["next_agent"])

    return state["next_agent"]


graph = StateGraph(RecruiterState)

graph.add_node("supervisor", supervisor)

graph.add_node(
    "resume_agent",
    run_resume,
)

graph.add_node(
    "research_agent",
    run_research,
)

graph.add_node(
    "action_agent",
    run_action,
)

graph.set_entry_point("supervisor")

graph.add_conditional_edges(
    "supervisor",
    route_to_agent,
    {
        "resume_agent": "resume_agent",
        "research_agent": "research_agent",
        "action_agent": "action_agent",
    },
)

graph.add_edge("resume_agent", END)
graph.add_edge("research_agent", END)
graph.add_edge("action_agent", END)

conn = sqlite3.connect(
    "data/recruit_ai_checkpoints.db",
    check_same_thread=False,
)

memory = SqliteSaver(conn)

recruitment_graph = graph.compile(
    checkpointer=memory
)