"""Conversation orchestration service connecting PostgreSQL, Gemini agent, and TMS write-back.

Phase 6 behavior:
- Saves conversations, masked customer messages, agent replies, agent_actions, and timeline events.
- Executes validated resolution actions via `resolution_service` (live TMS when configured,
  explicitly labelled `local_sample` simulation only when `TMS_SAMPLE_MODE=true`).
- Confirms outcomes to the customer ONLY after the action result is known.
- Never silently falls back from live TMS to sample data.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agents.ndr_agent import NDRConversationAgent, ndr_agent
from config import settings
from models import Conversation, Customer, NDREvent, Shipment
from schemas.agent import AgentDecision, SupportedLanguage
from services.repository import (
    add_agent_action,
    add_message,
    add_ndr_event,
    add_timeline_event,
    create_conversation,
    create_shipment_if_not_exists,
    get_conversation_detail,
    get_shipment_by_awb,
)
from services.resolution_service import (
    IST,
    ResolutionResult,
    build_idempotency_key,
    execute_resolution_action,
    normalize_time_slot,
    parse_natural_date,
)
from tms_client import TMSClient, TMSClientError
from utils.privacy import mask_pii_in_text
from utils.sample_tms_data import sample_get_shipment


def _normalize_language(value: str | None) -> SupportedLanguage:
    if not value:
        return "english"
    lowered = value.strip().lower()
    if lowered in ("english", "hindi", "hinglish", "tamil"):
        return lowered  # type: ignore[return-value]
    return "english"


def _extract_shipment_fields(raw_payload: dict[str, Any], fallback_awb: str) -> dict[str, str]:
    """Safely normalize varying TMS shipment shapes without assuming fixed field names."""
    record = raw_payload.get("shipment") if isinstance(raw_payload.get("shipment"), dict) else raw_payload
    if not isinstance(record, dict):
        record = {}
    return {
        "awb": str(record.get("awb") or fallback_awb).strip(),
        "customer_name": str(record.get("customer_name") or record.get("consignee_name") or "Customer").strip(),
        "customer_phone": str(record.get("phone") or record.get("customer_phone") or record.get("consignee_phone") or "0000000000").strip(),
        "customer_email": str(record.get("email") or record.get("customer_email") or "").strip() or None,  # type: ignore[dict-item]
        "delivery_address": str(record.get("address") or record.get("delivery_address") or "").strip(),
        "pincode": str(record.get("pincode") or record.get("postal_code") or "000000").strip()[:12],
        "shipment_status": str(record.get("status") or record.get("shipment_status") or "ndr").strip(),
        "payment_mode": str(record.get("payment_mode") or "COD").strip(),
        "ndr_reason": str(record.get("ndr_reason") or record.get("reason") or "Delivery attempt unsuccessful").strip(),
        "preferred_language": _normalize_language(record.get("preferred_language")),
    }


async def _load_or_import_shipment(
    session: AsyncSession,
    *,
    awb: str,
    source: str = "auto",
    tms_api_key: str | None = None,
) -> tuple[Shipment, str]:
    """Return (Shipment, ndr_reason) from DB, live TMS, or explicit sample mode."""
    cleaned_awb = awb.strip()

    if source in ("auto", "db"):
        existing = await get_shipment_by_awb(session, cleaned_awb)
        if existing is not None:
            ndr_row = (
                await session.execute(
                    select(NDREvent)
                    .where(NDREvent.shipment_id == existing.id)
                    .order_by(NDREvent.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            reason = ndr_row.reason_description if ndr_row else "Delivery attempt unsuccessful"
            return existing, reason
        if source == "db":
            raise HTTPException(status_code=404, detail=f"Shipment '{cleaned_awb}' not found in database.")

    if source == "sample" or (source == "auto" and settings.TMS_SAMPLE_MODE and not tms_api_key):
        if not settings.TMS_SAMPLE_MODE:
            raise HTTPException(
                status_code=403,
                detail="Sample mode is disabled. Set TMS_SAMPLE_MODE=true in backend/.env to use sample shipments.",
            )
        sample_resp = sample_get_shipment(cleaned_awb)
        if sample_resp is None:
            raise HTTPException(status_code=404, detail=f"Sample shipment '{cleaned_awb}' not found.")
        fields = _extract_shipment_fields(sample_resp, cleaned_awb)
        shipment, created = await create_shipment_if_not_exists(
            session,
            awb=fields["awb"],
            customer_name=fields["customer_name"],
            customer_phone=fields["customer_phone"],
            customer_email=fields["customer_email"],
            delivery_address=fields["delivery_address"],
            pincode=fields["pincode"],
            shipment_status=fields["shipment_status"],
            payment_mode=fields["payment_mode"],
            preferred_language=fields["preferred_language"],
            data_source="local_sample",
        )
        if created:
            await add_ndr_event(
                session,
                shipment_id=shipment.id,
                reason_code=fields["ndr_reason"].upper().replace(" ", "_")[:64],
                reason_description=fields["ndr_reason"],
                event_status="open",
                language=fields["preferred_language"],
                data_source="local_sample",
            )
        return shipment, fields["ndr_reason"]

    api_key = (tms_api_key or settings.TMS_API_KEY).strip()
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="TMS_API_KEY is not configured. Provide a valid key or enable TMS_SAMPLE_MODE=true for local testing.",
        )

    client = TMSClient(api_key=api_key)
    try:
        raw_shipment = await client.get_shipment(cleaned_awb)
    except TMSClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    finally:
        await client.aclose()

    fields = _extract_shipment_fields(raw_shipment, cleaned_awb)
    shipment, created = await create_shipment_if_not_exists(
        session,
        awb=fields["awb"],
        customer_name=fields["customer_name"],
        customer_phone=fields["customer_phone"],
        customer_email=fields["customer_email"],
        delivery_address=fields["delivery_address"],
        pincode=fields["pincode"],
        shipment_status=fields["shipment_status"],
        payment_mode=fields["payment_mode"],
        preferred_language=fields["preferred_language"],
        data_source="live_tms",
    )
    if created:
        await add_ndr_event(
            session,
            shipment_id=shipment.id,
            reason_code=fields["ndr_reason"].upper().replace(" ", "_")[:64],
            reason_description=fields["ndr_reason"],
            event_status="open",
            language=fields["preferred_language"],
            data_source="live_tms",
        )
    return shipment, fields["ndr_reason"]


async def start_conversation(
    session: AsyncSession,
    *,
    awb: str,
    preferred_language: SupportedLanguage | None = None,
    source: str = "auto",
    tms_api_key: str | None = None,
    agent: NDRConversationAgent | None = None,
) -> tuple[Conversation, str]:
    """Create a conversation and opening agent message, persisted in PostgreSQL."""
    active_agent = agent or ndr_agent
    shipment, ndr_reason = await _load_or_import_shipment(
        session,
        awb=awb,
        source=source,
        tms_api_key=tms_api_key,
    )

    if shipment.customer_id is None:
        raise HTTPException(status_code=500, detail="Shipment is missing linked customer record.")

    customer = (
        await session.execute(select(Customer).where(Customer.id == shipment.customer_id))
    ).scalar_one()

    lang = _normalize_language(preferred_language or customer.preferred_language)
    opening_text = active_agent.create_opening_message(
        customer_name=shipment.customer_name,
        awb=shipment.awb,
        ndr_reason=ndr_reason,
        preferred_language=lang,
    )

    conversation = await create_conversation(
        session,
        shipment_id=shipment.id,
        customer_id=customer.id,
        conversation_status="open",
        detected_language=lang,
    )
    await add_message(
        session,
        conversation_id=conversation.id,
        sender_type="agent",
        message_text=opening_text,
        language=lang,
    )
    await add_timeline_event(
        session,
        shipment_id=shipment.id,
        event_type="conversation_started",
        event_description=f"AI conversation #{conversation.id} started in {lang}.",
        event_source="ai_agent",
    )
    await session.commit()
    return conversation, opening_text


async def handle_customer_message(
    session: AsyncSession,
    *,
    conversation_id: int,
    customer_text: str,
    agent: NDRConversationAgent | None = None,
    tms_api_key: str | None = None,
    tms_client_override: TMSClient | None = None,
) -> tuple[Conversation, AgentDecision, ResolutionResult]:
    """Process customer reply, execute validated resolution/write-back, and persist all records."""
    active_agent = agent or ndr_agent
    conversation = await get_conversation_detail(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")

    shipment = (
        await session.execute(select(Shipment).where(Shipment.id == conversation.shipment_id))
    ).scalar_one()
    customer = (
        await session.execute(select(Customer).where(Customer.id == conversation.customer_id))
    ).scalar_one()
    ndr_row = (
        await session.execute(
            select(NDREvent)
            .where(NDREvent.shipment_id == shipment.id)
            .order_by(NDREvent.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    history = [
        {"sender": msg.sender_type, "text": msg.message_text}
        for msg in conversation.messages
    ]

    sanitized_customer_text = mask_pii_in_text(customer_text.strip())
    await add_message(
        session,
        conversation_id=conversation.id,
        sender_type="customer",
        message_text=sanitized_customer_text,
        language=conversation.detected_language,
    )
    await add_timeline_event(
        session,
        shipment_id=shipment.id,
        event_type="customer_response",
        event_description=f"Customer replied in conversation #{conversation.id}.",
        event_source="customer",
    )

    # Human takeover guard: never auto-reply with AI when an operator owns the conversation.
    if conversation.conversation_status == "human_takeover":
        paused_decision = AgentDecision(
            reply_text="A human support operator is handling this conversation and will reply shortly.",
            detected_language=_normalize_language(conversation.detected_language),
            intent="human_takeover_active",
            action_type="none",
            needs_confirmation=False,
            confirmed_by_customer=False,
            safety_notes="Automated AI reply paused because human takeover is active.",
            used_fallback=False,
        )
        paused_resolution = ResolutionResult(
            action_type="none",
            status="human_takeover_active",
            executed=False,
            tms_writeback_executed=False,
            data_source="none",
            is_sample_data=False,
            message="Human takeover is active; AI response paused.",
        )
        await add_agent_action(
            session,
            conversation_id=conversation.id,
            action_type="none",
            action_status="human_takeover_active",
            action_details={"note": "AI automated reply paused during human takeover."},
        )
        await session.commit()
        return conversation, paused_decision, paused_resolution

    shipment_context = {
        "awb": shipment.awb,
        "ndr_reason": ndr_row.reason_description if ndr_row else "Delivery attempt unsuccessful",
        "shipment_status": shipment.shipment_status,
        "payment_mode": shipment.payment_mode,
        "pincode": shipment.pincode,
    }

    decision = await active_agent.respond(
        customer_message=customer_text,
        shipment_context=shipment_context,
        history=history,
        preferred_language=_normalize_language(conversation.detected_language),
    )

    # Carry forward pending/suggested reattempt date & slot when the customer confirms
    # (e.g., "yes sure") without repeating the date in the same message.
    if decision.action_type == "schedule_reattempt":
        prior_actions = sorted(conversation.agent_actions, key=lambda a: (a.created_at, a.id))
        last_reattempt = next(
            (a for a in reversed(prior_actions) if a.action_type == "schedule_reattempt"),
            None,
        )
        details = (last_reattempt.action_details or {}) if last_reattempt else {}

        recovered_date = decision.extracted_date
        if not recovered_date and (decision.confirmed_by_customer or not decision.needs_confirmation):
            recovered_date = (
                details.get("suggested_date")
                or details.get("pending_date")
                or details.get("extracted_date")
            )
            if not recovered_date:
                # Fallback: check recent customer/agent messages for a natural date
                for item in reversed(history[-4:]):
                    parsed = parse_natural_date(item.get("text"))
                    if parsed is not None:
                        recovered_date = parsed.isoformat()
                        break

        recovered_slot = (
            normalize_time_slot(decision.extracted_time_slot)
            or details.get("suggested_slot")
            or details.get("pending_slot")
            or details.get("extracted_time_slot")
        )

        # Normalize natural date (e.g. "tomorrow", "Monday, 28 December 2026") to YYYY-MM-DD
        parsed_iso = parse_natural_date(recovered_date)
        normalized_date = parsed_iso.isoformat() if parsed_iso is not None else recovered_date

        decision = decision.model_copy(
            update={
                "extracted_date": normalized_date,
                "extracted_time_slot": recovered_slot,
            }
        )

        # Duplicate confirmation protection: if identical reattempt already succeeded, skip duplicate writeback
        if normalized_date and (decision.confirmed_by_customer or not decision.needs_confirmation):
            candidate_key = build_idempotency_key(
                conversation_id=conversation.id,
                action_type="schedule_reattempt",
                awb=shipment.awb,
                payload={"date": normalized_date, "slot": recovered_slot},
            )
            already_done = any(
                a.action_type == "schedule_reattempt"
                and a.action_status in ("completed", "simulated_local_sample")
                and (a.action_details or {}).get("idempotency_key") == candidate_key
                for a in prior_actions
            )
            if already_done:
                dup_resolution = ResolutionResult(
                    action_type="schedule_reattempt",
                    status="already_scheduled",
                    executed=False,
                    tms_writeback_executed=False,
                    data_source=shipment.data_source,
                    is_sample_data=shipment.data_source == "local_sample",
                    idempotency_key=candidate_key,
                    message=f"Reattempt for {normalized_date} is already scheduled.",
                )
                await add_message(
                    session,
                    conversation_id=conversation.id,
                    sender_type="agent",
                    message_text=f"Your delivery reattempt for {normalized_date} is already scheduled.",
                    language=decision.detected_language,
                )
                await session.commit()
                return conversation, decision, dup_resolution

    await add_timeline_event(
        session,
        shipment_id=shipment.id,
        event_type="ai_decision",
        event_description=(
            f"AI decided action='{decision.action_type}' "
            f"(intent='{decision.intent}', lang='{decision.detected_language}', "
            f"needs_confirmation={decision.needs_confirmation})."
        ),
        event_source="ai_agent",
    )

    # Execute validated resolution logic & TMS write-back BEFORE replying to customer
    resolution = await execute_resolution_action(
        conversation_id=conversation.id,
        awb=shipment.awb,
        decision=decision,
        shipment_data_source=shipment.data_source,
        current_pincode=shipment.pincode,
        current_payment_mode=shipment.payment_mode,
        tms_api_key=tms_api_key,
        tms_client_override=tms_client_override,
    )

    # Compose final agent reply ONLY after action outcome is known
    final_reply = decision.reply_text
    if resolution.customer_suffix and resolution.status in (
        "completed",
        "simulated_local_sample",
        "failed",
        "validation_failed",
        "unserviceable",
        "pending_writeback",
    ):
        final_reply = f"{decision.reply_text} {resolution.customer_suffix}".strip()

    final_decision = decision.model_copy(update={"reply_text": final_reply})

    await add_message(
        session,
        conversation_id=conversation.id,
        sender_type="agent",
        message_text=final_reply,
        language=decision.detected_language,
    )
    await add_agent_action(
        session,
        conversation_id=conversation.id,
        action_type=decision.action_type,
        action_status=resolution.status,
        action_details={
            "intent": decision.intent,
            "needs_confirmation": decision.needs_confirmation,
            "confirmed_by_customer": decision.confirmed_by_customer,
            "extracted_date": decision.extracted_date,
            "extracted_time_slot": decision.extracted_time_slot,
            "extracted_address": decision.extracted_address,
            "extracted_pincode": decision.extracted_pincode,
            "safety_notes": decision.safety_notes,
            "used_fallback": decision.used_fallback,
            "tms_writeback_executed": resolution.tms_writeback_executed,
            "data_source": resolution.data_source,
            "is_sample_data": resolution.is_sample_data,
            "idempotency_key": resolution.idempotency_key,
            "resolution_message": resolution.message,
            **resolution.details,
        },
    )

    # Record action & write-back result in shipment_timeline
    if resolution.status in ("completed", "simulated_local_sample", "failed", "unserviceable", "validation_failed", "pending_writeback"):
        await add_timeline_event(
            session,
            shipment_id=shipment.id,
            event_type="tms_writeback_result",
            event_description=f"[{resolution.data_source}] {resolution.action_type} -> {resolution.status}: {resolution.message}",
            event_source=resolution.data_source if resolution.data_source != "none" else "system",
        )

    # Apply confirmed/simulated shipment & customer updates
    conversation.detected_language = decision.detected_language
    if resolution.executed:
        if resolution.shipment_status_update:
            shipment.shipment_status = resolution.shipment_status_update
        if resolution.payment_mode_update:
            shipment.payment_mode = resolution.payment_mode_update
        if resolution.address_update:
            shipment.delivery_address = resolution.address_update
        if resolution.pincode_update:
            shipment.pincode = resolution.pincode_update

    if decision.action_type == "opt_out":
        customer.opt_out = True
        conversation.conversation_status = "closed"
        conversation.resolution_type = "opt_out"
        conversation.completed_at = datetime.now(timezone.utc)
        await add_timeline_event(
            session,
            shipment_id=shipment.id,
            event_type="final_resolution",
            event_description=f"Customer opted out (status={resolution.status}).",
            event_source="ai_agent",
        )
    elif decision.action_type == "escalate_human" or resolution.status == "failed":
        conversation.conversation_status = "escalated"
        conversation.resolution_type = "human_takeover"
    elif resolution.status in ("completed", "simulated_local_sample"):
        conversation.conversation_status = "resolved"
        conversation.resolution_type = decision.action_type
        conversation.completed_at = datetime.now(timezone.utc)
        await add_timeline_event(
            session,
            shipment_id=shipment.id,
            event_type="final_resolution",
            event_description=f"Resolved via {decision.action_type} (status={resolution.status}, source={resolution.data_source}).",
            event_source=resolution.data_source,
        )

    await session.commit()
    return conversation, final_decision, resolution


async def takeover_conversation(
    session: AsyncSession,
    *,
    conversation_id: int,
    operator_name: str = "Operations Operator",
    note: str | None = None,
) -> Conversation:
    """Pause AI automation and transfer control of a conversation to a human operator."""
    conversation = await get_conversation_detail(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")

    conversation.conversation_status = "human_takeover"
    conversation.resolution_type = "human_takeover"

    await add_agent_action(
        session,
        conversation_id=conversation.id,
        action_type="human_takeover",
        action_status="completed",
        action_details={"operator": operator_name.strip()[:100], "note": note},
    )
    await add_timeline_event(
        session,
        shipment_id=conversation.shipment_id,
        event_type="human_takeover",
        event_description=f"Conversation #{conversation.id} taken over by {operator_name}.",
        event_source="human_operator",
    )
    await session.commit()
    return conversation


async def handback_conversation(
    session: AsyncSession,
    *,
    conversation_id: int,
    operator_name: str = "Operations Operator",
) -> Conversation:
    """Safely return a human_takeover conversation back to open AI-assisted status."""
    conversation = await get_conversation_detail(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")
    if conversation.conversation_status == "closed":
        raise HTTPException(status_code=400, detail="Cannot hand back a closed/opted-out conversation.")

    conversation.conversation_status = "open"
    await add_agent_action(
        session,
        conversation_id=conversation.id,
        action_type="handback_to_ai",
        action_status="completed",
        action_details={"operator": operator_name.strip()[:100]},
    )
    await add_timeline_event(
        session,
        shipment_id=conversation.shipment_id,
        event_type="handback_to_ai",
        event_description=f"Conversation #{conversation.id} handed back to AI by {operator_name}.",
        event_source="human_operator",
    )
    await session.commit()
    return conversation


async def send_operator_message(
    session: AsyncSession,
    *,
    conversation_id: int,
    text: str,
    operator_name: str = "Operations Operator",
) -> Conversation:
    """Save a human operator message in PostgreSQL."""
    conversation = await get_conversation_detail(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found.")

    sanitized = mask_pii_in_text(text.strip())
    await add_message(
        session,
        conversation_id=conversation.id,
        sender_type="human",
        message_text=sanitized,
        language=conversation.detected_language,
    )
    await add_timeline_event(
        session,
        shipment_id=conversation.shipment_id,
        event_type="human_message",
        event_description=f"Operator ({operator_name}) replied in conversation #{conversation.id}.",
        event_source="human_operator",
    )
    await session.commit()
    return conversation
