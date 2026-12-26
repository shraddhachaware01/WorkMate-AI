from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

LeaveType = Literal["casual", "sick", "earned"]


class Register(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    department: str


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LeaveInput(BaseModel):
    """Validated arguments of the create-leave tool."""
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def ordered(self):
        if self.end_date < self.start_date:
            raise ValueError("End date is before start date")
        if (self.end_date - self.start_date).days > 60:
            raise ValueError("A request cannot span more than 60 days")
        return self


class Decision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=500)


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: int | None = None
    category: str | None = Field(default=None, max_length=40)
