import logging
from pathlib import Path

from langchain_chroma import Chroma

from recruit_ai.app.rag.embeddings import get_embeddings
from recruit_ai.app.rag.chunker import create_resume_chunks

logger = logging.getLogger(__name__)


# src/recruit_ai/data/chroma, independent of the process working directory.
PERSIST_DIRECTORY = str(Path(__file__).resolve().parents[2] / "data" / "chroma")
COLLECTION_NAME = "candidate_resumes"


def get_vector_store():
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=PERSIST_DIRECTORY,
    )


def ingest_resumes(resume_dir: str):
    documents = create_resume_chunks(resume_dir)

    if not documents:
        logger.warning("No resumes found in %s", resume_dir)
        return

    vector_store = get_vector_store()

    existing = vector_store.get()

    existing_ids = set(existing["ids"])

    new_documents = []
    new_ids = []

    for document in documents:
        candidate_id = document.metadata["candidate_id"]

        if candidate_id in existing_ids:
            logger.info("Skipping existing candidate: %s", candidate_id)
            continue

        new_documents.append(document)
        new_ids.append(candidate_id)

    if not new_documents:
        logger.info("No new resumes to ingest")
        return

    vector_store.add_documents(
        documents=new_documents,
        ids=new_ids,
    )

    logger.info("Added %d new resume(s) to vector store", len(new_documents))


if __name__ == "__main__":
    from recruit_ai.app.logging_config import setup_logging

    setup_logging()
    ingest_resumes("data/resumes")