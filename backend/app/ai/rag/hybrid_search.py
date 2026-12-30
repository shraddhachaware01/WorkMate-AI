"""Keyword ranking (BM25) fused with vector ranking (Reciprocal Rank Fusion)."""
import math
from collections import Counter

from app.ai.rag.embeddings import query_terms, terms


def bm25(question: str, documents: dict[int, str], k1: float = 1.5, b: float = 0.75) -> list[int]:
    query = query_terms(question)
    tokenised = {i: terms(text) for i, text in documents.items()}
    if not query or not tokenised:
        return []
    average = sum(map(len, tokenised.values())) / len(tokenised) or 1
    frequency = Counter(t for words in tokenised.values() for t in set(words) if t in query)
    scores = {}
    for i, words in tokenised.items():
        counts = Counter(words)
        score = sum(
            math.log(1 + (len(tokenised) - frequency[t] + 0.5) / (frequency[t] + 0.5))
            * counts[t] * (k1 + 1) / (counts[t] + k1 * (1 - b + b * len(words) / average))
            for t in query if counts[t])
        if score:
            scores[i] = score
    return sorted(scores, key=scores.get, reverse=True)


def fuse(*rankings: list[int], k: int = 60) -> dict[int, float]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0) + 1 / (k + position)
    return scores
