# Gemini evaluation — run on Shraddha's Mac (free key, cap 60)

Status: **runner ready and mock-tested; real Gemini run not done yet.**
No real-LLM quality is claimed until this run's results are recorded.

The runner asks the same 60 questions as the offline eval (45 dev +
15 held-out). Retrieval stays offline keyword, so embeddings/reranking make
zero Gemini calls. Only answer generation calls Gemini — one request per
answerable question, zero for refusals. Hard caps: **60 requests maximum**
(the runner rejects a higher cap), 150,000 tokens, estimated cost cap
$0.00 by default (free-tier only; set prices/cap only if that ever changes).

## Mac steps (simple)

1. Pull the latest code:

   ```bash
   git pull
   ```

2. Put the free Gemini key in the repo-root `.env` file (the same folder as
   `README.md` — the app reads `.env` from the repo root, not `backend/`).
   One line, never in chat, never committed, never on Render:

   ```text
   GEMINI_API_KEY=<your free key>
   ```

   Check the key is present **without printing it**:

   ```bash
   grep -q '^GEMINI_API_KEY=.' .env && echo "key present" || echo "key missing"
   ```

3. Run once (this is the only command; it stops itself at the caps):

   ```bash
   python backend/app/ai/evaluation/gemini_eval.py --max-requests 60
   ```

   Use the Python from the project venv if `python` is not set up:
   `backend/venv/bin/python backend/app/ai/evaluation/gemini_eval.py --max-requests 60`

4. Send back the terminal output and the generated file
   `backend/app/ai/evaluation/GEMINI_RESULTS.md`. Do not send the key.

Mock proof without any key or network:

```bash
python backend/app/ai/evaluation/gemini_eval.py --mock
```

Mock result (30 Dec 2026): dev 45/45, held-out 14/15, 47/60 requests —
the mock quotes the top passage, so it only proves the runner, caps and
scoring. It says nothing about Gemini quality.

## What gets recorded

Accuracy (overall / answerable / refusal / wrong-section), mean latency,
requests used, prompt+completion tokens, estimated cost, and every failure
with expected vs got document/section — in `GEMINI_RESULTS.md`.
