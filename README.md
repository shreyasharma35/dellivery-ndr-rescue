# Dellivery NDR Rescue

> **AI-Powered Delivery Recovery and NDR Management Platform**

Dellivery NDR Rescue is a full-stack operations and AI conversation platform built to recover failed Cash-on-Delivery (COD) and prepaid e-commerce deliveries. When a delivery attempt fails and generates a Non-Delivery Report (NDR), the platform contacts customers in their preferred language (**English, Hindi, Hinglish, or Tamil**), understands their response, validates the resolution, coordinates updates with the Transport Management System (TMS), and provides an operations command center with human-in-the-loop takeover.

---

## 1. Project Overview

### The Business Problem
In D2C logistics, first-attempt delivery failures (due to customer unavailability, incomplete addresses, unreachable phones, or doorstep refusals) generate **Non-Delivery Reports (NDR)**. Without fast, localized customer outreach, failed shipments quickly turn into **Return to Origin (RTO)** losses, increasing reverse-logistics costs and hurting customer satisfaction.

### How Dellivery NDR Rescue Solves It
- **Automated Multilingual Outreach**: Starts structured recovery conversations in English, Hindi, Hinglish, or Tamil using Google Gemini (`gemini-3.5-flash-lite`) with deterministic safety guardrails.
- **Validated Resolution Engine**: Enforces delivery business rules (IST 3-day reattempt window, no Sundays, canonical time slots, 6-digit pincode serviceability checks, and explicit customer confirmation) before any TMS write-back.
- **Human-in-the-Loop Operations Console**: Lets operations teams inspect every shipment, view chronological NDR and timeline history, take over any AI conversation (immediately pausing AI auto-replies), reply as an operator, and monitor real PostgreSQL metrics.

---

## 2. Key Features

### Implemented & Verified
- **Shipment Visibility & Filtering**: Search by AWB or customer name; filter by NDR reason, payment mode (`COD`/`PREPAID`), data source (`Live TMS`/`Imported Dataset`/`Local Sample`), and quick-view chips (`All Shipments`, `Delivered`, `Delivery Failed`, `NDR Open`, `Reattempt Scheduled`, `Address Updated`, `RTO`, `Rescued`, `Unresolved`).
- **Shipment Detail Drawer**: Inspect shipment metadata, masked customer info, chronological NDR/attempt history, linked AI conversations, agent actions, and shipment timeline events (`GET /api/shipments/{awb}/full`).
- **Multilingual Gemini AI Agent**: Supports English, Hindi, Hinglish, and Tamil with strict Pydantic JSON decision validation (`AgentDecision`) and safe fallback escalation when the LLM is unavailable.
- **Safety & Privacy Controls**:
  - Phone numbers and email addresses are masked before AI prompts, logs, database message storage, and API responses.
  - Deterministic `STOP` / opt-out detection across English, Hinglish, and Tamil.
  - Post-generation filter blocking unauthorized refund, discount, or cashback promises.
- **Human Takeover & Handback**: Operators can take over active conversations (pausing AI replies in the backend), send operator messages, and hand conversations back to AI.
- **PostgreSQL Persistence & Migrations**: 7 relational tables managed via async SQLAlchemy 2.0 and Alembic (`15d826e2fa0a_initial_schema.py`).
- **Analytics & Live Monitoring**: Real PostgreSQL aggregations and Recharts visualizations (Recovery Trend, NDR Resolution Breakdown, Language Distribution, Shipment Status Overview, Reattempt Performance, and NDR Failure Reason Distribution).
- **Integration Health Settings**: Real-time status cards for FastAPI, PostgreSQL, Gemini AI, TMS sandbox, evaluation flag, and supported languages.

### Simulated vs. Pending
- **Simulated (`local_sample`)**: When `TMS_SAMPLE_MODE=true`, the platform supports clearly labelled `local_sample` shipments and simulated write-backs (`status="simulated_local_sample"`, `tms_writeback_executed=false`).
- **Pending Live TMS Verification**: The external TMS client (`backend/tms_client.py`) is fully implemented for read and write operations, but live authenticated testing against `https://d2fx6o52qv8n2b.cloudfront.net` is pending because the external `/v1/sandbox/tenants` endpoint returned `HTTP 500`.

---

## 3. Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 19, Vite 8, React Router 7, JavaScript | Single-page Dark AI Logistics Command Center |
| **Charts & Icons** | Recharts, Lucide React | Responsive trend/donut/bar charts and UI icons |
| **Backend API** | Python 3.14, FastAPI, Uvicorn | Async REST API, CORS, lifespan management |
| **Database & ORM** | PostgreSQL, SQLAlchemy 2.0 (async), `asyncpg`, Alembic | Relational persistence and schema migrations |
| **AI Provider** | Google Gemini REST API (`gemini-3.5-flash-lite`) | Multilingual customer intent and reply generation |
| **HTTP Client & Validation** | HTTPX (async), Pydantic v2, `python-dotenv` | External TMS/Gemini calls, schema validation, env config |
| **External Logistics API** | Dellivery TMS REST API | NDR retrieval, pincode checks, reattempt/address/payment/RTO/opt-out |

---

## 4. System Architecture Overview

```mermaid
flowchart LR
    UI["React + Vite Frontend<br/>(src/services/api.js)"] -->|"HTTP / JSON"| API["FastAPI Backend<br/>(backend/main.py)"]
    API --> Routes["Route Handlers<br/>(health, tms, data, analytics, agent, eval)"]
    Routes --> Services["Service Layer<br/>(repository, conversation_service, resolution_service)"]
    Services --> DB["Async SQLAlchemy + asyncpg<br/>(backend/database.py)"]
    DB --> PG[("PostgreSQL<br/>(7 Tables)")]
    Services --> Agent["NDR Conversation Agent<br/>(agents/ndr_agent.py + safety.py)"]
    Agent --> Gemini["Gemini Provider<br/>(agents/gemini_provider.py)"]
    Services --> TMSClient["Async TMS Client<br/>(backend/tms_client.py)"]
    TMSClient -->|"Bearer Auth + Idempotency-Key"| TMS["External Dellivery TMS Sandbox"]
```

For a deep technical breakdown, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 5. Application Screens

1. **Overview (`/`)**: Displays 6 KPI cards (Total Shipments, Open NDR Cases, Customers Contacted, Shipments Rescued, Rescue Rate, Avg Resolution Time), human-queue alerts, and 5 data visuals (Delivery Recovery Trend, NDR Resolution Breakdown, Language Distribution, Shipment Status Overview, Reattempt Performance).
2. **Shipments (`/shipments`)**: Full shipment table with quick-view chips, AWB/customer search, NDR reason/payment/source filters, pagination, a `Seed Local Sample` button, and an interactive **Shipment Detail Drawer** showing delivery attempts, NDR history, linked AI conversations, and timeline events.
3. **Conversations (`/conversations`)**: 3-column AI customer-support workspace with thread list (left), WhatsApp-style chat panel + customer/operator composers (middle), and case details + agent action status badges (right).
4. **Analytics (`/analytics`)**: Delivered vs. failed counts, rescue/resolution/RTO rates, average resolution time, Language Distribution bar chart, Resolution Breakdown donut chart, and NDR Failure Reason Distribution bar chart.
5. **Live Monitoring (`/monitoring`)**: Open NDR queue, human takeover queue, failed write-back count, action status summary badges, and recent chronological timeline events.
6. **Settings (`/settings`)**: Live connection and configuration status cards for FastAPI, PostgreSQL, Gemini AI, Dellivery TMS sandbox, evaluation endpoints (`ENABLE_EVAL_ENDPOINTS`), and supported languages.

---

## 6. Complete Application Workflow

1. **Shipment & NDR Ingestion**: Shipment and NDR records are loaded from PostgreSQL (or fetched from the TMS client / seeded `local_sample` records).
2. **Conversation Initialization**: An operator or evaluation request starts a conversation (`POST /api/conversations/start`), generating a localized opening message and saving it to `conversations`, `messages`, and `shipment_timeline`.
3. **Customer Reply & PII Masking**: Incoming customer messages are masked for embedded phone numbers/emails and saved in PostgreSQL.
4. **AI Understanding & Guardrails**: `NDRConversationAgent` checks for deterministic `STOP`/opt-out first, otherwise sends masked context to Gemini (`gemini-3.5-flash-lite`) and validates the JSON response into `AgentDecision`.
5. **Resolution Validation**: `resolution_service.py` checks customer confirmation and business rules (IST today to +3 days, no Sundays, `morning`/`afternoon`/`evening` slots, 6-digit pincode serviceability before address updates).
6. **TMS Write-Back or Sample Simulation**:
   - With valid live TMS credentials: calls the TMS write endpoint with a deterministic `Idempotency-Key`.
   - In `TMS_SAMPLE_MODE=true` for `local_sample` shipments: simulates the action locally with `tms_writeback_executed=false` and labels it `SIMULATED — LOCAL SAMPLE`.
7. **Persistence & Confirmation**: The agent action, shipment update, timeline event, and final customer confirmation message are committed to PostgreSQL.
8. **Human Takeover & Analytics**: Operators can pause AI automation at any time via `Takeover`, reply manually, and view real-time KPIs derived from PostgreSQL.

---

## 7. Database Design

All application state is stored in 7 PostgreSQL tables defined in `backend/models/entities.py`:

```mermaid
erDiagram
    customers ||--o{ shipments : "has"
    customers ||--o{ conversations : "participates in"
    shipments ||--o{ ndr_events : "triggers"
    shipments ||--o{ conversations : "discusses"
    shipments ||--o{ shipment_timeline : "records"
    conversations ||--o{ messages : "contains"
    conversations ||--o{ agent_actions : "executes"
```

- **`customers`**: Deduplicated by `phone`; stores `preferred_language`, `opt_out`, and `data_source`.
- **`shipments`**: Unique `awb`; stores delivery address, `pincode`, `shipment_status`, `payment_mode`, and `data_source`.
- **`ndr_events`**: Linked to `shipments`; records `reason_code`, `reason_description`, `event_status`, and `language`.
- **`conversations`**: Linked to `shipments` and `customers`; tracks `conversation_status` (`open`, `resolved`, `closed`, `human_takeover`, `escalated`), `detected_language`, and `resolution_type`.
- **`messages`**: Linked to `conversations`; stores `sender_type` (`agent`, `customer`, `human`), masked `message_text`, and `language`.
- **`agent_actions`**: Linked to `conversations`; stores `action_type`, `action_status`, and JSON `action_details` (including `idempotency_key` and `tms_writeback_executed`).
- **`shipment_timeline`**: Chronological audit log per shipment (`ndr_received`, `conversation_started`, `customer_response`, `ai_decision`, `tms_writeback_result`, `human_takeover`, `final_resolution`).

---

## 8. Repository Structure

```text
dellivery-ndr-rescue/
├── README.md
├── .gitignore
├── docs/
│   └── ARCHITECTURE.md              # Detailed system & AI architecture reference
├── backend/
│   ├── main.py                      # FastAPI entry point, CORS, lifespan, error handlers
│   ├── config.py                    # Environment configuration loader (python-dotenv)
│   ├── database.py                  # Async SQLAlchemy engine, session factory, connectivity check
│   ├── tms_client.py                # Async HTTPX TMS client (rate limit, retry, 429, idempotency)
│   ├── seed_demo.py                 # Safe, idempotent local_sample database seeder
│   ├── requirements.txt             # Pinned Python dependencies
│   ├── .env.example                 # Backend environment variable template
│   ├── alembic.ini                  # Alembic configuration
│   ├── alembic/
│   │   ├── env.py                   # Async Alembic migration runner
│   │   └── versions/
│   │       └── 15d826e2fa0a_initial_schema.py
│   ├── agents/
│   │   ├── gemini_provider.py       # Async Gemini REST client
│   │   ├── ndr_agent.py             # Multilingual NDR conversation orchestrator
│   │   └── safety.py                # Opt-out detection, language detection, promise filter, fallback
│   ├── models/
│   │   └── entities.py              # 7 SQLAlchemy ORM tables
│   ├── schemas/
│   │   ├── agent.py                 # AgentDecision, conversation, and eval Pydantic schemas
│   │   └── database.py              # ORM response schemas
│   ├── services/
│   │   ├── repository.py            # Async CRUD helpers and sample seeder
│   │   ├── resolution_service.py    # IST date/slot/pincode validation & TMS write-back execution
│   │   └── conversation_service.py  # Conversation lifecycle, AI pause on takeover, timeline logging
│   ├── routes/
│   │   ├── health.py                # /health, /api/health
│   │   ├── tms.py                   # Read-only TMS proxy routes
│   │   ├── data.py                  # PostgreSQL shipments, full graph, conversations, timeline, seed
│   │   ├── analytics.py             # PostgreSQL analytics & monitoring aggregations
│   │   ├── agent.py                 # AI conversation & human takeover routes
│   │   └── eval.py                  # Feature-flagged evaluation routes
│   └── utils/
│       ├── privacy.py               # Phone & email masking helpers
│       └── sample_tms_data.py       # Explicitly labelled local_sample records
└── frontend/
    ├── index.html                   # App entry HTML + Noto Sans multilingual fonts
    ├── package.json                 # React 19, Vite 8, Recharts, Lucide React
    ├── vite.config.js
    ├── .env.example                 # Frontend API base URL template
    └── src/
        ├── main.jsx                 # React mount + command-center.css import
        ├── App.jsx                  # React Router routes for all 6 dashboard pages
        ├── services/
        │   └── api.js               # Centralized Fetch API client
        ├── styles/
        │   └── command-center.css   # Dark AI Logistics Command Center design system
        └── components/
            ├── Layout.jsx           # Fixed sidebar, navigation, Dark/Light toggle
            └── Dashboard/
                ├── Overview.jsx
                ├── Shipments.jsx
                ├── Conversations.jsx
                ├── Analytics.jsx
                ├── LiveMonitoring.jsx
                └── Settings.jsx
```

---

## 9. Prerequisites

- **Python**: 3.10+ (project tested on Python 3.14)
- **Node.js & npm**: Node.js 18+ and npm
- **PostgreSQL**: PostgreSQL 15+ (tested on PostgreSQL 18)
- **Google Gemini API Key**: Required for live AI responses
- **Git**: For cloning and version control

---

## 10. Local Installation and Setup (Windows PowerShell)

### 1. Clone the repository
```powershell
git clone <repository-url>
cd dellivery-ndr-rescue
```

### 2. Set up the Backend & Virtual Environment
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure PostgreSQL & Backend `.env`
1. Create a PostgreSQL database named `dellivery_ndr_rescue`.
2. Copy `backend\.env.example` to `backend\.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Edit `backend\.env` and fill in your local `DATABASE_URL`, `GEMINI_API_KEY`, and set `TMS_SAMPLE_MODE=true` if testing locally without a live TMS key.

### 4. Run Database Migrations & Optional Demo Seeding
```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe seed_demo.py
```
`seed_demo.py` is idempotent: it skips existing AWBs and labels all inserted records as `local_sample`.

### 5. Start the Backend Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 6. Set up & Start the Frontend (New PowerShell Terminal)
```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173/` in your browser. Interactive Swagger API docs are available at `http://127.0.0.1:8000/docs`.

---

## 11. Environment Variables

### Backend (`backend/.env.example`)
| Variable | Required | Example Placeholder | Purpose |
| :--- | :--- | :--- | :--- |
| `APP_NAME` | No | `Dellivery NDR Rescue` | FastAPI application title |
| `APP_VERSION` | No | `1.0.0` | API version string |
| `APP_ENV` | No | `development` | Environment name |
| `DEBUG` | No | `true` | Enables debug logging & reload (`false` in production) |
| `HOST` | No | `127.0.0.1` | Uvicorn bind host |
| `PORT` | No | `8000` | Uvicorn bind port |
| `CORS_ORIGINS` | Yes | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://USERNAME:PASSWORD@localhost:5432/dellivery_ndr_rescue` | Async PostgreSQL connection string |
| `TMS_BASE_URL` | No | `https://d2fx6o52qv8n2b.cloudfront.net` | External TMS sandbox base URL |
| `TMS_API_KEY` | For live TMS | *(empty)* | Bearer token for live TMS API |
| `TMS_TIMEOUT` | No | `20` | TMS HTTP request timeout in seconds |
| `TMS_MAX_RETRIES` | No | `3` | Retry count for 429/5xx/timeouts |
| `TMS_RATE_LIMIT_PER_MINUTE` | No | `30` | Shared per-API-key rate limit |
| `TMS_SAMPLE_MODE` | No | `false` | Enables clearly labelled `local_sample` mode (`false` in production) |
| `AI_PROVIDER` | No | `gemini` | Active AI provider identifier |
| `GEMINI_API_KEY` | For live AI | *(empty)* | Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID |
| `GEMINI_TIMEOUT` | No | `20` | Gemini request timeout in seconds |
| `ENABLE_EVAL_ENDPOINTS` | No | `false` | Enables `/api/eval/*` endpoints (`false` by default) |

### Frontend (`frontend/.env.example`)
| Variable | Required | Example Placeholder | Purpose |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Yes | `http://127.0.0.1:8000` | Base URL for FastAPI backend calls (never put secrets here) |

---

## 12. API Documentation

Interactive OpenAPI/Swagger documentation is served at `GET /docs`.

### Health & Root
- `GET /` — API root status
- `GET /health` — Basic service health
- `GET /api/health` — Detailed health with `tms_configured`, `database_configured`, and `gemini_configured` flags

### Database & Seeding
- `GET /api/db/status` — PostgreSQL connectivity check (`SELECT 1`)
- `POST /api/sample/seed` — Seeds `local_sample` records (returns `403` unless `TMS_SAMPLE_MODE=true`)

### TMS (Read-Only Proxy)
- `GET /api/tms/status` — Checks live TMS authentication or reports sample mode
- `GET /api/ndr` — Lists NDR records with pagination (`page`, `per_page`, `all_pages`)
- `GET /api/ndr/{awb}` — Looks up an NDR record by AWB
- `GET /api/pincodes/{pincode}` — Checks 6-digit pincode serviceability

### Shipments & Timelines
- `GET /api/shipments` — Lists PostgreSQL shipments with enriched NDR/conversation metadata, quick views, search, and filters
- `GET /api/shipments/{awb}` — Fetches a shipment (`source=auto|db|tms`)
- `GET /api/shipments/{awb}/full` — Returns the complete linked graph (`shipment`, `customer`, `ndr_events`, `conversations`, `messages`, `agent_actions`, `timeline_events`)
- `GET /api/shipments/{awb}/timeline` — Returns chronological timeline events

### Conversations, AI Agent & Human Takeover
- `GET /api/agent/status` — Reports Gemini model, supported languages, and write-back flags
- `GET /api/conversations` — Paginated list of conversations (includes linked `awb`)
- `GET /api/conversations/{conversation_id}` — Conversation detail with messages and agent actions
- `POST /api/conversations/start` — Starts an AI conversation for an AWB
- `POST /api/conversations/{conversation_id}/messages` — Processes a customer reply through Gemini, safety guardrails, resolution validation, and TMS/sample write-back
- `POST /api/conversations/{conversation_id}/takeover` — Activates human takeover and pauses AI replies
- `POST /api/conversations/{conversation_id}/operator-message` — Records a human operator message
- `POST /api/conversations/{conversation_id}/handback` — Returns control from human operator back to AI

### Analytics
- `GET /api/analytics/overview` — Computes live PostgreSQL KPIs, language distribution, resolution breakdown, shipment status breakdown, NDR reason distribution, recovery trend, write-back summary, and recent timeline events

### Evaluation (Feature-Flagged)
- `POST /api/eval/conversations` — Creates an evaluator conversation (`403` when `ENABLE_EVAL_ENDPOINTS=false`)
- `POST /api/eval/conversations/{conversation_id}/messages` — Processes an evaluator message and waits for agent + write-back completion before responding

---

## 13. Testing and Verification

### Frontend Build & Lint
```powershell
cd frontend
npm run build
npm run lint
```
*(Verified passing: `vite build` succeeds with 0 errors; `oxlint` reports 0 errors.)*

### Backend Verification
With the backend virtual environment active in `backend/`:
```powershell
# Verify database migrations and schema
.\.venv\Scripts\alembic.exe current

# Seed idempotent demo data
.\.venv\Scripts\python.exe seed_demo.py

# Verify FastAPI app & endpoints via TestClient
.\.venv\Scripts\python.exe -c "from fastapi.testclient import TestClient; from main import app; tc = TestClient(app); print(tc.get('/api/health').json()); print(tc.get('/api/db/status').json()); print(tc.get('/api/analytics/overview').json()['total_shipments'])"
```

---

## 14. Current Integration Status and Limitations

- **PostgreSQL**: Connected and verified (`7` tables migrated; currently holds `8` clearly labelled `local_sample` shipments, `8` NDR events, `8` conversations, `22` messages, `8` agent actions, and `16` timeline events).
- **Gemini AI (`gemini-3.5-flash-lite`)**: Configured and live-tested against Google's API.
- **TMS Sandbox**: Live tenant creation (`POST /v1/sandbox/tenants`) returned `HTTP 500` upstream (`{"error":{"code":"INTERNAL","message":"Unexpected error"}}`), so live authenticated TMS calls remain unverified.
- **Distinguishing Live vs. Sample Data**: Every sample record is tagged `data_source="local_sample"`, every simulated write-back sets `tms_writeback_executed=false`, and `/api/tms/status` never reports `connected: true` in sample mode.

---

## 15. Security and Privacy

- **Secrets Management**: `.env` files, `.venv/`, and `node_modules/` are excluded via `.gitignore`; `TMS_API_KEY`, `GEMINI_API_KEY`, and `DATABASE_URL` never appear in frontend code or logs.
- **PII Masking**: `backend/utils/privacy.py` masks phone numbers (`******1234`) and email addresses (`u***@domain.com` or `[REDACTED_EMAIL]`) before sending prompts to Gemini, storing customer replies, or returning API responses.
- **Opt-Out Enforcement**: Deterministic `STOP` / opt-out detection marks `customers.opt_out = True` and closes the conversation immediately.
- **AI Guardrails**: Strict Pydantic schema validation (`AgentDecision`), refund/discount promise filtering (`sanitize_reply`), explicit confirmation gates, and backend-enforced AI pause during human takeover.

---

## 16. Future Improvements

- Complete live TMS sandbox verification and webhook ingestion once the upstream tenant API is available.
- Connect WhatsApp Business / SMS messaging channels for outbound customer notifications.
- Add automated background reminder scheduling for unanswered NDR conversations.
- Add a dedicated `pytest` suite and CI/CD pipeline for automated regression testing.
- Deploy behind HTTPS with production secrets, `DEBUG=false`, `TMS_SAMPLE_MODE=false`, and `ENABLE_EVAL_ENDPOINTS=false`.

---

## 17. Project Status

Dellivery NDR Rescue is a **local-ready full-stack MVP** built for delivery recovery operations and technical evaluation. All core backend, database, AI conversation, human takeover, analytics, and frontend dashboard features are implemented and verified locally, with live external TMS authentication awaiting upstream sandbox availability.

## Test Access

- **Application URL:** https://dellivery-ndr-rescue-two-lime.vercel.app
- **Login required:** No. The demo application is publicly accessible.
- **Demo AWB:** `SAMPLE-AWB-1001`
- **Demo data:** Clearly labelled local sample data.
- **Note:** Actions performed in Local Sample Mode are simulated and are not sent to a live courier TMS.

## AI Usage Log

- **Gemini AI:** Integrated using `gemini-3.5-flash-lite` to understand customer messages, identify delivery-resolution intents, and generate structured responses.
- **Multilingual interaction:** Supports English, Hindi, Hinglish, and Tamil customer conversations.
- **Structured decision processing:** AI outputs are validated by backend logic before any resolution action is executed.
- **Date and time handling:** Backend logic parses natural-language delivery requests, validates eligible dates and time slots, and handles customer confirmations.
- **Safety and reliability:** Implemented validation, opt-out handling, PII masking, duplicate-action protection, and human takeover.
- **Development assistance:** AI coding tools were used during development and debugging; implementation, integration, testing, and deployment were reviewed as part of the project workflow.
