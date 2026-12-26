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

On macOS/Linux use `python3` and `.venv/bin/python` with forward slashes.

## API documentation
With the backend running: http://127.0.0.1:8000/docs. Log in with `/api/auth/login`, then paste
the token into **Authorize**.

## Tests
From the `workmate-ai` folder:
```powershell
.\.venv\Scripts\python -m pytest
```
Tests use a throwaway SQLite file and never call OpenAI. Retrieval report (after seeding, **backend stopped**):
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
search index; HR can also press **Re-index**), and restart. API use is paid. Optional settings are in
`.env.example`.

## Common errors
| Error | Fix |
|---|---|
| "Storage folder ... is already accessed" | Stop the backend before running seed or evaluation |
| "Set JWT_SECRET" or missing settings | Run `scripts/setup_env.py` |
| Connection refused on port 5432 | Start Docker, run `docker compose up -d`, or use SQLite |
| Password rejected by PostgreSQL | An old database volume exists: `docker compose down -v` (deletes its data) |

## Verified and not verified
See `docs/TEST_REPORT.md`. Real OpenAI calls, Docker, a Qdrant server and Windows are not verified.

## Limitations
- Not production-ready and not deployed.
- Keyword mode misses synonyms and English-only wording is assumed.
- The leave parser understands simple dates (`2027-01-05`, `5 January`, `tomorrow`, `next Monday`) and
  English keywords. It does not use the LLM.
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
