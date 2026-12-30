
"""Second pass over the best retrieval candidates.

Default: heuristic ranking using word coverage, heading match and fused score.
Optional: LLM-based reranking when LLM_RERANK=true and a provider is configured.
"""

import logging

from app.ai import llm
from app.ai.llm.prompts import RERANK_SYSTEM, policy_messages
from app.ai.llm.schemas import Ranking, Usage
from app.ai.rag.embeddings import query_concepts, query_terms, terms
from app.config import get_settings

log = logging.getLogger("workmate.rag")


def heuristic(question: str, candidates: list[dict]) -> list[dict]:
    """Rank candidates without making an external API request."""
    wanted = query_terms(question)
    concepts = query_concepts(question)
    top = max((c["fused"] for c in candidates), default=1) or 1

    def score(candidate: dict) -> float:
        heading = set(terms(
            f"{candidate['title']} {candidate['section']}"
        ))
        # Body coverage: query concepts present in the chunk text itself.
        # Without it, a title/disclaimer chunk (section = document title,
        # body = "fictional company" note) can outrank the section that
        # actually contains the answer, because coverage counts title words.
        body = set(terms(candidate["text"]))
        body_coverage = (
            sum(bool(concept & body) for concept in concepts) / len(concepts)
            if concepts else 0.0
        )

        return (
            0.4 * candidate["coverage"]
            + 0.35 * body_coverage
            + 0.1 * len(wanted & heading) / max(len(wanted), 1)
            + 0.15 * candidate["fused"] / top
        )

    return sorted(
        [
            {**candidate, "score": round(score(candidate), 3)}
            for candidate in candidates
        ],
        key=lambda candidate: candidate["score"],
        reverse=True
    )


def rerank(
    question: str,
    candidates: list[dict],
    usage: Usage
) -> list[dict]:
    """Rerank candidates using heuristics or an optional LLM."""

    if not candidates:
        return []

    ordered = heuristic(question, candidates)
    provider = llm.get_provider()

    if not (
        provider
        and get_settings().llm_rerank
        and len(ordered) > 1
    ):
        return ordered

    messages = policy_messages(question, ordered)
    messages[0]["content"] = RERANK_SYSTEM

    try:
        ranking, used = provider.parse(messages, Ranking)

        picked = list(dict.fromkeys(
            index
            for index in ranking.best_first
            if isinstance(index, int) and 1 <= index <= len(ordered)
        ))

        if not picked:
            return ordered

        usage.add(used)

        return (
            [ordered[index - 1] for index in picked]
            + [
                candidate
                for index, candidate in enumerate(ordered, 1)
                if index not in picked
            ]
        )

    except Exception:
        log.exception(
            "LLM reranking failed; keeping heuristic ranking"
        )
        return ordered
