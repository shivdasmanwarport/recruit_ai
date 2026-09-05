from fastapi import APIRouter
from pydantic import BaseModel

from recruit_ai.app.services.candidate_search import CandidateSearchService


router = APIRouter(prefix="/search", tags=["Search"])


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


search_service = CandidateSearchService(
    resume_dir="data/resumes"
)


@router.post("")
def search_candidates(request: SearchRequest):

    results = search_service.search(
        query=request.query,
        top_k=request.top_k,
        retrieval_k=20,
    )

    return {
        "query": request.query,
        "count": len(results),
        "candidates": results,
    }