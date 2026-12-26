# Test report (25 Dec 2026, Linux, Python 3.13, Node 22)

| Check | Result |
|---|---|
| pytest, SQLite | 46 passed |
| pytest, PostgreSQL 16 | 46 passed |
| Upgrade of a v0.1 database (SQLite and PostgreSQL), then `alembic check` | passed, no differences |
| Retrieval questions, keyword mode | 14/14 cited the expected document |
| Frontend production build | passed |
| Browser run: employee and HR flows, PDF upload, re-index, archive, mobile width | no console errors |
| Browser streaming with a temporary scripted model | draft shown, then replaced by checked answer |

**Not verified:** real OpenAI calls (the SDK was run against hand-written replies only), Docker Compose,
a Qdrant server, Windows, load or concurrency. The 14 questions are a smoke test, not an accuracy measure.
