from langchain_core.messages import HumanMessage

from recruit_ai.app.agents.recruitment_graph import recruitment_graph


candidate_id = "16_Natalia_Ivanova_DatabaseAdministrator"

config = {
    "configurable": {
        "thread_id": "natalia_test_session_1"
    }
}


questions = [
    "What is this candidate's educational background?",
    "What database technologies has she worked with?",
    "Which of those technologies was she using in her previous experience?",
]


for question in questions:

    print("\n" + "=" * 70)
    print(f"Recruiter: {question}")

    result = recruitment_graph.invoke(
        {
            "candidate_id": candidate_id,
            "messages": [
                HumanMessage(content=question)
            ],
        },
        config=config,
    )

    print(f"Agent: {result['next_agent']}")
    print(f"Answer: {result['messages'][-1].content}")