from recruit_ai.app.rag.vectorstore import get_vector_store


def search_candidates(
    query: str,
    k: int = 5,
):
    vector_store = get_vector_store()

    results = vector_store.similarity_search_with_score(
        query,
        k=k,
    )

    candidates = []

    for document, score in results:
        candidates.append({
            "candidate_id": document.metadata["candidate_id"],
            "file_name": document.metadata["file_name"],
            "score": score,
            "resume_text": document.page_content,
        })

    return candidates


if __name__ == "__main__":
    query = "Java developer with Spring Boot experience and knowledge of microservices architecture."

    results = search_candidates(query, k=5)

    for i, candidate in enumerate(results, start=1):
        print(f"\n{'=' * 60}")
        print(f"Rank: {i}")
        print(f"Candidate: {candidate['candidate_id']}")
        print(f"Score: {candidate['score']}")
        print(f"File: {candidate['file_name']}")