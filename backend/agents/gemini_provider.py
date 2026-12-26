"""Gemini REST API provider using HTTPX (backend-only, never exposes API key)."""

import json
import logging
from typing import Any

import httpx

from config import settings

logger = logging.getLogger("dellivery-ndr-rescue.gemini")

_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProviderError(Exception):
    """Raised when Gemini is unconfigured, unreachable, or returns invalid output."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GeminiProvider:
    """Async HTTPX client for Google Gemini structured JSON generation."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._explicit_api_key = api_key
        self._explicit_model = model
        self.timeout = timeout if timeout is not None else settings.GEMINI_TIMEOUT
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    @property
    def api_key(self) -> str:
        return (self._explicit_api_key if self._explicit_api_key is not None else settings.GEMINI_API_KEY).strip()

    @property
    def model(self) -> str:
        return (self._explicit_model or settings.GEMINI_MODEL or "gemini-3.5-flash-lite").strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=_GEMINI_BASE_URL,
                timeout=httpx.Timeout(self.timeout),
                transport=self._transport,
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def generate_json(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        """Call Gemini generateContent and return parsed JSON dict."""
        if not self.is_configured():
            raise GeminiProviderError("GEMINI_API_KEY is not configured.", status_code=503)

        client = self._get_client()
        endpoint = f"/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,  # Header avoids leaking key in URLs/logs
        }

        try:
            logger.info("Gemini request: model=%s", self.model)
            response = await client.post(endpoint, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise GeminiProviderError("Gemini request timed out.", status_code=504) from exc
        except httpx.RequestError as exc:
            raise GeminiProviderError(f"Gemini network error ({type(exc).__name__}).", status_code=502) from exc

        if response.status_code >= 400:
            logger.warning("Gemini returned HTTP %d", response.status_code)
            raise GeminiProviderError(
                f"Gemini API error (HTTP {response.status_code}).",
                status_code=502,
            )

        try:
            data = response.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise GeminiProviderError("Gemini returned no candidates.", status_code=502)
            parts = (candidates[0].get("content") or {}).get("parts") or []
            raw_text = "".join(str(p.get("text", "")) for p in parts).strip()
            if not raw_text:
                raise GeminiProviderError("Gemini returned an empty response.", status_code=502)
            parsed = json.loads(raw_text)
            if not isinstance(parsed, dict):
                raise GeminiProviderError("Gemini JSON output was not an object.", status_code=502)
            return parsed
        except GeminiProviderError:
            raise
        except (ValueError, KeyError, TypeError) as exc:
            raise GeminiProviderError("Gemini returned invalid JSON output.", status_code=502) from exc


gemini_provider = GeminiProvider()
