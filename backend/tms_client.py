"""Asynchronous client for the Dellivery TMS Sandbox API.

Phase 3 scope:
- Read-only integrations: NDR listing, single shipment lookup, pincode serviceability,
  and connectivity check.
- Shared per-API-key rate limiter (30 requests/minute by default).
- Automatic retry with exponential backoff for 5xx and transient network errors.
- HTTP 429 handling respecting the Retry-After header.
- No retries on non-retryable 4xx errors (400, 401, 403, 404, 422, etc.).
- Idempotency-Key header support prepared for future write operations (no write
  calls are executed in Phase 3).
"""

import asyncio
import hashlib
import logging
import time
import uuid
from collections import deque
from typing import Any

import httpx

from config import settings

logger = logging.getLogger("dellivery-ndr-rescue.tms")


# ---------------------------------------------------------------------------
# Custom exceptions (never include raw API keys in messages)
# ---------------------------------------------------------------------------


class TMSClientError(Exception):
    """Base error for TMS client failures."""

    def __init__(self, message: str, status_code: int = 502, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail


class TMSNotConfiguredError(TMSClientError):
    """Raised when TMS_API_KEY is missing."""

    def __init__(self, message: str = "TMS_API_KEY is not configured in backend/.env") -> None:
        super().__init__(message=message, status_code=503)


class TMSAuthError(TMSClientError):
    """Raised on HTTP 401/403 authentication or authorization failures."""

    def __init__(self, message: str = "TMS authentication failed. Check your API key.", status_code: int = 401) -> None:
        super().__init__(message=message, status_code=status_code)


class TMSNotFoundError(TMSClientError):
    """Raised on HTTP 404 responses."""

    def __init__(self, message: str = "Requested TMS resource was not found.", detail: Any = None) -> None:
        super().__init__(message=message, status_code=404, detail=detail)


class TMSBadRequestError(TMSClientError):
    """Raised on non-retryable 4xx client errors (400, 422, etc.)."""

    def __init__(self, message: str = "TMS rejected the request.", status_code: int = 400, detail: Any = None) -> None:
        super().__init__(message=message, status_code=status_code, detail=detail)


class TMSRateLimitError(TMSClientError):
    """Raised when HTTP 429 persists past max retries."""

    def __init__(self, message: str = "TMS rate limit exceeded. Please try again shortly.", retry_after: float | None = None) -> None:
        super().__init__(message=message, status_code=429, detail={"retry_after": retry_after} if retry_after is not None else None)
        self.retry_after = retry_after


class TMSServerError(TMSClientError):
    """Raised on 5xx responses after retries are exhausted."""

    def __init__(
        self,
        message: str = "TMS server returned a temporary error.",
        status_code: int = 502,
        detail: Any = None,
    ) -> None:
        super().__init__(message=message, status_code=status_code, detail=detail)


class TMSTimeoutError(TMSClientError):
    """Raised when a TMS request times out after retries."""

    def __init__(self, message: str = "TMS request timed out.") -> None:
        super().__init__(message=message, status_code=504)


# ---------------------------------------------------------------------------
# Shared per-API-key rate limiter (30 requests / 60 seconds by default)
# ---------------------------------------------------------------------------


class _SlidingWindowRateLimiter:
    """Thread/async-safe per-key sliding-window rate limiter."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0) -> None:
        self.max_requests = max(1, max_requests)
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._lock = asyncio.Lock()

    def _key_fingerprint(self, api_key: str) -> str:
        # Hash so the raw key is never stored as a dict key or logged.
        return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16]

    async def acquire(self, api_key: str) -> None:
        bucket_id = self._key_fingerprint(api_key)
        while True:
            async with self._lock:
                now = time.monotonic()
                bucket = self._buckets.setdefault(bucket_id, deque())
                cutoff = now - self.window_seconds
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()

                if len(bucket) < self.max_requests:
                    bucket.append(now)
                    return

                wait_seconds = max(0.05, self.window_seconds - (now - bucket[0]))

            logger.warning(
                "TMS local rate limit reached (%d/%ds); waiting %.2fs",
                self.max_requests,
                int(self.window_seconds),
                wait_seconds,
            )
            await asyncio.sleep(wait_seconds)


_shared_rate_limiter = _SlidingWindowRateLimiter(
    max_requests=settings.TMS_RATE_LIMIT_PER_MINUTE,
    window_seconds=60.0,
)


def _parse_retry_after(header_value: str | None) -> float | None:
    if not header_value:
        return None
    try:
        return max(0.0, float(header_value.strip()))
    except ValueError:
        return None


def _safe_error_detail(response: httpx.Response) -> str:
    """Extract a short, safe error summary from flat or nested TMS error JSON."""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            nested_error = payload.get("error")
            if isinstance(nested_error, dict):
                code = str(nested_error.get("code") or "").strip()[:64]
                message = str(nested_error.get("message") or "").strip()[:200]
                if code and message:
                    return f"{code}: {message}"
                if message:
                    return message
                if code:
                    return code
            for field in ("detail", "message", "error"):
                value = payload.get(field)
                if isinstance(value, str) and value.strip():
                    return value.strip()[:200]
    except Exception:
        pass
    return f"HTTP {response.status_code}"


class TMSClient:
    """Reusable asynchronous HTTPX client for the Dellivery TMS Sandbox API."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or settings.TMS_BASE_URL).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.TMS_API_KEY
        self.timeout = timeout if timeout is not None else settings.TMS_TIMEOUT
        self.max_retries = max_retries if max_retries is not None else settings.TMS_MAX_RETRIES
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(self.timeout),
                transport=self._transport,
            )
        return self._client

    async def aclose(self) -> None:
        """Close the underlying HTTPX connection pool cleanly."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _build_headers(
        self,
        *,
        require_auth: bool = True,
        idempotency_key: str | None = None,
    ) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if require_auth:
            if not self.is_configured():
                raise TMSNotConfiguredError()
            headers["Authorization"] = f"Bearer {self.api_key.strip()}"
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    @staticmethod
    def new_idempotency_key() -> str:
        """Generate a unique Idempotency-Key for future write operations."""
        return str(uuid.uuid4())

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        require_auth: bool = True,
        idempotency_key: str | None = None,
    ) -> Any:
        headers = self._build_headers(
            require_auth=require_auth,
            idempotency_key=idempotency_key,
        )
        client = self._get_client()
        method_upper = method.upper()

        last_exc: Exception | None = None

        for attempt in range(self.max_retries + 1):
            if require_auth:
                await _shared_rate_limiter.acquire(self.api_key)

            try:
                logger.info("TMS request: %s %s (attempt %d/%d)", method_upper, path, attempt + 1, self.max_retries + 1)
                response = await client.request(
                    method_upper,
                    path,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            except httpx.TimeoutException as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    delay = min(2 ** attempt, 8)
                    logger.warning("TMS timeout on %s %s; retrying in %ds", method_upper, path, delay)
                    await asyncio.sleep(delay)
                    continue
                raise TMSTimeoutError() from exc
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    delay = min(2 ** attempt, 8)
                    logger.warning("TMS network error on %s %s (%s); retrying in %ds", method_upper, path, type(exc).__name__, delay)
                    await asyncio.sleep(delay)
                    continue
                raise TMSClientError(f"Could not connect to TMS ({type(exc).__name__}).", status_code=502) from exc

            status = response.status_code

            if 200 <= status < 300:
                if not response.content:
                    return {}
                try:
                    return response.json()
                except ValueError as exc:
                    raise TMSClientError("TMS returned invalid JSON.", status_code=502) from exc

            # Rate limit: respect Retry-After and retry
            if status == 429:
                retry_after = _parse_retry_after(response.headers.get("Retry-After"))
                if attempt < self.max_retries:
                    delay = retry_after if retry_after is not None else min(2 ** attempt, 8)
                    logger.warning("TMS 429 rate limited on %s %s; retrying in %.2fs", method_upper, path, delay)
                    await asyncio.sleep(delay)
                    continue
                raise TMSRateLimitError(retry_after=retry_after)

            # Temporary server errors: retry with exponential backoff
            if 500 <= status < 600:
                detail = _safe_error_detail(response)
                if attempt < self.max_retries:
                    delay = min(2 ** attempt, 8)
                    logger.warning(
                        "TMS %d on %s %s (%s); retrying in %ds",
                        status,
                        method_upper,
                        path,
                        detail,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise TMSServerError(
                    f"TMS server error (HTTP {status}): {detail}",
                    status_code=502,
                    detail={"upstream_status": status, "upstream_error": detail},
                )

            # Non-retryable 4xx errors: fail immediately
            detail = _safe_error_detail(response)
            if status in (401, 403):
                raise TMSAuthError(f"TMS authentication failed (HTTP {status}). Check your API key.", status_code=status)
            if status == 404:
                raise TMSNotFoundError(f"Resource not found in TMS: {path}", detail=detail)
            raise TMSBadRequestError(f"TMS rejected the request (HTTP {status}): {detail}", status_code=status, detail=detail)

        if isinstance(last_exc, httpx.TimeoutException):
            raise TMSTimeoutError() from last_exc
        raise TMSClientError("TMS request failed after retries.", status_code=502)

    # -----------------------------------------------------------------------
    # Read-only endpoints (Phase 3)
    # -----------------------------------------------------------------------

    async def list_ndr(
        self,
        *,
        status: str = "open",
        page: int = 1,
        per_page: int = 50,
    ) -> dict[str, Any]:
        """Fetch a single page of NDR records from GET /v1/ndr."""
        data = await self._request(
            "GET",
            "/v1/ndr",
            params={"status": status, "page": page, "per_page": per_page},
        )
        if isinstance(data, dict):
            return data
        return {"items": data, "page": page, "per_page": per_page, "next_page": None}

    async def list_ndr_all_pages(
        self,
        *,
        status: str = "open",
        per_page: int = 50,
        max_pages: int = 10,
    ) -> dict[str, Any]:
        """Helper to follow `next_page` safely up to `max_pages`."""
        items: list[Any] = []
        page: int | None = 1
        pages_fetched = 0
        last_meta: dict[str, Any] = {}

        while page is not None and pages_fetched < max_pages:
            resp = await self.list_ndr(status=status, page=page, per_page=per_page)
            pages_fetched += 1
            last_meta = {k: v for k, v in resp.items() if k not in {"items", "data", "results", "ndr_events"}}
            page_items = (
                resp.get("items")
                or resp.get("data")
                or resp.get("results")
                or resp.get("ndr_events")
                or []
            )
            if isinstance(page_items, list):
                items.extend(page_items)
            next_page = resp.get("next_page")
            page = int(next_page) if next_page not in (None, False, 0, "") else None

        return {
            **last_meta,
            "items": items,
            "pages_fetched": pages_fetched,
            "next_page": page,
        }

    async def get_shipment(self, awb: str) -> dict[str, Any]:
        """Fetch shipment details from GET /v1/shipments/{awb}."""
        return await self._request("GET", f"/v1/shipments/{awb.strip()}")

    async def get_pincode(self, pincode: str) -> dict[str, Any]:
        """Check pincode serviceability from GET /v1/pincodes/{pincode}."""
        return await self._request("GET", f"/v1/pincodes/{pincode.strip()}")

    async def get_ndr_by_awb(self, awb: str, *, search_pages: int = 3) -> dict[str, Any]:
        """Find an NDR record by AWB (checks open then closed, and enriches with shipment lookup)."""
        target = awb.strip().upper()
        for status in ("open", "closed"):
            page_data = await self.list_ndr_all_pages(status=status, per_page=50, max_pages=search_pages)
            for item in page_data.get("items", []):
                if isinstance(item, dict):
                    item_awb = str(item.get("awb") or item.get("tracking_number") or "").strip().upper()
                    if item_awb == target:
                        return {"status_bucket": status, "ndr": item}
        raise TMSNotFoundError(f"NDR record for AWB '{awb}' was not found in the first {search_pages} pages.")

    async def check_connectivity(self) -> dict[str, Any]:
        """Verify TMS configuration and authentication with a lightweight read-only request."""
        if not self.is_configured():
            return {
                "configured": False,
                "connected": False,
                "base_url": self.base_url,
                "message": "TMS_API_KEY is not set in backend/.env",
            }
        try:
            data = await self.list_ndr(status="open", page=1, per_page=1)
            keys = list(data.keys()) if isinstance(data, dict) else []
            return {
                "configured": True,
                "connected": True,
                "base_url": self.base_url,
                "response_keys": keys,
                "message": "Successfully authenticated with the Dellivery TMS sandbox.",
            }
        except TMSClientError as exc:
            return {
                "configured": True,
                "connected": False,
                "base_url": self.base_url,
                "status_code": exc.status_code,
                "message": exc.message,
            }

    # -----------------------------------------------------------------------
    # Write endpoints (Phase 6 — always send Idempotency-Key)
    # -----------------------------------------------------------------------

    async def schedule_reattempt(
        self,
        awb: str,
        *,
        date: str,
        slot: str | None = None,
        notes: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/shipments/{awb}/reattempt with Idempotency-Key."""
        body: dict[str, Any] = {"date": date}
        if slot:
            body["slot"] = slot
        if notes:
            body["notes"] = notes
        return await self._request(
            "POST",
            f"/v1/shipments/{awb.strip()}/reattempt",
            json_body=body,
            idempotency_key=idempotency_key or self.new_idempotency_key(),
        )

    async def update_address(
        self,
        awb: str,
        *,
        address: str,
        pincode: str,
        landmark: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/shipments/{awb}/address with Idempotency-Key."""
        body: dict[str, Any] = {"address": address, "pincode": pincode}
        if landmark:
            body["landmark"] = landmark
        return await self._request(
            "POST",
            f"/v1/shipments/{awb.strip()}/address",
            json_body=body,
            idempotency_key=idempotency_key or self.new_idempotency_key(),
        )

    async def change_payment_mode(
        self,
        awb: str,
        *,
        payment_mode: str = "PREPAID",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/shipments/{awb}/payment-mode with Idempotency-Key."""
        return await self._request(
            "POST",
            f"/v1/shipments/{awb.strip()}/payment-mode",
            json_body={"payment_mode": payment_mode.upper()},
            idempotency_key=idempotency_key or self.new_idempotency_key(),
        )

    async def confirm_rto(
        self,
        awb: str,
        *,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/shipments/{awb}/rto with Idempotency-Key."""
        body: dict[str, Any] = {}
        if reason:
            body["reason"] = reason
        return await self._request(
            "POST",
            f"/v1/shipments/{awb.strip()}/rto",
            json_body=body,
            idempotency_key=idempotency_key or self.new_idempotency_key(),
        )

    async def opt_out(
        self,
        awb: str,
        *,
        reason: str = "Customer requested STOP/opt-out",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """POST /v1/shipments/{awb}/opt-out with Idempotency-Key."""
        return await self._request(
            "POST",
            f"/v1/shipments/{awb.strip()}/opt-out",
            json_body={"reason": reason},
            idempotency_key=idempotency_key or self.new_idempotency_key(),
        )


# Shared application-level client instance (closed on FastAPI shutdown)
tms_client = TMSClient()
