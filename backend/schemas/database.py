"""Pydantic schemas for database-backed API endpoints (Phase 4)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class NDREventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_id: int
    reason_code: str
    reason_description: str
    event_status: str
    language: str
    data_source: str
    created_at: datetime


class TimelineEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_id: int
    event_type: str
    event_description: str
    event_source: str
    created_at: datetime


class ShipmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    awb: str
    customer_id: int | None
    customer_name: str
    customer_phone: str
    customer_email: str | None
    delivery_address: str
    pincode: str
    shipment_status: str
    payment_mode: str
    data_source: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    sender_type: str
    message_text: str
    language: str
    created_at: datetime


class AgentActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    action_type: str
    action_status: str
    action_details: dict[str, Any] | None
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    shipment_id: int
    customer_id: int
    conversation_status: str
    detected_language: str
    resolution_type: str | None
    started_at: datetime
    completed_at: datetime | None


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = []
    agent_actions: list[AgentActionOut] = []
