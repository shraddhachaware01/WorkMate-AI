"""An answer is shown only if its citations exist AND support its claims.

Support is a lexical check, not proof of meaning: every number in a sentence
must appear in a passage that sentence cites, and at least half of the
sentence's content concepts (synonyms count) must appear there too. A claim
with no citation, an invented number, or mostly unsupported words is
rejected; the caller then falls back to quoting the policy text itself.
Paraphrases with very different words can be wrongly rejected -- that safe
failure is preferred over showing an unsupported claim.
"""
import re

from app.ai.rag.embeddings import query_concepts, terms

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_CITATION = re.compile(r"\[(\d+)\]")


def validate(text: str, passage_count: int) -> list[int] | None:
    numbers = [int(n) for n in _CITATION.findall(text)]
    if not numbers or any(n < 1 or n > passage_count for n in numbers):
        return None
    return sorted(set(numbers))


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".0") or "0" for n in _NUMBER.findall(text)}


def validate_support(text: str, passages: list[dict]) -> list[int] | None:
    cited_all = validate(text, len(passages))
    if cited_all is None:
        return None
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    for sentence in sentences:
        cited = [int(n) for n in _CITATION.findall(sentence)]
        claim = _CITATION.sub("", sentence)
        concepts = [c for c in query_concepts(claim) if not any(w.isdigit() for w in c)]
        numbers = _numbers(claim)
        if not concepts and not numbers:
            continue  # filler like "Yes." carries no claim
        if not cited:
            return None
        support_text = " ".join(
            f"{passages[n - 1].get('title', '')} {passages[n - 1].get('section', '')} "
            f"{passages[n - 1]['text']}" for n in cited)
        if not numbers <= _numbers(support_text):
            return None
        support_terms = set(terms(support_text))
        covered = sum(bool(c & support_terms) for c in concepts)
        if concepts and covered / len(concepts) < 0.5:
            return None
    return cited_all
