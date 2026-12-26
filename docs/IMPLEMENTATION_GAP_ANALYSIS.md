# Gap analysis of v0.1 (against the v2 brief)

## Working and to be preserved
Login, roles, data isolation, leave draft/confirm/approve, policy answers with citations,
conversation history, execution and audit logs, 8 pages.

## Problems found by reading the code
| # | Problem | Risk | Status |
|---|---|---|---|
| 1 | All embeddings of a document sent in one API call | Large uploads fail in OpenAI mode | Fixed in stage 1-2 |
| 2 | Adding an API key without re-indexing silently answers "not available" | Confusing failure | Fixed |
| 3 | No clear error or fallback when the AI provider fails | Generic "something went wrong" | Fixed |
| 4 | Login replies faster for unknown emails | Reveals which emails exist | Fixed |
| 5 | Login limit is per email+IP only | Password spraying across emails | Fixed |
| 6 | A failed agent step did not roll back the database session | Follow-up error | Fixed |
| 7 | No chunk overlap; long text cut mid-word | Weaker retrieval | Fixed |
| 8 | Open registration: anyone who reaches the server can read policies | Unwanted access | Open |
| 9 | Tokens cannot be revoked; no password change | Stolen token valid until expiry | Open |
| 10 | HR leave list stops at 100 rows, no paging | Rows hidden | Open |
| 11 | All routes in one file | Harder to maintain | Open (stage 3) |

No duplicated business logic of note. `npm audit` reported 0 known vulnerabilities; Python packages
were not audited.

## Feature gaps
| Area | v0.1 | Stage |
|---|---|---|
| LLM layer, prompts, structured output, streaming, token tracking | minimal | 1 |
| Hybrid search, reranking, metadata, versions, re-index | missing | 2 |
| IT, Employee Info and HR agents; tickets; attendance and employee pages | missing / partial | 3 |
| Orchestration package, checkpoints, interrupts, planner, reviewer | partial | 4 |
| Memory summaries, delete history, retention | partial | 5 |
| MCP server | missing | 6 |
| Evaluation Lab, 100 questions | 14 questions, no page | 7 |
| Tracing, cost, Control Center | basic history | 8 |
| Dockerfiles, deployment | database compose only | 9 |
