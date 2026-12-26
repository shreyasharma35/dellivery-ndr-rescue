# Architecture Documentation — Dellivery NDR Rescue

This document describes the implemented software architecture of **Dellivery NDR Rescue** based on the current codebase.

---

## 1. Architecture Overview

Dellivery NDR Rescue uses a **decoupled client-server architecture**:
- **Frontend**: A React 19 + Vite 8 single-page application (`frontend/`) implementing a dark-themed operations console with Recharts visualizations and a centralized `fetch` API layer (`frontend/src/services/api.js`).
- **Backend**: An asynchronous Python FastAPI service (`backend/`) organized into modular layers (`routes/`, `services/`, `agents/`, `models/`, `schemas/`, `utils/`).
- **Database**: PostgreSQL accessed asynchronously via SQLAlchemy 2.0 + `asyncpg`, with schema migrations managed by Alembic.
- **External Integrations**:
  - **Google Gemini REST API** (`gemini-3.5-flash-lite`) via async HTTPX for multilingual customer intent classification and reply generation.
  - **Dellivery TMS Sandbox API** via async HTTPX (`backend/tms_client.py`), currently blocked on upstream tenant creation (`HTTP 500`) and paired with an explicit, opt-in `local_sample` mode for local demonstrations.

---

## 2. High-Level Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["React + Vite Frontend (frontend/src)"]
        Router["App.jsx (React Router)"]
        Pages["Dashboard Pages<br/>Overview · Shipments · Conversations<br/>Analytics · LiveMonitoring · Settings"]
        ApiClient["services/api.js"]
        Router --> Pages --> ApiClient
    end

    subgraph Backend["FastAPI Backend (backend/)"]
        Main["main.py (CORS, Lifespan, Exception Handlers)"]
        Routes["routes/<br/>health.py · tms.py · data.py<br/>analytics.py · agent.py · eval.py"]
        ConvSvc["services/conversation_service.py"]
        ResSvc["services/resolution_service.py"]
        Repo["services/repository.py"]
        Agent["agents/ndr_agent.py + safety.py"]
        Gemini["agents/gemini_provider.py"]
        TMSClient["tms_client.py"]
        DBLayer["database.py + models/entities.py"]

        Main --> Routes
        Routes --> ConvSvc
        Routes --> Repo
        Routes --> TMSClient
        ConvSvc --> Agent
        ConvSvc --> ResSvc
        ConvSvc --> Repo
        Agent --> Gemini
        ResSvc --> TMSClient
        Repo --> DBLayer
    end

    ApiClient -->|"HTTP / JSON (VITE_API_BASE_URL)"| Main
    DBLayer -->|"asyncpg"| PG[("PostgreSQL<br/>(7 Tables)")]
    Gemini -->|"HTTPS (x-goog-api-key)"| GeminiAPI["Google Gemini API"]
    TMSClient -->|"HTTPS (Bearer + Idempotency-Key)"| TMSAPI["Dellivery TMS Sandbox"]
```

---

## 3. Backend Architecture

- **Application Entry Point (`backend/main.py`)**: Configures FastAPI with an `asynccontextmanager` lifespan that logs startup configuration flags (without secrets) and cleanly closes `gemini_provider`, `tms_client`, and the SQLAlchemy engine on shutdown. Registers `CORSMiddleware` using `CORS_ORIGINS` and global handlers for `HTTPException` and unhandled `500` errors.
- **Configuration (`backend/config.py`)**: Uses `python-dotenv` to load `backend/.env` into a central `Settings` class with helper methods (`is_tms_configured()`, `is_database_configured()`, `is_gemini_configured()`).
- **Routing (`backend/routes/`)**:
  - `health.py`: `/health` and `/api/health`.
  - `tms.py`: Read-only TMS proxy (`/api/tms/status`, `/api/ndr`, `/api/ndr/{awb}`, `/api/pincodes/{pincode}`).
  - `data.py`: PostgreSQL endpoints (`/api/db/status`, `/api/shipments`, `/api/shipments/{awb}`, `/api/shipments/{awb}/full`, `/api/shipments/{awb}/timeline`, `/api/conversations`, `/api/conversations/{conversation_id}`, `/api/sample/seed`).
  - `analytics.py`: Real PostgreSQL aggregations (`/api/analytics/overview`).
  - `agent.py`: AI conversations & human takeover (`/api/agent/status`, `/api/conversations/start`, `/api/conversations/{id}/messages`, `/takeover`, `/handback`, `/operator-message`).
  - `eval.py`: Feature-flagged evaluation endpoints (`/api/eval/conversations`, `/api/eval/conversations/{id}/messages`).
- **Async Execution & Logging**: All database queries and external HTTP calls use `async`/`await` (`asyncpg` and `httpx.AsyncClient`). Standard Python `logging` writes structured operational events without printing API keys or database URLs.

---

## 4. Frontend Architecture

- **Routing & Layout (`frontend/src/App.jsx`, `frontend/src/components/Layout.jsx`)**: Uses `react-router-dom` with a fixed dark sidebar (`#080D19`), deep navy canvas (`#0B1120`), elevated slate cards (`#151F30`), emerald/cyan accents, and a persistent Dark/Light theme toggle stored in `localStorage`.
- **API Service Layer (`frontend/src/services/api.js`)**: Single `request()` helper reading `VITE_API_BASE_URL` (defaulting to `http://127.0.0.1:8000`), parsing JSON errors cleanly into thrown `Error` objects.
- **State, Loading, Error & Empty States**: Each dashboard component manages local React `useState` + `useEffect` hooks with explicit loading banners, error alerts, and empty states—no hardcoded mock arrays are used as production data.
- **Visualizations**: Uses `recharts` (`LineChart`, `PieChart`, `BarChart`, `ResponsiveContainer`) on `Overview.jsx` and `Analytics.jsx` driven directly by `GET /api/analytics/overview`.

---

## 5. Database Architecture

Managed by `backend/database.py` (async SQLAlchemy 2.0 + `asyncpg`) and Alembic (`backend/alembic/versions/15d826e2fa0a_initial_schema.py`).

```mermaid
erDiagram
    customers ||--o{ shipments : "customer_id"
    customers ||--o{ conversations : "customer_id"
    shipments ||--o{ ndr_events : "shipment_id"
    shipments ||--o{ conversations : "shipment_id"
    shipments ||--o{ shipment_timeline : "shipment_id"
    conversations ||--o{ messages : "conversation_id"
    conversations ||--o{ agent_actions : "conversation_id"
```

| Table | Key Constraints & Indexes | Purpose |
| :--- | :--- | :--- |
| `customers` | PK `id`; unique `phone` (indexed); `data_source` indexed | Deduplicated customer profile, `preferred_language`, `opt_out` flag |
| `shipments` | PK `id`; unique `awb` (`uq_shipments_awb`, indexed); FK `customer_id`; composite index `(shipment_status, data_source)` | Core shipment state, address, `pincode`, `payment_mode` |
| `ndr_events` | PK `id`; FK `shipment_id` (cascade delete); indexed `reason_code`, `event_status`, `data_source` | Chronological NDR attempts and failure reasons |
| `conversations` | PK `id`; FKs `shipment_id`, `customer_id` (cascade delete); indexed `conversation_status` | Tracks AI/human conversation state, `detected_language`, `resolution_type` |
| `messages` | PK `id`; FK `conversation_id` (cascade delete) | Ordered chat messages (`agent`, `customer`, `human`) |
| `agent_actions` | PK `id`; FK `conversation_id` (cascade delete); JSON `action_details` | Audit log of AI decisions, `idempotency_key`, and write-back results |
| `shipment_timeline` | PK `id`; FK `shipment_id` (cascade delete); indexed `event_type` | Chronological end-to-end event history per shipment |

---

## 6. AI Agent Architecture

1. **Provider (`backend/agents/gemini_provider.py`)**: Sends `POST /v1beta/models/{model}:generateContent` with `responseMimeType: "application/json"` and `x-goog-api-key` in request headers (never in URLs or logs).
2. **Deterministic Pre-Checks (`backend/agents/safety.py`)**:
   - `detect_language()`: Identifies `english`, `hindi` (Devanagari), `hinglish` (keyword heuristic), and `tamil` (Tamil Unicode block).
   - `is_opt_out_message()`: Immediately catches `STOP`, `unsubscribe`, `opt-out`, `band karo`, and Tamil stop phrases without depending on LLM availability.
3. **Structured Decision Validation (`backend/schemas/agent.py`)**: Gemini output is validated against `AgentDecision` (`reply_text`, `detected_language`, `intent`, `action_type`, `needs_confirmation`, `confirmed_by_customer`, `extracted_date`, `extracted_time_slot`, `extracted_address`, `extracted_pincode`).
4. **Guardrails & Fallback**:
   - `mask_pii_in_text()` redacts phone numbers and emails before sending context to Gemini and before saving customer messages.
   - `sanitize_reply()` blocks refund/discount/cashback promises and escalates if triggered.
   - If Gemini times out, errors, or returns invalid JSON/schema, `build_fallback_decision()` returns a localized fallback reply and marks `used_fallback=True` + `action_type="escalate_human"`.

---

## 7. NDR Resolution Workflow (`backend/services/resolution_service.py`)

Before any write-back occurs, `execute_resolution_action()` enforces:
1. **Confirmation Gate**: Sensitive actions (`schedule_reattempt`, `update_address`, `change_payment_mode`, `confirm_rto`) require `confirmed_by_customer=True` when `needs_confirmation=True`.
2. **Business Rule Validation**:
   - `schedule_reattempt`: Date must be `YYYY-MM-DD` in `Asia/Kolkata` (IST) from **today through today + 3 days**, **no Sundays** (`weekday() == 6`); slot must normalize to `morning`, `afternoon`, or `evening`.
   - `update_address`: Address length ≥ 5, valid 6-digit pincode, and mandatory `GET /v1/pincodes/{pincode}` serviceability check before `POST /address`.
   - `change_payment_mode`: Rejects if order is already `PREPAID`.
3. **Idempotency**: Generates a deterministic SHA-256 `Idempotency-Key` (`ndr-{conversation_id}-{action_type}-{hash}`).
4. **Execution Path**:
   - If `TMS_SAMPLE_MODE=true` and `shipment.data_source == "local_sample"`: simulates locally (`status="simulated_local_sample"`, `tms_writeback_executed=False`).
   - Otherwise: executes against live TMS when `TMS_API_KEY` is present, or marks `pending_writeback` if unconfigured—never silently falling back to sample data.

---

## 8. Human-in-the-Loop Architecture

- **Takeover (`POST /api/conversations/{id}/takeover`)**: Sets `conversation_status = "human_takeover"`, records an `agent_actions` entry, and logs `human_takeover` in `shipment_timeline`.
- **AI Pause Enforcement**: Inside `handle_customer_message()`, if `conversation.conversation_status == "human_takeover"`, the Gemini agent is **skipped completely** and a `human_takeover_active` action is logged.
- **Operator Reply & Handback**: `/operator-message` stores `sender_type="human"` messages; `/handback` restores `conversation_status = "open"` (disallowed on `closed` conversations).

---

## 9. TMS Integration Architecture (`backend/tms_client.py`)

- **Authentication**: Bearer token (`Authorization: Bearer <TMS_API_KEY>`).
- **Rate Limiting**: Shared async sliding-window rate limiter (`_SlidingWindowRateLimiter`) enforcing `30 requests/minute` per SHA-256 key fingerprint.
- **Retries & Error Handling**:
  - `429`: Respects `Retry-After` header and retries up to `TMS_MAX_RETRIES`.
  - `5xx` & transient network/timeout errors: Exponential backoff (`min(2 ** attempt, 8)` seconds).
  - Non-retryable `4xx` (`400`, `401`, `403`, `404`): Fails immediately without retrying.
- **Pagination**: `list_ndr_all_pages()` follows `next_page` safely up to `max_pages`.
- **Current Limitation**: Live sandbox authentication is pending because `POST /v1/sandbox/tenants` returned `HTTP 500` upstream.

---

## 10. Analytics and Monitoring (`backend/routes/analytics.py`)

`GET /api/analytics/overview` executes real SQL aggregations across `shipments`, `ndr_events`, `conversations`, `messages`, `agent_actions`, and `shipment_timeline`—computing KPIs, `avg_resolution_minutes`, `language_distribution`, `resolution_breakdown`, `shipment_status_breakdown`, `ndr_reason_distribution`, `recovery_trend`, and `writeback_summary` directly from PostgreSQL.

---

## 11. Security Architecture

- Secrets (`DATABASE_URL`, `GEMINI_API_KEY`, `TMS_API_KEY`) live only in `backend/.env` (excluded by `.gitignore`).
- Evaluation endpoints (`/api/eval/*`) are gated by `ENABLE_EVAL_ENDPOINTS` (`403` when `false`); per-request `tms_api_key` values are kept only in an ephemeral in-memory map during active eval sessions and are never logged or persisted to PostgreSQL.
- PII masking applies to logs, AI prompts, stored customer messages, and API responses.

---

## 12. End-to-End Data Flow

```mermaid
sequenceDiagram
    participant C as Customer / UI
    participant API as FastAPI (agent.py / eval.py)
    participant Svc as conversation_service.py
    participant AI as Gemini Agent + safety.py
    participant Res as resolution_service.py
    participant TMS as TMSClient
    participant DB as PostgreSQL

    C->>API: POST /messages {text}
    API->>Svc: handle_customer_message()
    Svc->>DB: Save masked customer message + timeline
    alt Human Takeover Active
        Svc->>DB: Record human_takeover_active (AI paused)
        Svc-->>API: Return paused notice
    else AI Active
        Svc->>AI: respond(masked_context, history, text)
        AI-->>Svc: Validated AgentDecision
        Svc->>Res: execute_resolution_action()
        alt Confirmed & Live TMS Configured
            Res->>TMS: POST /v1/shipments/{awb}/... (Idempotency-Key)
            TMS-->>Res: Confirmed / Error
        else TMS_SAMPLE_MODE=true & local_sample
            Res-->>Svc: simulated_local_sample (tms_writeback_executed=false)
        end
        Svc->>DB: Save agent reply, agent_action, shipment update, timeline
        Svc-->>API: Return decision + resolution + messages
    end
    API-->>C: Final JSON response
```

---

## 13. Design Decisions and Trade-offs

- **FastAPI + Async SQLAlchemy**: Chosen for native `async/await` concurrency across PostgreSQL, Gemini, and TMS HTTP calls, plus automatic OpenAPI `/docs`.
- **Vite + React + Plain CSS (`command-center.css`)**: Kept lightweight without heavy component-library overhead, while supporting Recharts and Dark/Light themes.
- **Structured JSON Agent + Deterministic Guardrails**: Instead of letting an LLM execute arbitrary tool calls, Gemini only proposes a validated `AgentDecision` schema that deterministic Python code validates and executes.
- **Production Improvements (Not Yet Implemented)**: Replacing the in-memory `_eval_session_keys` and single-process rate limiter with Redis when scaling to multiple worker processes.

---

## 14. Failure Handling

| Failure Condition | Implemented Behavior |
| :--- | :--- |
| **Gemini unavailable / timeout / bad JSON** | Catches `GeminiProviderError` & `ValidationError`, returns localized fallback message, sets `used_fallback=True` and `action_type="escalate_human"`. |
| **TMS `4xx` (`400`/`401`/`403`/`404`)** | Fails immediately (no retry), logs safely without keys, marks action `failed`, and flags for support. |
| **TMS `429`** | Reads `Retry-After` header and retries up to `TMS_MAX_RETRIES`. |
| **TMS `5xx` / timeout** | Retries with exponential backoff; if exhausted, marks action `failed` and never claims success. |
| **PostgreSQL unavailable** | `get_db()` / endpoints return `503` (if unconfigured) or `500` with safe error detail; `/api/db/status` reports `connected: false`. |
| **AI output fails validation** | Treated identically to Gemini failure; triggers safe fallback escalation. |
| **Customer does not respond** | Automated reminder scheduling is **not implemented yet** (listed as future work). |

---

## 15. Scalability and Future Architecture

- Move per-key rate limiting and ephemeral session state to Redis for multi-worker horizontal scaling.
- Add a task queue (e.g., Celery/ARQ) for scheduled NDR follow-up reminders and webhook event processing.
- Add structured telemetry/metrics export (Prometheus/OpenTelemetry) and automated `pytest` CI pipelines.
