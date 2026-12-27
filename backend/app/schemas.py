from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


LanguageCode = Literal["en", "hi", "hinglish", "ta"]
SlotType = Literal["morning", "afternoon", "evening"]
IntentType = Literal[
    "reattempt",
    "address_update",
    "prepaid",
    "rto",
    "opt_out",
    "close_politely",
    "redirect",
    "no_promise",
    "need_more_info",
    "escalate",
]


class ExtractedOutcome(BaseModel):
    detected_language: LanguageCode = "en"
    intent: IntentType = "need_more_info"
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    # Reattempt fields
    day_offset: Optional[int] = Field(default=None, ge=0, le=3)
    preferred_date: Optional[str] = None  # YYYY-MM-DD
    slot: Optional[SlotType] = None
    # Address fields
    address_line1: Optional[str] = None
    landmark: Optional[str] = None
    city: Optional[str] = None
    pincode: Optional[str] = None
    # Flags
    confirmed_by_customer: bool = False
    is_opt_out: bool = False
    is_abusive: bool = False
    asks_for_discount_or_refund: bool = False
    is_off_topic: bool = False
    needs_human_escalation: bool = False
    reply_text: str = Field(..., min_length=1)


# --- Evaluation Endpoint Contracts (EXACT) ---
class EvalStartRequest(BaseModel):
    awb: str
    tms_api_key: str


class EvalMessageItem(BaseModel):
    text: str


class EvalStartResponse(BaseModel):
    conversation_id: str
    messages: list[EvalMessageItem]


class EvalTurnRequest(BaseModel):
    text: str


class EvalTurnResponse(BaseModel):
    messages: list[EvalMessageItem]


# --- Dashboard & Chat API Schemas ---
class HumanMessageRequest(BaseModel):
    text: str
    agent_name: str = "NDR Desk Agent"


class TakeoverRequest(BaseModel):
    agent_name: str = "NDR Desk Agent"
    pause_ai: bool = True


class ResolveRequest(BaseModel):
    status: str = "resolved"
    note: Optional[str] = None


class CustomerChatRequest(BaseModel):
    text: str
