import re


def normalize_text(text: str) -> str:
    """
    Normalize extracted resume text while preserving
    meaningful line/section structure.
    """

    if not text:
        return ""

    # Normalize different newline styles
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Remove null characters
    text = text.replace("\x00", "")

    # Remove excessive spaces/tabs
    text = re.sub(r"[ \t]+", " ", text)

    # Remove spaces at the beginning/end of lines
    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    # Remove completely empty lines
    lines = [
        line
        for line in lines
        if line
    ]

    # Remove excessive repeated lines
    cleaned_lines = []

    previous_line = None

    for line in lines:

        if line == previous_line:
            continue

        cleaned_lines.append(line)
        previous_line = line

    text = "\n".join(cleaned_lines)

    # Prevent excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()

