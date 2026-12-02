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

    config = {
        "configurable": {
            "thread_id": "candidate_16_natalia_session_1"
        }
    }

    result = recruitment_graph.invoke(
        {
            "candidate_id": candidate_id,
            "messages": [
                HumanMessage(content=question)
            ],
        },
        config=config,
    )

    print("Selected Agent:", result["next_agent"])
    print("Answer:")
    print(result["messages"][-1].content)