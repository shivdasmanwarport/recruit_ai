from langchain_chroma import Chroma

from recruit_ai.app.rag.embeddings import get_embeddings
from recruit_ai.app.rag.chunker import create_resume_chunks


PERSIST_DIRECTORY = "data/chroma"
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
        print("No resumes found.")
        return

    vector_store = get_vector_store()

    existing = vector_store.get()

    existing_ids = set(existing["ids"])

    new_documents = []
    new_ids = []

    for document in documents:
        candidate_id = document.metadata["candidate_id"]

        if candidate_id in existing_ids:
            print(f"Skipping existing candidate: {candidate_id}")
            continue

        new_documents.append(document)
        new_ids.append(candidate_id)

    if not new_documents:
        print("No new resumes to ingest.")
        return

    vector_store.add_documents(
        documents=new_documents,
        ids=new_ids,
    )

    print(f"Added {len(new_documents)} new resumes.")


if __name__ == "__main__":
    ingest_resumes("data/resumes")