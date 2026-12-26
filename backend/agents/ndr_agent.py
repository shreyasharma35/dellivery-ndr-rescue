"""NDR delivery recovery conversation agent powered by Gemini with safety guardrails."""

from datetime import datetime, timedelta
import json
import logging
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from agents.gemini_provider import GeminiProvider, GeminiProviderError, gemini_provider
from agents.safety import (
    build_fallback_decision,
    build_opening_message,
    build_opt_out_decision,
    detect_language,
    is_opt_out_message,
    sanitize_reply,
)
from schemas.agent import AgentDecision, SupportedLanguage
from utils.privacy import mask_pii_in_text

logger = logging.getLogger("dellivery-ndr-rescue.agent")

try:
    _IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    from datetime import timezone
    _IST = timezone(timedelta(hours=5, minutes=30))

SYSTEM_INSTRUCTION = """You are Dellivery's AI delivery recovery assistant helping customers resolve failed (NDR) deliveries.

Supported languages: english, hindi, hinglish, tamil.
Always reply in the same language the customer uses (or their preferred language).

You must handle these situations politely and accurately:
- Customer unavailable
- Address incomplete or incorrect
- Customer asks for another delivery attempt (reattempt)
- Customer refuses delivery (RTO confirmation)
- Customer requests a delivery date or time slot
- Customer shares corrected address or landmark
- Customer sends unclear or unrelated messages
- Customer sends STOP or asks to opt out

STRICT SAFETY RULES:
1. NEVER promise refunds, discounts, cashback, or unsupported services.
2. NEVER invent shipment status updates or tracking events.
3. NEVER claim that a TMS update has already been executed. Only say the request has been noted / pending confirmation or processing.
4. For sensitive actions (schedule_reattempt, update_address, change_payment_mode, confirm_rto), set needs_confirmation=true unless the customer clearly confirmed it. When the customer confirms a previously proposed date/slot (e.g. "yes", "yes sure", "ok", "haan"), set confirmed_by_customer=true, needs_confirmation=false, and carry forward the exact YYYY-MM-DD extracted_date and extracted_time_slot.
5. Reattempt dates MUST be in YYYY-MM-DD format (IST), between today and today+3, and NEVER on Sunday. If the customer asks for Sunday (including if tomorrow is Sunday), explain that Sunday delivery is unavailable and suggest the next valid date from the allowed dates list.
6. Allowed slots are ONLY "morning", "afternoon", "evening" (or null).
7. Never ask for passwords, OTPs, card numbers, or unnecessary personal details.

Return ONLY a valid JSON object matching this exact schema:
{
  "reply_text": "string (concise, polite reply in the customer's language)",
  "detected_language": "english" | "hindi" | "hinglish" | "tamil",
  "intent": "short snake_case label",
  "action_type": "none" | "ask_clarification" | "schedule_reattempt" | "update_address" | "change_payment_mode" | "confirm_rto" | "opt_out" | "escalate_human",
  "needs_confirmation": true | false,
  "confirmed_by_customer": true | false,
  "extracted_date": "YYYY-MM-DD or null",
  "extracted_time_slot": "string or null",
  "extracted_address": "string or null",
  "extracted_pincode": "6-digit string or null",
  "safety_notes": "string or null"
}
"""


class NDRConversationAgent:
    """Orchestrates multilingual NDR recovery conversations with strict validation."""

    def __init__(self, provider: GeminiProvider | None = None) -> None:
        self.provider = provider or gemini_provider

    def create_opening_message(
        self,
        *,
        customer_name: str,
        awb: str,
        ndr_reason: str,
        preferred_language: SupportedLanguage = "english",
    ) -> str:
        return build_opening_message(
            customer_name=customer_name,
            awb=awb,
            ndr_reason=ndr_reason,
            language=preferred_language,
        )

    async def respond(
        self,
        *,
        customer_message: str,
        shipment_context: dict[str, Any],
        history: list[dict[str, str]],
        preferred_language: SupportedLanguage = "english",
    ) -> AgentDecision:
        """Process a customer reply and return a validated AgentDecision."""
        detected_lang = detect_language(customer_message, fallback=preferred_language)

        # 1. Deterministic opt-out handling (never depends on LLM availability)
        if is_opt_out_message(customer_message):
            logger.info("Customer opt-out detected deterministically.")
            return build_opt_out_decision(detected_lang)

        # 2. Mask any PII embedded inside free text before sending to Gemini
        masked_context = {
            "awb": shipment_context.get("awb"),
            "ndr_reason": shipment_context.get("ndr_reason"),
            "shipment_status": shipment_context.get("shipment_status"),
            "payment_mode": shipment_context.get("payment_mode"),
            "pincode": shipment_context.get("pincode"),
            "preferred_language": preferred_language,
        }
        masked_history = [
            {
                "sender": h.get("sender", "customer"),
                "text": mask_pii_in_text(str(h.get("text", "")))[:500],
            }
            for h in history[-8:]
        ]
        safe_message = mask_pii_in_text(customer_message)

        now_ist = datetime.now(_IST).date()
        allowed_dates = [
            (now_ist + timedelta(days=i)).strftime("%Y-%m-%d (%A)")
            for i in range(4)
            if (now_ist + timedelta(days=i)).weekday() != 6
        ]
        calendar_context = {
            "today_ist": now_ist.strftime("%Y-%m-%d (%A)"),
            "tomorrow_ist": (now_ist + timedelta(days=1)).strftime("%Y-%m-%d (%A)"),
            "allowed_reattempt_dates_ist": allowed_dates,
        }

        user_prompt = (
            "Current IST calendar context:\n"
            f"{json.dumps(calendar_context, ensure_ascii=False)}\n\n"
            "Shipment context (PII masked):\n"
            f"{json.dumps(masked_context, ensure_ascii=False)}\n\n"
            "Recent conversation history:\n"
            f"{json.dumps(masked_history, ensure_ascii=False)}\n\n"
            f"Latest customer message:\n{safe_message}\n"
        )

        # 3. Call Gemini and validate structured JSON output
        try:
            raw_decision = await self.provider.generate_json(
                system_instruction=SYSTEM_INSTRUCTION,
                user_prompt=user_prompt,
            )
            decision = AgentDecision.model_validate(raw_decision)
        except GeminiProviderError as exc:
            logger.warning("Gemini unavailable; using safe fallback: %s", exc.message)
            return build_fallback_decision(detected_lang, f"Gemini unavailable: {exc.message}")
        except ValidationError as exc:
            logger.warning("Gemini returned schema-invalid decision (%d errors).", len(exc.errors()))
            return build_fallback_decision(detected_lang, "Invalid structured decision from AI provider.")

        # 4. Run post-generation safety filter
        safe_reply, safety_note = sanitize_reply(decision.reply_text, decision.detected_language)
        if safety_note:
            decision = decision.model_copy(
                update={
                    "reply_text": safe_reply,
                    "safety_notes": safety_note,
                    "action_type": "escalate_human",
                }
            )

        return decision


ndr_agent = NDRConversationAgent()
