import logging

from fastapi import APIRouter
from pydantic import BaseModel

from recruit_ai.app.services.candidate_search import CandidateSearchService
from recruit_ai.app.services.candidate_workspace import RESUME_DIR


router = APIRouter(prefix="/search", tags=["Search"])
logger = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


search_service = CandidateSearchService(
    resume_dir=str(RESUME_DIR)
)


@router.post("")
def search_candidates(request: SearchRequest):

    logger.info("Search request received: top_k=%d query=%r", request.top_k, request.query)

    results = search_service.search(
        query=request.query,
        top_k=request.top_k,
        retrieval_k=20,
    )

    logger.info("Search returned %d candidates", len(results))

    return {
        "query": request.query,
        "count": len(results),
        "candidates": results,
    }