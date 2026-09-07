from langchain_core.messages import HumanMessage

from recruit_ai.app.agents.recruitment_graph import (
    recruitment_graph,
)


candidate_id = "Neha Joshi"


questions = [
    "What Python experience does this candidate have?",
    "What projects has this candidate worked on?",
    "What is this candidate's educational background?",
    "Check this candidate's GitHub activity.",
]


for question in questions:

    print("\n" + "=" * 70)
    print("Question:", question)

    result = recruitment_graph.invoke(
        {
            "messages": [
                HumanMessage(content=question)
            ],
            "candidate_id": candidate_id,
        }
    )

    print("Selected Agent:", result["next_agent"])
    print("Answer:")
    print(result["messages"][-1].content)