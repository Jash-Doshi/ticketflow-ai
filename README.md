# TicketFlow AI

Full-stack customer support ticketing system with a grounded Retrieval-Augmented Generation (RAG) agent copilot, role-based access control, SQL analytics, and automated evaluation.

## Architecture

```text
React + Vite Frontend (Customer Portal / Agent Workspace)
        │  REST + JWT Bearer Auth
        ▼
FastAPI Backend (Auth, Tickets, KB Ingestion, Analytics)
   ├── SQLAlchemy + SQLite   -> users, tickets, kb_docs, rag_logs
   ├── ChromaDB (Cosine)     -> chunked policy embeddings (500 chars / 100 overlap)
   └── Gemini API            -> grounded reply generation with inline citations
```

### Core Features
- **JWT Authentication & RBAC:** Password hashing via `pwdlib` (Argon2), HS256 JWT tokens, and role guards separating `customer` and `agent` permissions.
- **Ticket Lifecycle & Filtering:** Paginated ticket listing with status/category filters; customers only access their own tickets while agents manage the full queue.
- **Knowledge Base Ingestion:** Agents upload `.pdf`, `.txt`, or `.md` policy documents; files are extracted, chunked, and indexed in ChromaDB with full delete synchronization.
- **Grounded RAG Copilot with Escalation Guardrail:** Retrieves top-4 chunks using cosine distance. Queries exceeding the distance threshold (`0.62`)—or flagged as uncovered by the model—automatically escalate instead of hallucinating.
- **SQL Analytics & Audit Logs:** Aggregates ticket distribution, top customers (`JOIN` + `GROUP BY`), RAG escalation rate, and average latency from persisted `rag_logs`.
- **CI & Automated Testing:** Pytest API test suite with mocked LLM calls running automatically on every push via GitHub Actions.

## RAG Evaluation Results

Evaluated against 20 test cases (`backend/eval/test_cases.json`) across 3 company policy documents (14 in-scope tickets, 6 out-of-scope escalation probes) using `gemini-3.5-flash-lite` and `RAG_DISTANCE_THRESHOLD=0.62`:

| Metric | Result |
| :--- | :--- |
| Retrieval Hit Rate (Top-4) | **100.0%** (14/14) |
| Out-of-Scope Escalation Accuracy | **100.0%** (6/6) |
| Inline Citation Rate (`[file #chunk]`) | **100.0%** (13/13) |
| False Escalation Rate | **7.1%** (1/14) |
| Average / P95 End-to-End Latency | **1944.7 ms** / **3503.4 ms** |

**Error Analysis:** The single false escalation (Case #02: *"Refund after 20 days"*) retrieved the correct policy chunk (`distance = 0.508`), but the model conservatively chose to escalate a policy denial rather than issue a refusal directly. Tightening the system prompt to explicitly allow policy-backed denials is the next planned iteration.

## API Overview

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register`, `/auth/login` | Public | Create account / issue JWT |
| `GET` | `/auth/me` | Authenticated | Current user profile |
| `POST` / `GET` | `/tickets` | Authenticated | Create ticket / paginated list (role-scoped) |
| `PATCH` | `/tickets/{id}/status` | Agent | Update ticket status |
| `POST` / `GET` | `/tickets/{id}/draft-reply`, `/drafts` | Agent | Generate & view grounded RAG drafts |
| `POST` / `GET` / `DELETE` | `/kb/upload`, `/kb/docs`, `/kb/docs/{id}` | Agent | Manage indexed policy documents |
| `GET` | `/analytics` | Agent | Ticket & RAG telemetry aggregations |

## Local Setup

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Add your JWT_SECRET and GEMINI_API_KEY
uvicorn app.main:app --reload
```
Backend runs at `http://localhost:8000` (Swagger docs at `/docs`).

### 2. Frontend
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Frontend runs at `http://localhost:5173`.

### 3. Tests & RAG Evaluation
```bash
cd backend
pytest -v
python eval/run_eval.py --retrieval-only   # Fast offline threshold check