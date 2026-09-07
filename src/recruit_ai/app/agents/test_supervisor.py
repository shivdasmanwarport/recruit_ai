from langchain_core.messages import HumanMessage

from recruit_ai.app.agents.recruitment_graph import (
    recruitment_graph,
)


if __name__ == "__main__":

    questions = [
        "What Python experience does this candidate have?",
        "Check this candidate's GitHub activity.",
        "Send this candidate an interview invitation.",
    ]

    for question in questions:

        print("\n" + "=" * 60)
        print(f"Question: {question}")
        print("=" * 60)

        result = recruitment_graph.invoke(
            {
                "messages": [
                    HumanMessage(
                        content=question
                    )
                ]
            }
        )

        print(
            "Selected Agent:",
            result["next_agent"],
        )

        print(
            "Response:",
            result["messages"][-1].content,
        )