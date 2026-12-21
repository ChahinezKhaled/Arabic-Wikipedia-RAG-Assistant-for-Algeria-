from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1200)
    conversation_id: str | None = None
    retrieval_mode: Literal["hybrid", "vector", "bm25"] | None = None

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        value = " ".join(value.split()).strip()
        if len(value) < 2:
            raise ValueError("السؤال قصير جداً")
        return value


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=120)


class FeedbackRequest(BaseModel):
    rating: Literal[1, -1]
