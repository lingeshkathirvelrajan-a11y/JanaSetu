"""Pydantic validation schemas for JanaSetu AI — Smart Civic Assistant (Module 15)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

AssistantLanguage = Literal["en", "ta"]
AssistantRole = Literal["user", "assistant"]
AssistantSourceMode = Literal["llm", "knowledge_base_fallback"]

MAX_MESSAGE_CHARS = 1000
MAX_HISTORY_TURNS = 6
MAX_REPLY_CHARS = 4000


class AssistantHistoryTurn(BaseModel):
    """Single bounded conversation turn supplied for stateless follow-up context."""

    model_config = ConfigDict(extra="forbid")

    role: AssistantRole
    content: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS)

    @field_validator("content")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.replace("\x00", "").strip()
        if not cleaned:
            raise ValueError("Conversation turn content must not be empty.")
        return cleaned


class AssistantChatRequest(BaseModel):
    """Validated request body for the Smart Civic Assistant service."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: list[AssistantHistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    language: AssistantLanguage = "en"

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        cleaned = value.replace("\x00", "").strip()
        if not cleaned:
            raise ValueError("Message must not be empty.")
        return cleaned


class AssistantSourceRef(BaseModel):
    """Reference to a verified JanaSetu knowledge-base topic used to ground the reply."""

    id: str = Field(..., max_length=60)
    title: str = Field(..., max_length=200)


class AssistantChatResponse(BaseModel):
    """Validated advisory response returned by the Smart Civic Assistant."""

    reply: str = Field(..., min_length=1, max_length=MAX_REPLY_CHARS)
    language: AssistantLanguage
    is_advisory: bool = True
    source_mode: AssistantSourceMode
    fallback_reason: Optional[str] = None
    sources: list[AssistantSourceRef] = Field(default_factory=list)
    model: Optional[str] = None
    disclaimer: str
