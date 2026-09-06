import os

from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.graph import MessagesState
from langchain_core.messages import SystemMessage

from recruit_ai.app.tools.github import get_github_user
from recruit_ai.app.tools.leetcode import get_leetcode_user


load_dotenv()


llm = AzureChatOpenAI(
    azure_deployment=os.getenv(
        "AZURE_OPENAI_CHAT_DEPLOYMENT"
    ),
    api_version=os.getenv(
        "AZURE_OPENAI_API_VERSION"
    ),
    azure_endpoint=os.getenv(
        "AZURE_OPENAI_ENDPOINT"
    ),
    api_key=os.getenv(
        "AZURE_OPENAI_API_KEY"
    ),
    temperature=0,
)


tools = [
    get_github_user,
    get_leetcode_user,
]

llm_with_tools = llm.bind_tools(tools)


SYSTEM_PROMPT = """
You are an AI recruitment research assistant.

You can research candidates using external tools.

Available tools:

GitHub:
Use get_github_user when the recruiter asks about:
- GitHub profile
- repositories
- followers
- public GitHub presence
- open-source work

LeetCode:
Use get_leetcode_user when the recruiter asks about:
- LeetCode profile
- problems solved
- contest/ranking information
- coding activity

Rules:
- Do not invent information.
- Use the appropriate tool when external information is required.
- Use multiple tools when the question requires information
  from multiple external sources.
- Base your answer on tool results.
- If information is unavailable, clearly say so.
- Do not claim that a candidate has a profile if the tool
  cannot find it.
"""


def research_agent(state: MessagesState):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT)
    ] + state["messages"]

    response = llm_with_tools.invoke(messages)

    return {
        "messages": [response]
    }


tool_node = ToolNode(tools)


def should_continue(state: MessagesState):

    last_message = state["messages"][-1]

    if last_message.tool_calls:
        return "tools"

    return END


graph = StateGraph(MessagesState)


graph.add_node(
    "research_agent",
    research_agent,
)

graph.add_node(
    "tools",
    tool_node,
)


graph.set_entry_point("research_agent")


graph.add_conditional_edges(
    "research_agent",
    should_continue,
    {
        "tools": "tools",
        END: END,
    },
)


graph.add_edge(
    "tools",
    "research_agent",
)


research_graph = graph.compile()