# Current architecture (as inspected in v0.1, before this upgrade)

| Area | Files | What it does |
|---|---|---|
| API | `backend/app/api/routes.py` (one file, 239 lines) | auth, dashboard, leave, chat, documents, HR, history |
| Rules | `services/leave.py`, `services/security.py` | leave logic, password hashing, JWT, rate limit |
| Data | `models/__init__.py`, one Alembic migration | 11 tables |
| AI | `ai/llm.py`, `ai/rag/engine.py`, `ai/agents/`, `ai/tools/` | one LangGraph graph with a rule-based router |
| Frontend | `frontend/src` | 8 pages |
| Tests | `tests/` | 29 tests |

Request flow: React -> FastAPI (login and role check) -> service layer or LangGraph graph -> approved
tools -> PostgreSQL / Qdrant. The graph can only create a leave draft; submit and approve are separate
API calls.
