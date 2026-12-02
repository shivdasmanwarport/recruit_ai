import logging

from langchain_core.messages import SystemMessage
from langgraph.graph import StateGraph, END, MessagesState
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt

from recruit_ai.app.llm.client import get_chat_model
from recruit_ai.app.tools.email import send_email
from recruit_ai.app.db.checkpoint import checkpointer

logger = logging.getLogger(__name__)


llm = get_chat_model()


tools = [send_email]

llm_with_tools = llm.bind_tools(
    tools,
    tool_choice="send_email",
)


SYSTEM_PROMPT = """
You are an AI recruitment action assistant.

You can perform actions requested by the recruiter.

Available action:

Email:
- Send an email to a candidate.

Important:
- When the recruiter asks you to send an email, you MUST call
  the send_email tool.
- Do NOT ask the recruiter for approval yourself.
- Do NOT just draft the email as a normal text response.
- LangGraph will handle the approval step before the tool executes.
- Use the information provided by the recruiter to populate:
  recipient, subject, and body.
- Do not invent missing candidate information.
"""


def action_agent(state: MessagesState):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT)
    ] + state["messages"]

    response = llm_with_tools.invoke(messages)
    logger.info("Action agent requested %d tool call(s)", len(response.tool_calls))

    return {
        "messages": [response]
    }

def execute_action(state: MessagesState):

    last_message = state["messages"][-1]

    tool_calls = last_message.tool_calls

    if not tool_calls:
        return {}

    tool_call = tool_calls[0]
    logger.info("Action pending recruiter approval: %s", tool_call["name"])

    approval = interrupt(
        {
            "type": "action_confirmation",
            "action": tool_call["name"],
            "arguments": tool_call["args"],
            "message": "Do you want to execute this action?",
        }
    )

    if approval != "approved":
        logger.info("Action rejected by recruiter: %s", tool_call["name"])
        return {
            "messages": [
                {
                    "role": "tool",
                    "content": "The recruiter rejected this action.",
                    "tool_call_id": tool_call["id"],
                }
            ]
        }

    logger.info("Action approved, executing: %s", tool_call["name"])

    return ToolNode(tools).invoke(state)
tool_node = ToolNode(tools)


def should_continue(state: MessagesState):

    last_message = state["messages"][-1]

    if last_message.tool_calls:
        return "tools"

    return END


graph = StateGraph(MessagesState)

graph.add_node("action_agent", action_agent)
graph.add_node("execute_action", execute_action)

graph.set_entry_point("action_agent")

graph.add_conditional_edges(
    "action_agent",
    should_continue,
    {
        "tools": "execute_action",
        END: END,
    },
)

graph.add_edge(
    "execute_action",
    END,
)

action_graph = graph.compile(
    checkpointer=checkpointer
)