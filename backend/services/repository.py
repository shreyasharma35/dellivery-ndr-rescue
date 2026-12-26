"""Reusable async CRUD helpers for PostgreSQL models (Phase 4)."""

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import (
    AgentAction,
    Conversation,
    Customer,
    Message,
    NDREvent,
    Shipment,
    ShipmentTimeline,
)
from utils.sample_tms_data import SAMPLE_SHIPMENTS


async def get_or_create_customer(
    session: AsyncSession,
    *,
    customer_name: str,
    phone: str,
    email: str | None = None,
    preferred_language: str = "english",
    data_source: str = "live_tms",
) -> tuple[Customer, bool]:
    """Return existing customer by phone or create a new one (no duplicates)."""
    cleaned_phone = phone.strip()
    result = await session.execute(select(Customer).where(Customer.phone == cleaned_phone))
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing, False

    customer = Customer(
        customer_name=customer_name.strip(),
        phone=cleaned_phone,
        email=email,
        preferred_language=preferred_language,
        data_source=data_source,
    )
    session.add(customer)
    await session.flush()
    return customer, True


async def create_shipment_if_not_exists(
    session: AsyncSession,
    *,
    awb: str,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None = None,
    delivery_address: str = "",
    pincode: str,
    shipment_status: str = "ndr",
    payment_mode: str = "COD",
    preferred_language: str = "english",
    data_source: str = "live_tms",
) -> tuple[Shipment, bool]:
    """Insert a shipment only if its AWB does not already exist."""
    cleaned_awb = awb.strip()
    result = await session.execute(select(Shipment).where(Shipment.awb == cleaned_awb))
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing, False

    customer, _ = await get_or_create_customer(
        session,
        customer_name=customer_name,
        phone=customer_phone,
        email=customer_email,
        preferred_language=preferred_language,
        data_source=data_source,
    )

    shipment = Shipment(
        awb=cleaned_awb,
        customer_id=customer.id,
        customer_name=customer_name.strip(),
        customer_phone=customer_phone.strip(),
        customer_email=customer_email,
        delivery_address=delivery_address,
        pincode=pincode.strip(),
        shipment_status=shipment_status,
        payment_mode=payment_mode,
        data_source=data_source,
    )
    session.add(shipment)
    await session.flush()
    return shipment, True


async def add_ndr_event(
    session: AsyncSession,
    *,
    shipment_id: int,
    reason_code: str,
    reason_description: str,
    event_status: str = "open",
    language: str = "english",
    data_source: str = "live_tms",
) -> NDREvent:
    event = NDREvent(
        shipment_id=shipment_id,
        reason_code=reason_code,
        reason_description=reason_description,
        event_status=event_status,
        language=language,
        data_source=data_source,
    )
    session.add(event)
    await session.flush()
    return event


async def create_conversation(
    session: AsyncSession,
    *,
    shipment_id: int,
    customer_id: int,
    conversation_status: str = "open",
    detected_language: str = "english",
    resolution_type: str | None = None,
) -> Conversation:
    conv = Conversation(
        shipment_id=shipment_id,
        customer_id=customer_id,
        conversation_status=conversation_status,
        detected_language=detected_language,
        resolution_type=resolution_type,
    )
    session.add(conv)
    await session.flush()
    return conv


async def add_message(
    session: AsyncSession,
    *,
    conversation_id: int,
    sender_type: str,
    message_text: str,
    language: str = "english",
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        sender_type=sender_type,
        message_text=message_text,
        language=language,
    )
    session.add(msg)
    await session.flush()
    return msg


async def add_agent_action(
    session: AsyncSession,
    *,
    conversation_id: int,
    action_type: str,
    action_status: str = "pending",
    action_details: dict[str, Any] | None = None,
) -> AgentAction:
    action = AgentAction(
        conversation_id=conversation_id,
        action_type=action_type,
        action_status=action_status,
        action_details=action_details,
    )
    session.add(action)
    await session.flush()
    return action


async def add_timeline_event(
    session: AsyncSession,
    *,
    shipment_id: int,
    event_type: str,
    event_description: str,
    event_source: str = "system",
) -> ShipmentTimeline:
    item = ShipmentTimeline(
        shipment_id=shipment_id,
        event_type=event_type,
        event_description=event_description,
        event_source=event_source,
    )
    session.add(item)
    await session.flush()
    return item


async def list_shipments(
    session: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    pincode: str | None = None,
    data_source: str | None = None,
    search: str | None = None,
) -> tuple[list[Shipment], int]:
    stmt = select(Shipment)
    count_stmt = select(func.count(Shipment.id))

    if status:
        stmt = stmt.where(Shipment.shipment_status == status)
        count_stmt = count_stmt.where(Shipment.shipment_status == status)
    if pincode:
        stmt = stmt.where(Shipment.pincode == pincode.strip())
        count_stmt = count_stmt.where(Shipment.pincode == pincode.strip())
    if data_source:
        stmt = stmt.where(Shipment.data_source == data_source)
        count_stmt = count_stmt.where(Shipment.data_source == data_source)
    if search:
        pattern = f"%{search.strip()}%"
        cond = or_(
            Shipment.awb.ilike(pattern),
            Shipment.customer_name.ilike(pattern),
        )
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = (await session.execute(count_stmt)).scalar_one()
    stmt = stmt.order_by(Shipment.created_at.desc()).offset((page - 1) * per_page).limit(per_page)
    items = list((await session.execute(stmt)).scalars().all())
    return items, int(total)


async def get_shipment_by_awb(session: AsyncSession, awb: str) -> Shipment | None:
    result = await session.execute(select(Shipment).where(Shipment.awb == awb.strip()))
    return result.scalar_one_or_none()


async def list_conversations(
    session: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 20,
    status: str | None = None,
    awb: str | None = None,
) -> tuple[list[Conversation], int]:
    stmt = select(Conversation)
    count_stmt = select(func.count(Conversation.id))

    if status:
        stmt = stmt.where(Conversation.conversation_status == status)
        count_stmt = count_stmt.where(Conversation.conversation_status == status)
    if awb:
        stmt = stmt.join(Shipment, Conversation.shipment_id == Shipment.id).where(Shipment.awb == awb.strip())
        count_stmt = count_stmt.join(Shipment, Conversation.shipment_id == Shipment.id).where(Shipment.awb == awb.strip())

    total = (await session.execute(count_stmt)).scalar_one()
    stmt = stmt.order_by(Conversation.started_at.desc()).offset((page - 1) * per_page).limit(per_page)
    items = list((await session.execute(stmt)).scalars().all())
    return items, int(total)


async def get_conversation_detail(session: AsyncSession, conversation_id: int) -> Conversation | None:
    stmt = (
        select(Conversation)
        .options(
            selectinload(Conversation.messages),
            selectinload(Conversation.agent_actions),
        )
        .where(Conversation.id == conversation_id)
        .execution_options(populate_existing=True)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_shipment_timeline(session: AsyncSession, awb: str) -> tuple[Shipment | None, list[ShipmentTimeline]]:
    shipment = await get_shipment_by_awb(session, awb)
    if shipment is None:
        return None, []
    stmt = (
        select(ShipmentTimeline)
        .where(ShipmentTimeline.shipment_id == shipment.id)
        .order_by(ShipmentTimeline.created_at.asc(), ShipmentTimeline.id.asc())
    )
    events = list((await session.execute(stmt)).scalars().all())
    return shipment, events


async def seed_sample_records(session: AsyncSession) -> dict[str, int]:
    """Insert clearly labelled demo records across all 7 tables without duplicates.

    All records are tagged `data_source="local_sample"`. Existing AWBs are skipped.
    """
    from datetime import datetime, timedelta, timezone

    created_customers = 0
    created_shipments = 0
    skipped_shipments = 0
    created_ndr_events = 0
    created_conversations = 0
    created_messages = 0
    created_actions = 0
    created_timeline = 0

    for idx, item in enumerate(SAMPLE_SHIPMENTS):
        existing_cust = (
            await session.execute(select(Customer).where(Customer.phone == item["phone"].strip()))
        ).scalar_one_or_none()
        if existing_cust is None:
            created_customers += 1

        shipment, was_created = await create_shipment_if_not_exists(
            session,
            awb=item["awb"],
            customer_name=item["customer_name"],
            customer_phone=item["phone"],
            delivery_address=item["address"],
            pincode=item["pincode"],
            shipment_status=item["status"],
            payment_mode=item["payment_mode"],
            preferred_language=item["preferred_language"],
            data_source="local_sample",
        )
        if not was_created:
            skipped_shipments += 1
            continue

        created_shipments += 1

        if item.get("opt_out") and shipment.customer_id is not None:
            cust = (
                await session.execute(select(Customer).where(Customer.id == shipment.customer_id))
            ).scalar_one_or_none()
            if cust is not None:
                cust.opt_out = True

        reason_code = item.get("reason_code") or item["ndr_reason"].upper().replace(" ", "_")[:64]
        await add_ndr_event(
            session,
            shipment_id=shipment.id,
            reason_code=reason_code,
            reason_description=item["ndr_reason"],
            event_status=item["ndr_status"],
            language=item["preferred_language"],
            data_source="local_sample",
        )
        created_ndr_events += 1

        await add_timeline_event(
            session,
            shipment_id=shipment.id,
            event_type="ndr_received",
            event_description=f"[LOCAL SAMPLE] NDR received: {item['ndr_reason']}",
            event_source="local_sample",
        )
        created_timeline += 1

        if shipment.customer_id is not None and item.get("messages"):
            conv_status = item.get("conversation_status", "open")
            conv = await create_conversation(
                session,
                shipment_id=shipment.id,
                customer_id=shipment.customer_id,
                conversation_status=conv_status,
                detected_language=item["preferred_language"],
                resolution_type=item.get("resolution_type"),
            )
            if conv_status in ("resolved", "closed"):
                conv.started_at = datetime.now(timezone.utc) - timedelta(minutes=6 + idx * 2)
                conv.completed_at = datetime.now(timezone.utc) - timedelta(minutes=1)
            created_conversations += 1

            for sender, text, lang in item["messages"]:
                await add_message(
                    session,
                    conversation_id=conv.id,
                    sender_type=sender,
                    message_text=text,
                    language=lang,
                )
                created_messages += 1

            action_spec = item.get("action")
            if action_spec:
                await add_agent_action(
                    session,
                    conversation_id=conv.id,
                    action_type=action_spec["action_type"],
                    action_status=action_spec["action_status"],
                    action_details={
                        "data_source": "local_sample",
                        "is_sample_data": True,
                        "tms_writeback_executed": False,
                        "note": action_spec.get("note"),
                    },
                )
                created_actions += 1
                await add_timeline_event(
                    session,
                    shipment_id=shipment.id,
                    event_type="action_recorded",
                    event_description=(
                        f"[LOCAL SAMPLE] {action_spec['action_type']} -> {action_spec['action_status']}"
                    ),
                    event_source="local_sample",
                )
                created_timeline += 1

    await session.commit()
    return {
        "created_customers": created_customers,
        "created_shipments": created_shipments,
        "skipped_duplicates": skipped_shipments,
        "created_ndr_events": created_ndr_events,
        "created_conversations": created_conversations,
        "created_messages": created_messages,
        "created_actions": created_actions,
        "created_timeline_events": created_timeline,
    }
