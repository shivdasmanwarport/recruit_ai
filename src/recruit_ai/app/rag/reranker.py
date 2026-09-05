from sentence_transformers import CrossEncoder


class ResumeReranker:

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
    ):
        self.model = CrossEncoder(model_name)

    def rerank(
        self,
        query: str,
        candidates: list[dict],
        top_k: int = 5,
    ) -> list[dict]:

        pairs = [
            (query, candidate["resume_text"])
            for candidate in candidates
        ]

        scores = self.model.predict(pairs)

        reranked = []

        for candidate, score in zip(candidates, scores):
            candidate = candidate.copy()
            candidate["reranker_score"] = float(score)
            reranked.append(candidate)

        reranked.sort(
            key=lambda x: x["reranker_score"],
            reverse=True,
        )

        return reranked[:top_k]