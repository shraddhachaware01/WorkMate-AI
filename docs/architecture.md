# Architecture

```mermaid
flowchart TB
  UI[React app] -->|REST + login token| API[FastAPI: authentication and roles]
  API --> SVC[Leave rules service]
  API --> G[LangGraph assistant]
  G --> T[Approved tools]
  T --> SVC
  T --> RAG[RAG engine]
  SVC --> DB[(PostgreSQL)]
  RAG --> Q[(Qdrant)]
  RAG -.optional.-> OAI[OpenAI API]
```

## Leave workflow

```mermaid
flowchart LR
  A[route] --> B[collect details] -->|missing| C[ask employee]
  B -->|complete| D[check rules, create draft]
  D --> E{Employee presses Confirm}
  E --> F[pending] --> G{Different person with HR role}
  G --> H[approved / rejected]
```

The graph ends after creating a draft. Confirm and approve are ordinary API calls, so no prompt can trigger them.

## Tables
documents have many document_chunks, and each upload of a title is a new version.
departments 1-n employees 1-1 users. An employee has leave_balances (unique per type),
leave_requests and attendance (unique per day). users have conversations, which have messages.
agent_executions and audit_logs record activity. Tool calls are stored as JSON on each execution.
