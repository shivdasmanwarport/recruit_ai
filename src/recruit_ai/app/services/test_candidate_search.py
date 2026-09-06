from recruit_ai.app.services.candidate_search import CandidateSearchService


if __name__ == "__main__":

    service = CandidateSearchService(
        resume_dir="data/resumes"
    )

    query = "Machine learning engineer with Python and NLP"

    results = service.search(
        query=query,
        top_k=5,
        retrieval_k=20,
    )

    for rank, candidate in enumerate(results, start=1):

        print("\n" + "=" * 60)
        print(f"Rank: {rank}")
        print(f"Candidate: {candidate['candidate_id']}")
        print(f"File: {candidate['file_name']}")
        print(f"RRF Score: {candidate['rrf_score']:.4f}")
        print(
            f"Reranker Score: "
            f"{candidate['reranker_score']:.4f}"
        )