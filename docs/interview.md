# WorkMate AI — interview pack

Honest status first: live demo https://workmate-ai-theta.vercel.app runs
key-free in **offline keyword mode** on fictional TechNova data. Tests
153/153, CI green, offline eval dev 45/45 and held-out 14/15. Real Gemini
proof is pending (runner ready, hard cap 60 requests, free key on my Mac —
see `docs/GEMINI_EVAL.md`). Nothing below claims more than that.

## 30-second pitch

WorkMate is an employee assistant for a fictional company. Employees ask
policy questions and get answers cited to the exact policy section, or an
honest refusal when the documents do not cover it. A LangGraph agent drafts
leave requests, but only a human Confirm submits and only HR approves.
Employee/HR roles, audit logs, document versions, hybrid search with
reranking, security tests, CI, and a live free-tier demo with the document
store locked against public-HR changes.

## Flow (draw this from memory)

```text
Login (JWT, role read from DB, never from token)
  -> Chat -> LangGraph route (regex intent: balance/status/leave/policy)
       policy -> search_policy tool -> RAG -> cited quote or refusal
       leave  -> collect missing slots -> draft (graph can ONLY draft)
  -> Employee Confirm (API call outside the graph) -> pending request
  -> HR approve/reject (API call outside the graph; never own request)
Every run logged: agent, trail, tools, duration, tokens/model if any.
```

## RAG pipeline

Chunk (700 chars, 100 overlap, heading-aware, page kept) -> embed -> Qdrant
(one collection per embedding space) -> out-of-scope guard -> BM25 top-20 +
vector search -> RRF fusion -> coverage gate (>=0.6 of query concepts, or
semantic >=0.30 in LLM mode) -> heuristic rerank -> top-3 -> answer.
Offline, the answer is a verbatim quote labelled extractive. With a key,
the model writes a cited answer and every `[n]` is validated against the
retrieved passages, else full refusal. No passages = standard refusal.
Confidence labels are rough evidence labels, not probabilities.

## Architecture choices and limits

- **Deterministic leave rules; LLM only for language.** Balances, dates and
  overlap are plain code. The model never decides eligibility.
- **Allow-listed tools (4):** leave balance, leave requests, policy search,
  create draft. Identity comes from the login; smuggled arguments such as
  `employee_id` are rejected.
- **Offline-first demo:** Rs0, no key to leak. Trade-off: hashed-keyword
  vectors (MD5 of stemmed terms, 1024 dims) are **not semantic** — "WFH"
  only matches "work from home" because of a small synonym list.
- **Citation support check is lexical:** numbers and >=half the content
  concepts must appear in the cited passage, else quote the policy. Catches
  invented numbers; not proof of meaning; paraphrase can false-reject.
- **Tool calling routes chat only in LLM mode** (model requests, Toolbox
  gatekeeper decides, draft-only write). Both providers mock-tested; real
  Gemini tool choices unverified. Offline routing stays regex/LangGraph.
- **Rate limits** are in-memory; login/register key on client IP, so behind
  the Render proxy visitors may share one bucket (known, documented).
- Not built: IT agent, MCP connection, Evaluation Lab UI, password reset,
  holiday calendar. Backend Docker verified on Render; compose app profile
  not run-tested locally. Cold start ~1 minute on free tiers.

## Evaluation story (30 Dec sprint)

60 questions over the 10 fictional policies: 45 dev (tuning allowed) +
15 held-out (never tuned on). Pass = top citation is the expected document
**and** section **and** the answer contains every expected fact; refusal
questions must refuse with no citation.

| Set | Baseline | After fixes |
|---|---|---|
| Dev (45) | 40/45 (answerable 33/36, refusal 7/9) | 45/45 (36/36, 9/9) |
| Held-out (15) | 14/15 | 14/15 (kept honest, not tuned away) |

Fixes, one commit each: synonym expansion (40->42), reranker body-coverage
so title chunks stop outranking answer sections (42->43), out-of-scope
guard for other companies/impossible places (43->45). Dev 45/45 is the
tuned set — never claim it generalises. 60 synthetic questions is small,
and this measures offline mode only.

Sprint safety slices: personal row removed from synthetic data; demo lock
(`DEMO_READONLY_DOCS`) returns 403 for public-HR upload/archive/re-index
while HR leave approval still works, verified live; CI badge added only
after verifying green runs.

## 15 likely questions — honest answer points

1. **Tell me about WorkMate.** Pitch above; live, fictional data, offline.
2. **Is it really AI if offline keyword?** Live demo is extractive keyword
   RAG, labelled so. LLM generation/embeddings code exists; real-LLM
   quality unmeasured until the capped Gemini run. Do not claim otherwise.
3. **Walk through a policy question.** Route -> guard -> BM25+vector ->
   RRF -> gate -> rerank -> quote+cite or refuse.
4. **Why hybrid BM25 + vector?** Exact terms plus fuzzy match; RRF fuses
   ranks. Offline vector is hashed keywords, so gain is modest for now.
5. **How do you stop hallucination?** Coverage gate, refusal, extractive
   quotes, citation support validation. Limit: lexical, not meaning.
6. **Why did "Can I WFH?" fail?** Vocabulary mismatch; query-side synonym
   expansion with concept coverage. Limit: hand-written list.
7. **Why wrong section first?** Title words inflated coverage; body-coverage
   reranking. Limit: weights tuned on 45 dev questions.
8. **"Leave at Google" / "WFH on the moon"?** Out-of-scope guard before
   retrieval. Limit: lowercase company names slip through.
9. **Where is the agency?** LangGraph state, slot-filling, tools, drafts.
   Routing is regex by design — deterministic, safe, cheap for 4 intents.
10. **Tool-calling safety?** Allow-list, strict schemas, identity from
    login, draft-only. Limit: mock-tested; real Gemini run pending.
11. **Can AI approve leave?** No. Confirm and HR decision are API calls
    outside the graph; HR cannot decide their own request.
12. **Auth/roles?** scrypt + JWT, role from DB, HR-only dependencies,
    security headers, input limits. Limits: session-storage token, no
    password reset, shared-IP rate-limit bucket behind proxy.
13. **How did you evaluate?** Dev/held-out split, doc+section+facts rule,
    refusal scoring, baseline -> fix -> remeasure per commit.
14. **Why is the demo slow?** Vercel + Render + Neon free tiers; wake-up
    plus migrate/seed/index rebuild. Not production infrastructure.
15. **What next?** Capped Gemini eval on my Mac, then MCP server over the
    same Toolbox, learned reranker, password reset. See docs/ROADMAP.md.

## Explain-back questions (2 per sprint slice)

- **Privacy:** Why is a public demo password acceptable here? What did the
  privacy commit remove and why before sharing?
- **Demo lock:** Which 3 endpoints are blocked, which HR action still
  works? Why enforce in the backend, not by hiding buttons?
- **CI:** What runs on every push and why no secrets? Why add the badge
  only after checking Actions?
- **Eval baseline:** What makes a question pass? Why keep 15 held-out
  untouched, and what do 45/45 vs 14/15 honestly mean?
- **Synonyms:** Why query-side only? Name a question synonyms cannot fix.
- **Reranker:** How did a disclaimer chunk outrank the answer? Explain the
  score weights and the new body-coverage term.
- **Out-of-scope:** Trace "leave at Google" vs "leave in April". Name a
  phrasing that defeats the guard.
- **README:** Which claims are measured, which are not verified? What does
  the README already tell a recruiter about slow/offline demo?
- **Gemini runner:** Why does retrieval stay offline during the Gemini run?
  How does the 60-request cap count every provider call type?
