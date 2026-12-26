
"""Structured schemas used by LLM providers."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Usage(BaseModel):
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.model = other.model or self.model
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


class LeaveExtraction(BaseModel):
    """Extracted leave details; business rules must validate them separately."""

    leave_type: Literal["casual", "sick", "earned"] | None = None
    start_date: date | None = None
    end_date: date | None = None
    reason: str | None = None


class ToolCall(BaseModel):
    """One native tool call requested by the model. Arguments are untrusted:
    the Toolbox allow-list decides what may actually run, and identity is
    never taken from these arguments."""

    id: str
    name: str
    arguments: dict = Field(default_factory=dict)


class Ranking(BaseModel):
    """Source IDs ordered from most relevant to least relevant."""

    best_first: list[int] = Field(
        default_factory=list,
        description="Source IDs, most relevant first"
    )
