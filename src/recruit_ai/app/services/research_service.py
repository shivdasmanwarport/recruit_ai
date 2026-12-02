import json
import logging

from langchain_core.messages import AIMessage, HumanMessage

from recruit_ai.app.agents.research_agent import research_graph
from recruit_ai.app.db.models import ChatMessage

logger = logging.getLogger(__name__)


class ResearchService:

    def research(
        self,
        candidate_profile: dict,
        question: str,
        history: list[ChatMessage] | None = None,
    ) -> str:

        github_username = candidate_profile.get(
            "github_username",
            "",
        )

        linkedin_url = candidate_profile.get("linkedin_url") or ""

        def resume_section(key: str) -> str:
            items = candidate_profile.get(key) or []
            return json.dumps(items, ensure_ascii=False)[:3000] if items else "none listed"

        context = f"""
Candidate information:

Name: {candidate_profile.get("name", "")}
Role: {candidate_profile.get("current_role", "")}
GitHub username: {github_username}
LinkedIn URL: {linkedin_url or "not listed on the resume"}
Resume experience: {resume_section("experience")}
Resume education: {resume_section("education")}

Recruiter's question:

{question}
"""

        logger.info("Running research graph (github_username=%r)", github_username)

        result = research_graph.invoke(
            {
                "messages": [
                    *(
                        HumanMessage(content=m.content)
                        if m.role == "user"
                        else AIMessage(content=m.content)
                        for m in history or []
                    ),
                    HumanMessage(content=context),
                ]
            }
        )

        return result["messages"][-1].content