import io
import re

from pypdf import PdfReader

MAX_PAGES = 100
MAX_CHARS = 500_000


def clean(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # words hyphenated across PDF lines
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def extract(filename: str, raw: bytes) -> str:
    """Return clean text. PDF pages are separated by a form feed so citations can name the page."""
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > MAX_PAGES:
            raise ValueError(f"PDF has more than {MAX_PAGES} pages")
        text = "\f".join(clean(page.extract_text() or "") for page in reader.pages)
    else:
        text = clean(raw.decode("utf-8", errors="replace"))
    if not text.strip():
        raise ValueError("No readable text (scanned PDFs are not supported)")
    if len(text) > MAX_CHARS:
        raise ValueError("Document text is too long")
    return text
