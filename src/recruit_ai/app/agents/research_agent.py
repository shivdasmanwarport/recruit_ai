import logging

from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.graph import MessagesState
from langchain_core.messages import SystemMessage

from recruit_ai.app.llm.client import get_chat_model
from recruit_ai.app.tools.github import get_github_user
from recruit_ai.app.tools.leetcode import get_leetcode_user
from recruit_ai.app.tools.linkedin import get_linkedin_profile


llm = get_chat_model()


tools = [
    get_github_user,
    get_leetcode_user,
    get_linkedin_profile,
]

llm_with_tools = llm.bind_tools(tools)

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """
You are an AI recruitment research assistant.

You can research candidates using external tools.

Available tools:

GitHub:
Use get_github_user when the recruiter asks about:
- GitHub profile
- repositories and projects
- followers
- public GitHub presence
- open-source work
It returns profile details plus the candidate's repositories
(description, language, stars, topics, last activity, and README
excerpts for top projects). Use the repositories to assess the
projects: what they do, technologies used, activity, and signals
like stars or forks. Say clearly when a repository is a fork or
has no description or README. Check repositories_error: if set,
explain that repository details could not be retrieved.

LeetCode:
Use get_leetcode_user when the recruiter asks about:
- LeetCode profile
- problems solved
- contest/ranking information
- coding activity

LinkedIn:
Use get_linkedin_profile when the recruiter asks about:
- LinkedIn profile
- work history, current role or career progression
- comparing the resume with LinkedIn
Pass the LinkedIn URL from the candidate information (it comes from
the resume). If there is no LinkedIn URL, say the resume does not list
one and ask the recruiter for it; never guess a URL.
Check the status field of the result:
- ok: summarize it, and compare it with the resume details you have
  (name, current role, employers, dates, education). Point out any
  mismatch, and treat a different name as a possible wrong match.
  Mention that the data comes from a licensed data provider and may
  be out of date, and that match_likelihood is the provider's
  confidence it is the right person.
- anything else: tell the recruiter plainly what the message says,
  and give the LinkedIn URL so they can open it themselves.
Never claim to have read the page directly from LinkedIn.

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
    logger.info("Research agent requested %d tool call(s)", len(response.tool_calls))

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