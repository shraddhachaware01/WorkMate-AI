from collections.abc import Callable

from app.ai import llm
from app.ai.llm.prompts import UNKNOWN, policy_messages
from app.ai.llm.schemas import Usage
from app.ai.rag import citation_validator
from app.ai.rag.retriever import confidence, retrieve


def answer(db, question: str, category: str | None = None,
           on_token: Callable[[str], None] | None = None) -> dict:
    """on_token receives draft text while the model writes; the returned answer is the validated one."""
    usage, notice = Usage(), None
    try:
        passages = retrieve(db, question, category, usage)
    except llm.LLMError:
        return {"answer": "The AI provider is unavailable, so I could not search right now. Please try again.",
                "citations": [], "usage": usage, "mode": "error", "confidence": "none"}

    def result(text, numbers, mode):
        cited = [{"number": n, **{k: passages[n - 1][k] for k in ("title", "section", "page", "version")},
                  "quote": passages[n - 1]["text"]} for n in numbers]
        return {"answer": text, "citations": cited, "usage": usage, "mode": mode,
                "confidence": confidence(passages) if cited else "none"}

    def quote():
        p = passages[0]
        lead = f"{notice}\n\n" if notice else ""
        return result(f"{lead}From the policy \u201c{p['title']}\u201d:\n\n{p['text']} [1]", [1], "extractive")

    if not passages:
        return result(UNKNOWN, [], "none")
    provider = llm.get_provider()
    if not provider:
        return quote()
    messages = policy_messages(question, passages)
    try:
        if on_token:
            pieces = []
            for part in provider.stream(messages):
                if isinstance(part, Usage):
                    usage.add(part)
                else:
                    pieces.append(part)
                    on_token(part)
            text = "".join(pieces).strip()
        else:
            text, used = provider.complete(messages)
            usage.add(used)
    except llm.LLMError:
        notice = "The AI model is unavailable, so here is the policy text itself."
        return quote()
    numbers = citation_validator.validate_support(text, passages)
    if numbers:
        return result(text, numbers, "llm")
    # Unsupported or uncited claim: never show it. Quote the policy itself.
    notice = "I could not verify that answer against the policy, so here is the policy text itself."
    return quote()
