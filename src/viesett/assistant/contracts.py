from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from viesett.domain.base import Schema
from viesett.domain.types import Authority

Language = Literal["en", "nl"]
Mode = Literal["disabled", "deterministic", "simulated", "openai", "contextual", "ollama"]


class Ask(Schema):
    question: str = Field(min_length=1, max_length=1500)
    notice: str | None = Field(default=None, max_length=64)
    confirmation: str | None = Field(default=None, max_length=160)


class NewConversation(Schema):
    language: Language = "en"


class AssistantSource(Schema):
    label: str
    document_id: UUID | None = None
    document_type: str | None = None
    page: int | None = None
    human_url: str | None = None
    attribution: str | None = None
    association: str | None = None


class Claim(Schema):
    text: str
    authority: Authority
    source: AssistantSource


class Interpretation(Schema):
    text: str
    source: AssistantSource
    quote: str | None = None
    start: int | None = None
    end: int | None = None


class Answer(Schema):
    journey_sources: list[AssistantSource] = Field(default_factory=list)
    summary: str
    claims: list[Claim]
    uncertainties: list[str]
    actions: list[str]
    buyer_questions: list[str]
    follow_up: str | None
    simulated: bool
    origin: (
        Literal[
            "local",
            "journey",
            "simulation",
            "structured",
            "contextual",
            "contextual_mock",
            "local_plan",
            "local_plan_mock",
            "local_fallback",
        ]
        | None
    ) = None
    interpretations: list[Interpretation] = Field(default_factory=list)
    excerpts: list[Interpretation] = Field(default_factory=list)
    clarification: str | None = None


class ContextReview(Schema):
    question: str
    focus: list[str]
    observations: list[str]
    limitations: list[str]
    excerpts: list[str]
    processor: str
    region: str
    notice: str
    confirmation: str


class Turn(Schema):
    question: str
    answer: Answer
    created_at: datetime
    stale: bool


class ConversationInfo(Schema):
    id: UUID
    language: Language
    updated_at: datetime
    title: str


class Conversation(ConversationInfo):
    workspace_id: UUID
    turns: list[Turn]


class AssistantHome(Schema):
    mode: Mode
    notice: str | None
    processor: str | None
    region: str | None
    retention_days: int
    question_limit: int
    suggestions: list[str]
    conversations: list[ConversationInfo]
