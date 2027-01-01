# WorkMate AI - Intelligent Enterprise Employee Assistant

[![CI](https://github.com/shraddhachaware01/WorkMate-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/shraddhachaware01/WorkMate-AI/actions/workflows/ci.yml)

An employee assistant for **TechNova Solutions Pvt. Ltd.**, a fictional company. All data is synthetic.

Employees lose time hunting through policy documents, and leave requests mean
manual back-and-forth with HR. WorkMate answers policy questions with citations
(and refuses when it finds no evidence), and turns a chat request into a leave
draft the employee confirms and HR approves — no prompt can approve anything.

> **Live demo:** https://workmate-ai-theta.vercel.app — free-tier demo, first load may take ~1 minute while the backend wakes up. Demo login: employee@technova.example / WorkMateDemo2026 (HR: hr@technova.example, same password). Fictional data only; visitors can change leave/demo data, but policy documents are locked read-only on the public demo. Runs key-free in offline keyword mode with cited policy answers; real-LLM mode is implemented but not yet live-verified.

## Demo

![WorkMate AI demo: login, dashboard, cited policy answer, leave draft, HR approvals](docs/demo.gif)

_Slideshow of the real app running locally in offline keyword mode (no LLM key) with seeded
synthetic data. A video version is at [`docs/demo.mp4`](docs/demo.mp4)._

| Login | Dashboard |
|---|---|
| ![Login](docs/screenshots/01-login.png) | ![Employee dashboard with leave balances](docs/screenshots/02-dashboard.png) |
| **Cited policy answer** | **Leave draft — Confirm gate** |
| ![Assistant answer with expanded citation](docs/screenshots/03-assistant-cited-answer.png) | ![Leave draft waiting for Confirm](docs/screenshots/04-leave-draft-confirm.png) |
| **My Leave** | **HR overview** |
| ![My Leave](docs/screenshots/05-my-leave.png) | ![HR overview](docs/screenshots/06-hr-overview.png) |
| **HR approvals** | |
| ![HR leave approvals](docs/screenshots/07-hr-approvals.png) | |

## Architecture

![WorkMate AI architecture](docs/diagrams/architecture.png)

_Source: [`docs/diagrams/architecture.svg`](docs/diagrams/architecture.svg). Same flow in Mermaid:_

```mermaid
flowchart TB
  UI[React + Vite<br/>Login · Dashboard · Assistant · Leave · HR] -->|REST + JWT, streaming chat| API[FastAPI<br/>auth + Employee/HR roles]
  API --> G[LangGraph assistant<br/>allow-listed tools, draft only]
  API --> SVC[Leave rules service<br/>deterministic rules]
  G --> RAG[RAG engine<br/>chunk → hybrid search → rerank<br/>citation validator + refusal]
  G --> SVC
  SVC --> DB[(PostgreSQL / SQLite<br/>users · leave · conversations<br/>executions + audit logs)]
  RAG --> Q[(Qdrant<br/>embedded by default)]
  RAG -. optional .-> LLM[OpenAI / Gemini<br/>embeddings + cited generation]
  KC[Knowledge Center<br/>10 seeded policies, versions] --> RAG
```

Confirm and HR approval are ordinary API calls outside the graph, so no prompt can trigger
them. Without an LLM key the app runs in offline keyword mode and quotes the policy text
(the banner in the screenshots says so); it does not pretend to be a model answer.

## New in 0.2
LLM layer with streaming and token tracking, hybrid search with reranking, page citations, document
versions, categories, archive and re-index. (Real LLM API calls not yet
live-verified; the live demo runs offline — see Limitations.)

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
- Native tool calling for both providers (OpenAI `tool_calls`, Gemini function
  calling; mock-transport tested, real API not yet verified): strict tool definitions for
  `get_leave_balance`, `get_leave_requests`, `search_policy` and `create_leave_draft`,
  and an allow-list Toolbox dispatcher that rejects model-supplied identity
  arguments and can only create drafts. In LLM mode the model may request a tool
  and the gatekeeper decides if it runs; offline mode keeps deterministic
  LangGraph regex routing. Submitting still needs the employee's Confirm button

**No API key is needed.** Without one, search matches keywords (hashed-keyword
vectors, labelled "not semantic" in `/api/health`) and quotes the policy text.
With a Gemini/OpenAI key set, embeddings come from that provider's embedding
model and answers are written by the model, then checked by the citation
support validator (implemented and mock-tested; not yet verified against the
real API -- see the capped Gemini eval in `docs/GEMINI_EVAL.md`).

## Measured results (offline mode, 30 Dec 2026)

60 questions over the 10 seeded fictional policies (45 dev + 15 held-out,
held-out never tuned on), scored on expected document, section and facts;
refusal questions must refuse. Runner and full table:
`backend/app/ai/evaluation/offline_eval.py` and `RESULTS.md` beside it.

| Set | Before fixes | After fixes |
|---|---|---|
| Dev (45) | 40/45 (answerable 33/36, refusal 7/9) | 45/45 (36/36, 9/9) |
| Held-out (15) | 14/15 (11/12, 3/3) | 14/15 (11/12, 3/3) |

Fixes, one commit each: query synonym expansion ("WFH", "appraisal",
hotel claim), reranking by chunk-body coverage so the answer section wins,
and an out-of-scope guard (other named companies, impossible places).
Wrong-section citations: 0 before and after on both sets. The one held-out
failure is kept honest, not tuned away. Backend tests: 153 passing locally;
CI runs the same suite plus the frontend build on every push (badge above).
This measures offline keyword mode only -- real-LLM (Gemini) quality is
still unmeasured and not claimed. The capped Gemini runner is ready and
mock-tested (hard cap 60 requests, free key on the owner's Mac only);
see `docs/GEMINI_EVAL.md`. Interview pack: `docs/interview.md`.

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
Open `http://localhost:5173` and sign in with `employee@technova.example` or `hr@technova.example`.

### Optional: whole app in Docker
`docker compose up -d` still starts PostgreSQL only. The backend and frontend have
Dockerfiles (`backend/Dockerfile`, built from the repo root; `frontend/Dockerfile`, built
from `frontend/`, served by nginx which proxies `/api` to the backend) and run under the
`app` compose profile. After creating `.env` as above:
```powershell
docker compose --profile app run --rm backend python -m alembic upgrade head
docker compose --profile app run --rm backend python -m app.database.seed
docker compose --profile app up --build   # frontend http://localhost:5173, API :8000
```
The backend Docker image is build- and run-verified on Render, where the live demo
backend runs (health reports ok, offline mode, index ready). The compose `app`
profile and frontend image have not been run-tested locally yet. What was checked
statically: `docker-compose.yml` parses (services `postgres`, `qdrant`, `backend`,
`frontend`; `app`/`qdrant` profiles; health-gated backend dependency), every `COPY` source
in both Dockerfiles exists in its build context, `.dockerignore` excludes `.env`, nginx
proxies `/api/` to `backend:8000` with buffering off for streaming, and the frontend
production build (`npm ci && npm run build`, the same steps as `frontend/Dockerfile`)
succeeds. The backend itself was run natively (SQLite, offline mode) for the screenshots.

On macOS/Linux use `python3` and `.venv/bin/python` with forward slashes.

## API documentation
With the backend running: `http://127.0.0.1:8000/docs`. Log in with `/api/auth/login`, then paste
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
3. "Apply for casual leave on 2027-01-05 because family function", then press **Confirm and submit**
   (a vague date like "next Monday" makes the assistant ask for the end date first)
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

## Deploy notes (live, key-free)
The live demo is deployed key-free on free tiers: database on Neon, backend
(Docker) on Render, frontend on Vercel. These settings made that split deploy
possible without changing local or Docker behaviour:

- Frontend: set `VITE_API_BASE` at build time to the backend API address
  including `/api` (see `frontend/.env.example`). Unset, the app calls the
  relative `/api` through the Vite/nginx proxy, as in local dev and Docker.
- Backend: the Docker start command binds `$PORT` when the host provides one
  (Render does) and defaults to 8000 locally. The health check follows the
  same port. The backend Docker image is build- and run-verified on Render.
  On Render, the start command first runs migrations and the idempotent seed
  on every start, which rebuilds the search index (the embedded Qdrant index
  lives on temporary disk); this makes cold starts slower but keeps policy
  answers working after restarts and redeploys.
- Database: `DATABASE_URL` may be pasted exactly as Neon gives it
  (`postgresql://...?sslmode=require`); the app rewrites the scheme to
  `postgresql+psycopg://` for the installed psycopg v3 driver. Keep secrets
  only in the host's environment settings, never in Git.
- Also set `DEMO_READONLY_DOCS=true` and `TRUST_PROXY_HEADERS=true` on the
  demo backend, and `CORS_ORIGINS` to the exact frontend origin, run migrations and
  the seed once against the hosted database, and expect a slow first load
  if the free-tier backend has to wake up. The app runs key-free in offline
  keyword mode; adding a paid LLM key to a public deploy is a separate,
  deliberate step.

## Verified and not verified
See `docs/TEST_REPORT.md` (25 Dec snapshot; current suite is 153, above). Roadmap: `docs/ROADMAP.md`.
Verified live: the key-free deploy (Neon + Render +
Vercel) passes login, cited policy answer, refusal, leave draft + confirm, HR
approval and own-leave block checks, and the backend Docker image runs on Render.
Real LLM calls (including real tool-calling responses; the SDK is tested against
hand-written replies only), the compose `app` profile, a Qdrant server and
Windows are not verified.

## Limitations
- Not production-ready: a free-tier demo with fictional data; first load can be slow while the backend wakes up and rebuilds its search index.
- On the public demo, document upload, archive and re-index are disabled
  (`DEMO_READONLY_DOCS=true` on the demo backend), so the public HR login cannot
  change the policies; HR leave approval still works. Locally the flag is off.
- Keyword mode is not semantic search: offline vectors are hashed keywords,
  with a small hand-written synonym list ("WFH", "appraisal"). It still misses
  many synonyms and assumes English wording. The citation support check is
  lexical: every number and at least half the content concepts in a sentence
  must appear in its cited passage, else the policy text is quoted instead.
  That catches invented numbers and unsupported claims, but it is not proof
  of meaning, and a heavily paraphrased true answer can be rejected.
- The out-of-scope guard is a heuristic: a capitalised name absent from the
  policies (another company) or an impossible place ("the moon") is refused,
  but a lowercase company name will not be caught.
- Rate limits key on the client IP. Behind the Render proxy they use the
  visitor IP from `CF-Connecting-IP` only when `TRUST_PROXY_HEADERS=true` is
  set on the demo backend (forwarded headers are spoofable from direct
  clients, so the flag defaults off); chat limits are per user.
- The leave parser understands simple dates (`2027-01-05`, `5 January`, `tomorrow`, `next Monday`) and
  English keywords, rules first; with an API key, structured extraction fills the gaps.
  Native tool calling (both providers) is mock-tested only; real-model tool
  choices are unverified until the capped Gemini run.
- Weekends are excluded from leave days; public holidays are not. Balances do not reset each year.
- The login token lives in session storage; the rate limit is per server process.
- No password reset or email verification: anyone who can reach the server can register as an employee.
  Login tokens cannot be revoked before expiry. The HR leave list is capped
  (no paging). All API routes live in one file. Python packages were not
  dependency-audited. (Open items carried over from the retired gap analysis.)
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
