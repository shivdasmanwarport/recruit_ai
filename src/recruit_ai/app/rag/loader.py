import logging
from pathlib import Path

from pypdf import PdfReader
from docx import Document as DocxDocument

logger = logging.getLogger(__name__)


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt"}


def extract_from_pdf(file_path: Path) -> str:
    """Extract text from a PDF file."""

    reader = PdfReader(str(file_path))

    pages = []

    for page in reader.pages:
        text = page.extract_text()

        if text:
            pages.append(text)

    return "\n".join(pages)


def extract_from_docx(file_path: Path) -> str:
    """Extract text from a DOCX file."""

    document = DocxDocument(str(file_path))

    paragraphs = []

    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            paragraphs.append(paragraph.text)

    return "\n".join(paragraphs)


def extract_from_txt(file_path: Path) -> str:
    """Read text from a TXT file."""

    return file_path.read_text(
        encoding="utf-8",
        errors="ignore"
    )


def extract_text(file_path: Path) -> str:
    """
    Extract text based on the file extension.
    """

    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_from_pdf(file_path)

    if extension in {".docx", ".doc"}:
        return extract_from_docx(file_path)

    if extension == ".txt":
        return extract_from_txt(file_path)

    raise ValueError(
        f"Unsupported file type: {file_path.suffix}"
    )


def load_resumes(resume_dir: str) -> list[dict]:
    """
    Load all supported resumes from a directory.

    Returns:
        [
            {
                "candidate_id": "...",
                "file_name": "...",
                "file_path": "...",
                "text": "..."
            }
        ]
    """

    directory = Path(resume_dir)

    if not directory.exists():
        raise FileNotFoundError(
            f"Resume directory does not exist: {directory}"
        )

    resumes = []

    for file_path in sorted(directory.iterdir()):

        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue

        try:
            text = extract_text(file_path)

            candidate_id = file_path.stem

            resumes.append({
                "candidate_id": candidate_id,
                "file_name": file_path.name,
                "file_path": str(file_path),
                "text": text,
            })

            logger.info("Loaded resume: %s", file_path.name)

        except Exception as e:
            logger.warning("Failed to process %s: %s", file_path.name, e)

    logger.info("Loaded %d resume(s) from %s", len(resumes), directory)

    return resumes

