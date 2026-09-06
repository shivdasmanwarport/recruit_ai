from langchain_core.messages import HumanMessage

from recruit_ai.app.agents.research_agent import research_graph


if __name__ == "__main__":

    result = research_graph.invoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Research the candidate's GitHub-shivdasmanwarport and LeetCode-vOUOYwhgLG presence."
                        "Tell me about their public technical activity."
                    )
                )
            ]
        }
    )

    print("\nFinal Answer")
    print("=" * 60)
    print(result["messages"][-1].content)