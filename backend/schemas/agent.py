"""Pydantic schemas for the Phase 5 AI conversation agent and evaluation APIs."""

from typing import Literal

from pydantic import BaseModel, Field

SupportedLanguage = Literal["english", "hindi", "hinglish", "tamil"]

AgentActionType = Literal[
    "none",
    "ask_clarification",
    "schedule_reattempt",
    "update_address",
    "change_payment_mode",
    "confirm_rto",
    "opt_out",
    "escalate_human",
]

SUPPORTED_LANGUAGES: tuple[SupportedLanguage, ...] = (
    "english",
    "hindi",
    "hinglish",
    "tamil",
)


class AgentDecision(BaseModel):
    """Strictly validated structured decision returned by the AI agent."""

    reply_text: str = Field(..., min_length=1, max_length=1200)
    detected_language: SupportedLanguage = "english"
    intent: str = Field(default="unclear", max_length=64)
    action_type: AgentActionType = "ask_clarification"
    needs_confirmation: bool = False
    confirmed_by_customer: bool = False
    extracted_date: str | None = Field(default=None, max_length=32)
    extracted_time_slot: str | None = Field(default=None, max_length=64)
    extracted_address: str | None = Field(default=None, max_length=500)
    extracted_pincode: str | None = Field(default=None, max_length=12)
    safety_notes: str | None = Field(default=None, max_length=300)
    used_fallback: bool = False


class StartConversationRequest(BaseModel):
    awb: str = Field(..., min_length=3, max_length=64)
    preferred_language: SupportedLanguage | None = None
    source: Literal["auto", "db", "tms", "sample"] = "auto"


class CustomerReplyRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class EvalConversationCreateRequest(BaseModel):
    awb: str = Field(..., min_length=3, max_length=64)
    tms_api_key: str = Field(..., min_length=1, max_length=512)


class EvalMessageItem(BaseModel):
    text: str


class EvalConversationCreateResponse(BaseModel):
    conversation_id: str
    messages: list[EvalMessageItem]


class EvalMessageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class EvalMessageResponse(BaseModel):
    messages: list[EvalMessageItem]
