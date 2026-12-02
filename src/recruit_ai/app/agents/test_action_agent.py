from langchain_core.messages import HumanMessage
from langgraph.types import Command

from recruit_ai.app.agents.action_agent import action_graph


config = {
    "configurable": {
        "thread_id": "action_test_1"
    }
}


# -----------------------------
# FIRST INVOCATION
# -----------------------------

result = action_graph.invoke(
    {
        "messages": [
            HumanMessage(
                content="""
Send an email to candidate@example.com
asking them for their availability for an interview.
"""
            )
        ]
    },
    config=config,
)

print("\n" + "=" * 60)
print("FIRST INVOCATION")
print("=" * 60)

print(result)

print("\nINTERRUPT:")
print(result.get("__interrupt__"))


# -----------------------------
# SECOND INVOCATION
# -----------------------------

result = action_graph.invoke(
    Command(resume="approved"),
    config=config,
)

print("\n" + "=" * 60)
print("SECOND INVOCATION")
print("=" * 60)

print(result)