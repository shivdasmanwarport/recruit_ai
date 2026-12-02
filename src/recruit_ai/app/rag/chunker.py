import logging
from pathlib import Path

from langchain_core.documents import Document

from recruit_ai.app.rag.loader import load_resumes
from recruit_ai.app.rag.normalizer import normalize_text

logger = logging.getLogger(__name__)


def create_resume_chunks(
    resume_dir: str,
) -> list[Document]:
    """
    Convert every resume into exactly ONE LangChain Document.

    1 resume = 1 chunk/document.
    """

    resumes = load_resumes(resume_dir)

    documents = []

    for resume in resumes:

        normalized_text = normalize_text(
            resume["text"]
        )

        # Skip empty resumes
        if not normalized_text:
            logger.warning("Skipping empty resume: %s", resume["file_name"])
            continue

        document = Document(
            page_content=normalized_text,
            metadata={
                "candidate_id": resume["candidate_id"],
                "file_name": resume["file_name"],
                "file_path": resume["file_path"],
                "document_type": "resume",
            },
        )

        documents.append(document)

    return documents


if __name__ == "__main__":

    RESUME_DIR = "data/resumes"

    documents = create_resume_chunks(
        RESUME_DIR
    )

    print("\n" + "=" * 60)
    print(f"Total resumes processed: {len(documents)}")
    print("=" * 60)

    for document in documents[:3]:

        print("\nCandidate ID:")
        print(document.metadata["candidate_id"])

        print("\nMetadata:")
        print(document.metadata)

        print("\nText preview:")
        print(document.page_content[:1000])

        print("\n" + "-" * 60)

