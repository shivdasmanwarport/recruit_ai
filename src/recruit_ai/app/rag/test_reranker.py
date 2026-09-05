from recruit_ai.app.rag.hybrid_retriever import HybridRetriever
from recruit_ai.app.rag.reranker import ResumeReranker


if __name__ == "__main__":

    query = "Staff Backend Engineer with 8 years of experience"

    retriever = HybridRetriever("data/resumes")

    candidates = retriever.search(
        query,
        k=20,
    )

    print(f"Retrieved {len(candidates)} candidates")

    reranker = ResumeReranker()

    results = reranker.rerank(
        query=query,
        candidates=candidates,
        top_k=5,
    )

    for rank, candidate in enumerate(results, start=1):

        print("\n" + "=" * 60)
        print(f"Rank: {rank}")
        print(f"Candidate: {candidate['candidate_id']}")
        print(f"RRF Score: {candidate['rrf_score']:.4f}")
        print(
            f"Reranker Score: "
            f"{candidate['reranker_score']:.4f}"
        )
        print(f"File: {candidate['file_name']}")