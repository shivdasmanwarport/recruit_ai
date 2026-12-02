import logging

from rank_bm25 import BM25Okapi

from recruit_ai.app.rag.chunker import create_resume_chunks
from recruit_ai.app.rag.vectorstore import get_vector_store

logger = logging.getLogger(__name__)


class HybridRetriever:

    def __init__(self, resume_dir: str):
        self.documents = create_resume_chunks(resume_dir)

        # BM25 index
        corpus = [
            document.page_content.lower().split()
            for document in self.documents
        ]

        self.bm25 = BM25Okapi(corpus)
        logger.info("BM25 index built over %d document(s)", len(self.documents))

        # Dense retriever
        self.vector_store = get_vector_store()

    def dense_search(self, query: str, k: int = 10):
        return self.vector_store.similarity_search(
            query,
            k=k,
        )

    def sparse_search(self, query: str, k: int = 10):
        tokenized_query = query.lower().split()

        scores = self.bm25.get_scores(tokenized_query)

        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True,
        )[:k]

        return [
            (self.documents[index], scores[index])
            for index in ranked_indices
        ]

    def search(
        self,
        query: str,
        k: int = 10,
        dense_k: int = 20,
        sparse_k: int = 20,
    ):
        dense_results = self.dense_search(
            query,
            k=dense_k,
        )

        sparse_results = self.sparse_search(
            query,
            k=sparse_k,
        )

        logger.info(
            "Hybrid search: %d dense and %d sparse result(s) before RRF",
            len(dense_results),
            len(sparse_results),
        )

        return self.rrf(
            dense_results,
            sparse_results,
            k=k,
        )

    @staticmethod
    def rrf(
        dense_results,
        sparse_results,
        k: int = 10,
        rrf_constant: int = 60,
    ):
        scores = {}
        documents = {}

        # Dense ranking
        for rank, document in enumerate(dense_results, start=1):

            candidate_id = document.metadata["candidate_id"]

            scores[candidate_id] = scores.get(candidate_id, 0) + (
                1 / (rrf_constant + rank)
            )

            documents[candidate_id] = document

        # Sparse ranking
        for rank, (document, _) in enumerate(
            sparse_results,
            start=1,
        ):

            candidate_id = document.metadata["candidate_id"]

            scores[candidate_id] = scores.get(candidate_id, 0) + (
                1 / (rrf_constant + rank)
            )

            documents[candidate_id] = document

        ranked_candidates = sorted(
            scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        results = []

        for candidate_id, score in ranked_candidates[:k]:

            document = documents[candidate_id]

            results.append({
                "candidate_id": candidate_id,
                "file_name": document.metadata["file_name"],
                "rrf_score": score,
                "resume_text": document.page_content,
            })

        return results


if __name__ == "__main__":

    retriever = HybridRetriever(
        "data/resumes"
    )

    query = "Machine learning engineer with Python and NLP"

    results = retriever.search(
        query,
        k=10,
    )

    for rank, candidate in enumerate(results, start=1):

        print("\n" + "=" * 60)
        print(f"Rank: {rank}")
        print(f"Candidate: {candidate['candidate_id']}")
        print(f"RRF Score: {candidate['rrf_score']}")
        print(f"File: {candidate['file_name']}")