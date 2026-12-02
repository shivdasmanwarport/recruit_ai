import logging

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from recruit_ai.app.llm.client import get_chat_model

logger = logging.getLogger(__name__)


MAX_RESUME_CHARS = 4000

RERANK_PROMPT = """You rank candidate resumes against a recruiter's query.
Score each candidate from 0.0 (not relevant) to 1.0 (strong match).
Return exactly one entry per candidate, using the candidate's index."""


class CandidateScore(BaseModel):
    index: int = Field(description="Index of the candidate in the input list")
    score: float = Field(description="Relevance to the query, 0.0 to 1.0")


class RerankResult(BaseModel):
    scores: list[CandidateScore]


class ResumeReranker:

    def __init__(self):
        self.llm = get_chat_model().with_structured_output(RerankResult)

    def rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int = 5,
    ) -> list[dict]:

        if not candidates:
            return []

        resume_blocks = [
            f"[{index}]\n{candidate['resume_text'][:MAX_RESUME_CHARS]}"
            for index, candidate in enumerate(candidates)
        ]

        result = self.llm.invoke([
            SystemMessage(content=RERANK_PROMPT),
            HumanMessage(content=(
                f"Query:\n{query}\n\nCandidates:\n\n"
                + "\n\n".join(resume_blocks)
            )),
        ])

        scores = {item.index: item.score for item in result.scores}
        logger.info("Received %d LLM score(s) for %d candidate(s)", len(scores), len(candidates))

        reranked = []

        for index, candidate in enumerate(candidates):
            candidate = candidate.copy()
            candidate["reranker_score"] = scores.get(index, 0.0)
            reranked.append(candidate)

        reranked.sort(
            key=lambda x: x["reranker_score"],
            reverse=True,
        )

        return reranked[:top_k]