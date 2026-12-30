# Offline evaluation results

60 questions over the 10 seeded fictional TechNova policies: 45 dev
(`dev_questions.json`, used to choose fixes) + 15 held-out
(`heldout_questions.json`, never tuned on; final reporting only).
Runner: `python backend/app/ai/evaluation/offline_eval.py dev|heldout|all`
from the repo root. No API key, no network, throwaway SQLite, in-memory Qdrant.

A question passes when the top citation is the expected document **and**
section and the quoted answer contains every expected fact. Refusal questions
pass when there is no citation and the answer is the standard refusal.

**Scope honesty:** this measures offline keyword mode only (hashed-keyword
vectors + BM25, extractive quotes). It says nothing about real-LLM quality,
which is still unmeasured.

## Baseline (30 Dec 2026, before fixes, commit 9be9990)

| Set | Overall | Answerable | Refusal | Wrong-section |
|---|---|---|---|---|
| Dev (45) | 40/45 | 33/36 | 7/9 | 0 |
| Held-out (15) | 14/15 | 11/12 | 3/3 | 0 |

Dev failures by type: 3 refused-but-answerable, 2 answered-out-of-scope.

- Refused but answerable: "Can I WFH?" (policy says "work from home"),
  "How much can I claim for a hotel?" (answer split across expense sections),
  "When is my appraisal?" (policy says "performance reviews").
- Answered out of scope: casual leave "at Google" and work from home
  "on the moon" were answered from TechNova policies.

## After fixes (30 Dec 2026)

| Set | Overall | Answerable | Refusal | Wrong-section |
|---|---|---|---|---|
| Dev (45) | 45/45 | 36/36 | 9/9 | 0 |
| Held-out (15) | 14/15 | 11/12 | 3/3 | 0 |

Per fix (dev): synonym expansion 40/45 -> 42/45; body-coverage reranking
42/45 -> 43/45 (answerable 36/36, wrong-section back to 0); out-of-scope
guard 43/45 -> 45/45 (refusal 9/9). Held-out was run only for baseline and
final reporting and did not change: its one failure is a refused-but-
answerable question, kept honest rather than tuned away.

## Gemini run: pending

Runner ready (`gemini_eval.py`, mock-tested, hard cap 60 requests, free key
on Shraddha's Mac only — see `docs/GEMINI_EVAL.md`). Real Gemini results are
not recorded yet and no real-LLM quality is claimed.
