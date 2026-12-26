
"""Split documents by heading and sentence with character-based overlap."""

import re
from dataclasses import dataclass


@dataclass
class Chunk:
    section: str
    text: str
    page: int | None = None


def _pieces(block: str, size: int) -> list[str]:
    out = []

    for sentence in re.split(r"(?<=[.!?])\s+|\n", block):
        sentence = sentence.strip()

        while len(sentence) > size:
            cut = sentence.rfind(" ", 0, size)
            cut = cut if cut > 0 else size
            out.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()

        if sentence:
            out.append(sentence)

    return out


def _overlap_tail(text: str, overlap: int) -> str:
    if overlap == 0:
        return ""

    tail = text[-overlap:]

    # Avoid starting in the middle of a word.
    first_space = tail.find(" ")
    if first_space != -1:
        tail = tail[first_space + 1:]

    return tail.strip()


def chunk(
    text: str,
    size: int = 700,
    overlap: int = 100
) -> list[Chunk]:

    if size <= 0:
        raise ValueError("Chunk size must be positive")

    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than chunk size")

    chunks: list[Chunk] = []
    pages = text.split("\f")

    for page_index, page_text in enumerate(pages, 1):
        page_number = page_index if len(pages) > 1 else None
        section = "Overview"
        buffer = ""

        def save_buffer():
            if buffer.strip():
                chunks.append(
                    Chunk(section, buffer.strip(), page_number)
                )

        blocks = re.split(r"\n\s*\n+", page_text)

        for block in blocks:
            block = block.strip()

            if not block:
                continue

            if block.startswith("#"):
                save_buffer()
                buffer = ""

                heading, _, remaining = block.partition("\n")
                section = heading.lstrip("# ").strip() or "Overview"
                block = remaining.strip()

            for piece in _pieces(block, size):
                candidate = f"{buffer} {piece}".strip()

                if buffer and len(candidate) > size:
                    save_buffer()
                    buffer = _overlap_tail(buffer, overlap)
                    candidate = f"{buffer} {piece}".strip()

                buffer = candidate

        save_buffer()

    return chunks
