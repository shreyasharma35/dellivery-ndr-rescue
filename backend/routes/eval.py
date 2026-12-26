"""Challenge-required evaluation endpoints, gated by ENABLE_EVAL_ENDPOINTS.

Waits until the AI agent decision AND any TMS write-back + DB commit have
completed before returning the response. Never logs or persists `tms_api_key`.
"""

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from schemas.agent import (
    EvalConversationCreateRequest,
    EvalConversationCreateResponse,
    EvalMessageItem,
    EvalMessageRequest,
    EvalMessageResponse,
)
from services.conversation_service import handle_customer_message, start_conversation

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])

# Ephemeral in-memory key map for the active process only (never logged or saved to DB).
_eval_session_keys: dict[int, str] = {}


def _require_eval_enabled() -> None:
    if not settings.ENABLE_EVAL_ENDPOINTS:
        raise HTTPException(
            status_code=403,
            detail="Evaluation endpoints are disabled. Set ENABLE_EVAL_ENDPOINTS=true in backend/.env to enable them.",
        )


@router.post("/conversations", response_model=EvalConversationCreateResponse)
async def eval_create_conversation(
    payload: EvalConversationCreateRequest,
    session: AsyncSession = Depends(get_db),
):
    """Start an evaluator conversation and return only after DB persistence completes."""
    _require_eval_enabled()
    try:
        use_sample = settings.TMS_SAMPLE_MODE and payload.awb.strip().upper().startswith("SAMPLE-")
        conv, opening_text = await start_conversation(
            session,
            awb=payload.awb,
            source="sample" if use_sample else "tms",
            tms_api_key=None if use_sample else payload.tms_api_key,
        )
        if not use_sample:
            _eval_session_keys[conv.id] = payload.tms_api_key
        return EvalConversationCreateResponse(
            conversation_id=str(conv.id),
            messages=[EvalMessageItem(text=opening_text)],
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error during eval conversation creation ({type(exc).__name__}).",
        ) from exc


@router.post("/conversations/{conversation_id}/messages", response_model=EvalMessageResponse)
async def eval_send_message(
    payload: EvalMessageRequest,
    conversation_id: str = Path(..., min_length=1, max_length=64),
    session: AsyncSession = Depends(get_db),
):
    """Send a customer message and wait for agent action + TMS write-back to finish."""
    _require_eval_enabled()
    try:
        conv_id_int = int(conversation_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid conversation_id format.") from exc

    ephemeral_key = _eval_session_keys.get(conv_id_int)
    try:
        conv, decision, _resolution = await handle_customer_message(
            session,
            conversation_id=conv_id_int,
            customer_text=payload.text,
            tms_api_key=ephemeral_key,
        )
        if conv.conversation_status in ("closed", "resolved"):
            _eval_session_keys.pop(conv_id_int, None)
        return EvalMessageResponse(
            messages=[EvalMessageItem(text=decision.reply_text)],
        )
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error during eval message handling ({type(exc).__name__}).",
        ) from exc
