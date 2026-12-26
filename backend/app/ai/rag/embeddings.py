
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


def embed(texts: list[str]) -> list[list[float]]:
    provider = llm.get_provider()

    if provider:
        return provider.embed(texts)

    return [_keyword_vector(text) for text in texts]
