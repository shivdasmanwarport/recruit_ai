from fastapi import FastAPI

from recruit_ai.app.db.database import init_db
from recruit_ai.app.logging_config import setup_logging


setup_logging()
init_db()

from recruit_ai.app.api.routes.search import router as search_router
from recruit_ai.app.api.routes.shortlist import router as shortlist_router
from recruit_ai.app.api.routes.candidates import router as candidates_router
from recruit_ai.app.api.routes.roles import router as roles_router


app = FastAPI(
    title="Recruit-AI",
    description="Agentic AI recruitment platform",
    version="0.1.0",
)

app.include_router(search_router)
app.include_router(shortlist_router)
app.include_router(candidates_router)
app.include_router(roles_router)


@app.get("/")
def root():
    return {
        "message": "Recruit-AI API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }