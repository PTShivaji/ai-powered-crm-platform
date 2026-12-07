from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

AIMode = Literal["live", "demo"]


class CustomerSummaryRequest(BaseModel):
    customer_id: int


class CustomerSummaryResponse(BaseModel):
    customer_id: int
    summary: str
    mode: AIMode
    fallback_reason: str | None = None  # set when live AI failed and a demo answer was served


class FollowUpEmailRequest(BaseModel):
    customer_id: int
    purpose: str = Field(default="General check-in and next steps", min_length=1, max_length=300)
    tone: Literal["formal", "friendly", "concise"] = "formal"
    additional_context: str | None = Field(default=None, max_length=1000)


class FollowUpEmailResponse(BaseModel):
    customer_id: int
    subject: str
    body: str
    mode: AIMode
    fallback_reason: str | None = None  # set when live AI failed and a demo answer was served


AssistantTask = Literal["question", "next_actions", "interaction_summary"]


class AssistantRequest(BaseModel):
    question: str = Field(default="", max_length=2000)
    customer_id: int | None = None
    task: AssistantTask = "question"


class AssistantResponse(BaseModel):
    answer: str
    task: AssistantTask
    customer_id: int | None
    mode: AIMode
    fallback_reason: str | None = None  # set when live AI failed and a demo answer was served


class FaqQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class FaqSource(BaseModel):
    document_id: int
    document_title: str
    chunk_index: int
    excerpt: str
    score: float


class FaqQueryResponse(BaseModel):
    answer: str
    found: bool
    sources: list[FaqSource]
    mode: AIMode
    fallback_reason: str | None = None  # set when live AI failed and a demo answer was served


class AIStatus(BaseModel):
    mode: AIMode
    model: str | None
    retrieval: str
    fallback_to_demo: bool


class AIVerifyResponse(BaseModel):
    connected: bool
    model: str
    model_available: bool
    model_display_name: str | None
    latency_ms: int | None
    error: str | None


class FaqDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=10, max_length=200_000)


class FaqDocumentOut(ORMModel):
    id: int
    title: str
    filename: str | None
    chunk_count: int
    char_count: int
    created_at: datetime
