import logging

from recruit_ai.app.rag.hybrid_retriever import HybridRetriever
from recruit_ai.app.rag.reranker import ResumeReranker

logger = logging.getLogger(__name__)


class CandidateSearchService:

    def __init__(self, resume_dir: str):
        logger.info("Initializing candidate search from %s", resume_dir)
        self.retriever = HybridRetriever(resume_dir)
        self.reranker = ResumeReranker()

    def search(
        self,
        query: str,
        top_k: int = 5,
        retrieval_k: int = 20,
    ) -> list[dict]:

        candidates = self.retriever.search(
            query=query,
            k=retrieval_k,
        )

        logger.info("Retrieved %d candidates for reranking", len(candidates))

        reranked_candidates = self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k,
        )

        logger.info("Search complete: returning %d candidates", len(reranked_candidates))

        return reranked_candidates