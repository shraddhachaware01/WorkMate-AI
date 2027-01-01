
"""Vector embeddings using Gemini, OpenAI, or offline keyword hashing."""

import hashlib
import math
import re

from app.ai import llm
from app.ai.llm.config import llm_config

KEYWORD_DIM = 1024

STOP = set("""a an and any are as at be been by can do does for from get got how i if in is it many may me
much my of on or our should so that the their there they this to us was we what when where which who why
will with would you your company technova policy policies please tell about have has per am need take
allowed rule rules""".split())


def _stem(word: str) -> str:
    for suffix in ("ment", "ing", "ed", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[:-len(suffix)]
            break

    return word[:-1] if word.endswith("e") and len(word) > 4 else word


# Query-side synonyms: employees say "WFH" or "appraisal", policies say
# "work from home" and "performance review". Expansion is query-only and
# concept-based: a concept counts as covered when ANY of its words appears in
# a chunk, so synonyms widen recall without diluting the coverage gate.
# Keys and values are stemmed forms (see _stem). Keep this list small and
# general workplace vocabulary; never add answer-specific words.
SYNONYMS: dict[str, set[str]] = {
    "wfh": {"work", "home", "remote"},
    "remote": {"work", "home", "wfh"},
    "appraisal": {"performance", "review"},
    "claim": {"reimburs"},
    "reimburs": {"claim"},
    "expens": {"claim", "reimburs"},
    "hotel": {"stay"},
    "vacation": {"leave", "holiday"},
    "pto": {"leave"},
    "annual": {"earned"},
    "sick": {"illness", "medical"},
    "computer": {"laptop"},
    "pwd": {"password"},
    "cours": {"training", "learn"},
    "training": {"cours", "learn"},
    "onboard": {"joiner"},
}


def query_concepts(text: str) -> list[set[str]]:
    """One set per query word: the word plus its synonyms."""
    return [{word, *SYNONYMS.get(word, set())} for word in terms(text)]


def query_terms(text: str) -> set[str]:
    """Flat expanded query vocabulary, for BM25 / rerank / keyword vectors."""
    return set().union(*query_concepts(text)) if terms(text) else set()


def terms(text: str) -> list[str]:
    return [
        _stem(word)
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if word not in STOP
    ]


def _keyword_vector(text: str) -> list[float]:
    vector = [0.0] * KEYWORD_DIM

    for term in terms(text):
        index = int(hashlib.md5(term.encode()).hexdigest(), 16) % KEYWORD_DIM
        vector[index] += 1.0

    norm = math.sqrt(sum(value * value for value in vector)) or 1.0

    return [value / norm for value in vector]


def is_semantic() -> bool:
    return llm.enabled()


def space() -> str:
    """Keep vectors from different providers and models separate."""

    if not is_semantic():
        return "keyword"

    config = llm_config()

    identity = f"{config.provider}_{config.embedding_model}"

    return re.sub(r"[^a-z0-9]+", "_", identity.lower())


def mode() -> str:
    """Honest label for the active embedding space.

    With a provider key, vectors come from that provider's embedding model
    (semantic). Without one, vectors are hashed keywords -- useful offline,
    but NOT semantic, and never labelled as such.
    """
    if not is_semantic():
        return "keyword-hashed (not semantic)"
    config = llm_config()
    return f"semantic ({config.provider}/{config.embedding_model})"


def embed(texts: list[str]) -> list[list[float]]:
    provider = llm.get_provider()

    if not provider:
        return [_keyword_vector(text) for text in texts]

    vectors = provider.embed(texts)
    # A provider returning the wrong count, mixed dimensions, empty or
    # non-finite vectors would silently corrupt the index; refuse instead.
    if len(vectors) != len(texts) or not vectors and texts:
        raise llm.LLMError("Embedding provider returned wrong vector count")
    dims = {len(v) for v in vectors}
    if len(dims) > 1 or dims == {0}:
        raise llm.LLMError("Embedding provider returned inconsistent dimensions")
    if any(not math.isfinite(x) for v in vectors for x in v):
        raise llm.LLMError("Embedding provider returned non-finite values")
    return vectors
