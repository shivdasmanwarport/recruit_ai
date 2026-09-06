from langchain_core.messages import HumanMessage

from recruit_ai.app.agents.research_agent import research_graph


class ResearchService:

    def research(
        self,
        candidate_profile: dict,
        question: str,
    ) -> str:

        github_username = candidate_profile.get(
            "github_username",
            "",
        )

        context = f"""
Candidate information:

Name: {candidate_profile.get("name", "")}
Role: {candidate_profile.get("current_role", "")}
GitHub username: {github_username}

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

        return result["messages"][-1].content