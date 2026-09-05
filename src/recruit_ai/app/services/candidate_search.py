from recruit_ai.app.rag.hybrid_retriever import HybridRetriever
from recruit_ai.app.rag.reranker import ResumeReranker


class CandidateSearchService:

    def __init__(self, resume_dir: str):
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

        reranked_candidates = self.reranker.rerank(
            query=query,
            candidates=candidates,
            top_k=top_k,
        )

        return reranked_candidates