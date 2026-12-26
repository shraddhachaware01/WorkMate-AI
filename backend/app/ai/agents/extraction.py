"""Leave details: rules first; with an API key the model fills the gaps (structured output)."""
from datetime import date

from app.ai import llm
from app.ai.agents.dates import parse
from app.ai.llm.prompts import LEAVE_SYSTEM
from app.ai.llm.schemas import LeaveExtraction, Usage


def extract(message: str, today: date, usage: Usage) -> dict:
    found = parse(message, today)
    provider = llm.get_provider()
    if not provider or {"leave_type", "start_date", "end_date", "reason"} <= found.keys():
        return found
    system = LEAVE_SYSTEM.format(today=today.isoformat(), weekday=today.strftime("%A"))
    try:
        result, used = provider.parse(
            [{"role": "system", "content": system}, {"role": "user", "content": message}], LeaveExtraction)
    except llm.LLMError:
        return found  # the rules still work, and we ask for whatever is missing
    usage.add(used)
    model = {k: v for k, v in result.model_dump(mode="json").items() if v}
    return {**model, **found}  # dates the rules read exactly are never overridden
