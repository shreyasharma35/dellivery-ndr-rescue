"""AI conversation agent routes for Phase 5 & Phase 6."""

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agents.gemini_provider import gemini_provider
from config import settings
from database import get_db
from schemas.agent import (
    SUPPORTED_LANGUAGES,
    CustomerReplyRequest,
    StartConversationRequest,
)
from pydantic import BaseModel, Field

from services.conversation_service import (
    handle_customer_message,
    handback_conversation,
    send_operator_message,
    start_conversation,
    takeover_conversation,
)

router = APIRouter(prefix="/api", tags=["AI Agent"])


class OperatorActionRequest(BaseModel):
    operator_name: str = Field(default="Operations Operator", max_length=100)
    note: str | None = Field(default=None, max_length=500)


class OperatorMessageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    operator_name: str = Field(default="Operations Operator", max_length=100)


@router.get("/agent/status")
def agent_status():
    """Report AI provider and write-back configuration without exposing API keys."""
    return {
        "ai_provider": settings.AI_PROVIDER,
        "gemini_configured": gemini_provider.is_configured(),
        "model": gemini_provider.model,
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "live_tms_writeback_enabled": settings.is_tms_configured(),
        "sample_writeback_enabled": settings.TMS_SAMPLE_MODE,
        "eval_endpoints_enabled": settings.ENABLE_EVAL_ENDPOINTS,
    }


@router.post("/conversations/start")
async def api_start_conversation(
    payload: StartConversationRequest,
    session: AsyncSession = Depends(get_db),
):
    """Start an AI NDR recovery conversation and persist the opening message."""
    try:
        conv, opening_text = await start_conversation(
            session,
            awb=payload.awb,
            preferred_language=payload.preferred_language,
            source=payload.source,
        )
        return {
            "conversation_id": conv.id,
            "shipment_id": conv.shipment_id,
            "status": conv.conversation_status,
            "language": conv.detected_language,
            "messages": [{"sender": "agent", "text": opening_text}],
        }
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while starting conversation ({type(exc).__name__}).",
        ) from exc


@router.post("/conversations/{conversation_id}/messages")
async def api_send_customer_message(
    payload: CustomerReplyRequest,
    conversation_id: int = Path(..., ge=1),
    session: AsyncSession = Depends(get_db),
):
    """Process a customer message, execute validated resolution/write-back, and persist it."""
    try:
        conv, decision, resolution = await handle_customer_message(
            session,
            conversation_id=conversation_id,
            customer_text=payload.text,
        )
        return {
            "conversation_id": conv.id,
            "status": conv.conversation_status,
            "resolution_type": conv.resolution_type,
            "decision": decision.model_dump(),
            "resolution": {
                "action_type": resolution.action_type,
                "status": resolution.status,
                "executed": resolution.executed,
                "tms_writeback_executed": resolution.tms_writeback_executed,
                "data_source": resolution.data_source,
                "is_sample_data": resolution.is_sample_data,
                "idempotency_key": resolution.idempotency_key,
                "message": resolution.message,
            },
            "messages": [{"sender": "agent", "text": decision.reply_text}],
        }
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while processing message ({type(exc).__name__}).",
        ) from exc


@router.post("/conversations/{conversation_id}/takeover")
async def api_takeover_conversation(
    payload: OperatorActionRequest = OperatorActionRequest(),
    conversation_id: int = Path(..., ge=1),
    session: AsyncSession = Depends(get_db),
):
    """Pause AI replies and assign the conversation to a human operator."""
    conv = await takeover_conversation(
        session,
        conversation_id=conversation_id,
        operator_name=payload.operator_name,
        note=payload.note,
    )
    return {
        "conversation_id": conv.id,
        "status": conv.conversation_status,
        "resolution_type": conv.resolution_type,
        "message": "Human takeover active. Automated AI replies are paused.",
    }


@router.post("/conversations/{conversation_id}/handback")
async def api_handback_conversation(
    payload: OperatorActionRequest = OperatorActionRequest(),
    conversation_id: int = Path(..., ge=1),
    session: AsyncSession = Depends(get_db),
):
    """Hand a human_takeover conversation back to AI assistance."""
    conv = await handback_conversation(
        session,
        conversation_id=conversation_id,
        operator_name=payload.operator_name,
    )
    return {
        "conversation_id": conv.id,
        "status": conv.conversation_status,
        "resolution_type": conv.resolution_type,
        "message": "Conversation handed back to AI assistant.",
    }


@router.post("/conversations/{conversation_id}/operator-message")
async def api_operator_message(
    payload: OperatorMessageRequest,
    conversation_id: int = Path(..., ge=1),
    session: AsyncSession = Depends(get_db),
):
    """Record a human operator reply in the conversation."""
    conv = await send_operator_message(
        session,
        conversation_id=conversation_id,
        text=payload.text,
        operator_name=payload.operator_name,
    )
    return {
        "conversation_id": conv.id,
        "status": conv.conversation_status,
        "messages": [{"sender": "human", "text": payload.text.strip()}],
    }
