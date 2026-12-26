# WorkMate AI - Intelligent Enterprise Employee Assistant

An employee assistant for **TechNova Solutions Pvt. Ltd.**, a fictional company. All data is synthetic.

## New in 0.2
LLM layer with streaming and token tracking, hybrid search with reranking, page citations, document
versions, categories, archive and re-index. See `docs/FEATURE_REPORT.md`.

## Upgrading from 0.1
Stop the app. Extract into a new folder and copy your old `.env` (and `workmate.db` if you use SQLite).
Install requirements again, then from `backend` run `python -m alembic upgrade head` and
`python -m app.database.seed`. Back up the database first; there is no downgrade.
**Breaking:** `/api/health` now reports `ai_mode` as `llm` or `offline`.

## What works
- Registration and login; Employee and HR roles enforced by the backend
- Pages: Login, Dashboard, AI Assistant, Knowledge Center, My Leave, HR Overview, Leave Approvals, Agent History
- Policy answers with source citations; refuses when it finds no evidence
- LangGraph leave agent: asks for missing details, creates a draft, waits for your Confirm button
- HR approve/reject (never your own request); conversation history; execution and audit logs
- LLM monitoring: `GET /api/executions/summary` aggregates executions, statuses, agents,
  models and token totals (your own runs; HR sees everyone's, without message text)
- Native OpenAI tool calling at the provider + Toolbox level: strict tool definitions for
  `get_leave_balance`, `get_leave_requests`, `search_policy` and `create_leave_draft`,
  parsed `tool_calls`, and an allow-list dispatcher that rejects model-supplied identity
  arguments and can only create drafts. Chat itself is still routed by the LangGraph
  workflow above; tool calling does not route chat yet, and Gemini mode does not support it

**No OpenAI key is needed.** Without one, search matches keywords and quotes the policy text.
With `OPENAI_API_KEY` set, it uses embeddings and writes an answer with citations.

## You need
Python 3.12 or 3.13, Node.js 22.12+, VS Code. Docker Desktop is optional (for PostgreSQL).

## Setup (Windows PowerShell, from the `workmate-ai` folder)
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt

# Choose ONE:
.\.venv\Scripts\python scripts\setup_env.py --sqlite   # easiest, no Docker
.\.venv\Scripts\python scripts\setup_env.py            # PostgreSQL, then run: docker compose up -d
```
The script prints your **demo password** (it is also in `.env`).

```powershell
cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m app.database.seed
..\.venv\Scripts\python -m uvicorn app.main:app --reload
```
In a **second terminal**:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 and sign in with `employee@technova.example` or `hr@technova.example`.

### Optional: whole app in Docker (not verified)
`docker compose up -d` still starts PostgreSQL only. The backend and frontend have
Dockerfiles (`backend/Dockerfile`, built from the repo root; `frontend/Dockerfile`, built
from `frontend/`, served by nginx which proxies `/api` to the backend) and run under the
`app` compose profile. After creating `.env` as above:
```powershell
docker compose --profile app run --rm backend python -m alembic upgrade head
docker compose --profile app run --rm backend python -m app.database.seed
docker compose --profile app up --build   # frontend http://localhost:5173, API :8000
```
Docker was not available where this was written, so the images and the `app` profile
have **not** been build- or run-tested yet.

On macOS/Linux use `python3` and `.venv/bin/python` with forward slashes.

## API documentation
With the backend running: http://127.0.0.1:8000/docs. Log in with `/api/auth/login`, then paste
the token into **Authorize**.

## Tests
From the `workmate-ai` folder:
```powershell
.\.venv\Scripts\python -m pytest
```
Tests use a throwaway SQLite file and never call OpenAI. GitHub Actions
(`.github/workflows/ci.yml`) runs the same pytest suite on Python 3.12/3.13 and builds
the frontend on every push and pull request; it needs no secrets. Retrieval report (after seeding, **backend stopped**):
```powershell
cd backend
..\.venv\Scripts\python -m app.ai.evaluation.run
```

## Try it
1. "How many days can I work from home?"
2. "What is my leave balance?"
3. "I want casual leave next Monday because family function", then press **Confirm and submit**
4. Sign in as HR and approve it

## Switching to OpenAI
Add the key to `.env`, stop the backend, run `python -m app.database.seed` again (rebuilds the
search index; HR can also press **Re-index**), and restart. Each embedding provider/model
uses its own Qdrant collection, so re-indexing after a switch is required, not optional.
API use is paid. Optional settings are in `.env.example`.

## Common errors
| Error | Fix |
|---|---|
| "Storage folder ... is already accessed" | Stop the backend before running seed or evaluation |
| "Set JWT_SECRET" or missing settings | Run `scripts/setup_env.py` |
| Connection refused on port 5432 | Start Docker, run `docker compose up -d`, or use SQLite |
| Password rejected by PostgreSQL | An old database volume exists: `docker compose down -v` (deletes its data) |

## Verified and not verified
See `docs/TEST_REPORT.md`. Real OpenAI calls (including real tool-calling responses;
the SDK is tested against hand-written replies only), Docker images and the compose
`app` profile, a Qdrant server and Windows are not verified.

## Limitations
- Not production-ready and not deployed.
- Keyword mode misses synonyms and English-only wording is assumed.
- The leave parser understands simple dates (`2027-01-05`, `5 January`, `tomorrow`, `next Monday`) and
  English keywords, rules first; with an API key, structured extraction fills the gaps.
  Native tool calling is implemented and unit-tested but does not route chat yet (see above).
- Weekends are excluded from leave days; public holidays are not. Balances do not reset each year.
- The login token lives in session storage; the rate limit is per server process.
- No password reset or email verification: anyone who can reach the server can register as an employee.
- Documents can be replaced or archived, not deleted. Scanned PDFs are not read.
- Not built yet: IT Support agent, MCP server, attendance page, employee management, settings,
  Evaluation Lab screen.

## Layout
```
backend/app/  api/ models/ schemas/ services/ database/ ai/{rag,agents,tools,evaluation}
backend/alembic/  database migrations
frontend/src/  pages/ components/
data/  policies/ synthetic_data/
backend/app/ai/llm/  and  ai/rag/  have one file per step
tests/  docs/
```
See `docs/architecture.md` for diagrams.
