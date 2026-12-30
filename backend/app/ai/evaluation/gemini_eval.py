"""Gemini generation evaluation over the same 60 questions as offline_eval.

Hard caps (Shraddha approved: free key on her Mac, cap 60 questions):
- At most 60 Gemini requests total. --max-requests above 60 is rejected.
- Retrieval stays offline keyword (same as offline_eval), so embeddings and
  reranking make ZERO Gemini calls. Only answer generation calls Gemini:
  one request per answerable question, zero for refusals with no passages.
- Token and estimated-cost caps stop the run before the next request.
- The key is read from GEMINI_API_KEY in the environment or the repo-root
  .env file. It is never printed, logged, or written to results.

Mock mode (no key, no network) proves the runner end to end:
    python backend/app/ai/evaluation/gemini_eval.py --mock

Real run (her Mac only, key in repo-root .env, never in chat/Git/Render):
    python backend/app/ai/evaluation/gemini_eval.py --max-requests 60

This measures Gemini generation over offline keyword retrieval. It does not
measure Gemini embeddings or semantic search.
"""
import argparse
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "backend"))

HARD_MAX_REQUESTS = 60


class BudgetExceeded(Exception):
    pass


class Budget:
    """Counts every provider request; stops before any cap is crossed."""

    def __init__(self, max_requests=60, max_tokens=150_000,
                 max_cost_usd=0.0, input_price_per_1m=0.0,
                 output_price_per_1m=0.0):
        if max_requests > HARD_MAX_REQUESTS:
            raise ValueError(
                f"max_requests {max_requests} exceeds hard cap {HARD_MAX_REQUESTS}")
        if max_requests < 1 or max_tokens < 1:
            raise ValueError("caps must be positive")
        self.max_requests = max_requests
        self.max_tokens = max_tokens
        self.max_cost_usd = max_cost_usd
        self.input_price = input_price_per_1m
        self.output_price = output_price_per_1m
        self.requests = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0

    @property
    def tokens(self):
        return self.prompt_tokens + self.completion_tokens

    def estimated_cost_usd(self):
        return (self.prompt_tokens / 1e6 * self.input_price
                + self.completion_tokens / 1e6 * self.output_price)

    def check_before(self):
        if self.requests >= self.max_requests:
            raise BudgetExceeded(
                f"request cap reached ({self.requests}/{self.max_requests})")
        if self.tokens >= self.max_tokens:
            raise BudgetExceeded(
                f"token cap reached ({self.tokens}/{self.max_tokens})")
        if self.estimated_cost_usd() > self.max_cost_usd:
            raise BudgetExceeded(
                f"cost cap exceeded (est ${self.estimated_cost_usd():.4f} "
                f"> ${self.max_cost_usd:.4f})")

    def record(self, usage):
        self.requests += 1
        self.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
        self.completion_tokens += getattr(usage, "completion_tokens", 0) or 0


class CappedProvider:
    """Wraps a provider so EVERY call (complete/stream/parse/embed) counts."""

    def __init__(self, inner, budget):
        self.inner = inner
        self.budget = budget

    def complete(self, messages):
        self.budget.check_before()
        text, usage = self.inner.complete(messages)
        self.budget.record(usage)
        return text, usage

    def stream(self, messages):
        self.budget.check_before()
        counted = False
        for part in self.inner.stream(messages):
            if hasattr(part, "prompt_tokens"):
                self.budget.record(part)
                counted = True
            yield part
        if not counted:  # provider gave no usage; still count the request
            from app.ai.llm.schemas import Usage
            self.budget.record(Usage())

    def parse(self, messages, schema):
        self.budget.check_before()
        parsed, usage = self.inner.parse(messages, schema)
        self.budget.record(usage)
        return parsed, usage

    def embed(self, texts):
        self.budget.check_before()
        vectors = self.inner.embed(texts)
        from app.ai.llm.schemas import Usage
        self.budget.record(Usage())
        return vectors

    def complete_with_tools(self, messages, tools):
        self.budget.check_before()
        text, calls, usage = self.inner.complete_with_tools(messages, tools)
        self.budget.record(usage)
        return text, calls, usage


class MockProvider:
    """No key, no network: quotes the first source, like extractive mode."""

    def complete(self, messages):
        from app.ai.llm.schemas import Usage
        user = messages[-1]["content"]
        match = re.search(r'<source id="1">\n[^\n]*\n(.*?)</source>',
                          user, re.S)
        text = match.group(1).strip() if match else ""
        return f"{text} [1]", Usage(model="mock", prompt_tokens=10,
                                     completion_tokens=10)


def find_api_key(env=None, env_file=None):
    """Key from environment, else repo-root .env. Returns '' if absent.

    The value is only ever passed to the provider constructor; callers must
    not print it. Presence can be checked with bool(find_api_key()).
    """
    env = os.environ if env is None else env
    if env.get("GEMINI_API_KEY"):
        return env["GEMINI_API_KEY"]
    env_file = ROOT / ".env" if env_file is None else env_file
    if Path(env_file).exists():
        for line in Path(env_file).read_text().splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def load(name):
    return json.loads((HERE / f"{name}_questions.json").read_text())


def score_rows(cases, results):
    """Same pass rule as offline_eval, applied to (case, result) pairs."""
    from app.ai.llm.prompts import UNKNOWN
    rows = []
    for case, result in zip(cases, results):
        cites = result["citations"]
        top = cites[0] if cites else None
        if case["source"] is None:
            ok = not cites and result["answer"] == UNKNOWN
            kind = "refusal_ok" if ok else "answered_out_of_scope"
        elif not cites:
            ok, kind = False, "refused_answerable"
        elif top["title"] != case["source"]:
            ok, kind = False, "wrong_document"
        elif top["section"] != case["section"]:
            ok, kind = False, "wrong_section"
        elif not all(f.lower() in result["answer"].lower()
                     for f in case["facts"]):
            ok, kind = False, "missing_fact"
        else:
            ok, kind = True, "pass"
        rows.append({"question": case["question"], "expected": case["source"],
                     "expected_section": case["section"],
                     "got": top["title"] if top else None,
                     "got_section": top["section"] if top else None,
                     "ok": ok, "kind": kind,
                     "latency_s": result.get("latency_s"),
                     "requests": result.get("requests", 0),
                     "prompt_tokens": result.get("prompt_tokens", 0),
                     "completion_tokens": result.get("completion_tokens", 0),
                     "mode": result.get("mode")})
    answerable = [r for r in rows if r["expected"]]
    refusals = [r for r in rows if not r["expected"]]
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    lat = [r["latency_s"] for r in rows if r["latency_s"] is not None]
    return {"total": len(rows), "passed": sum(r["ok"] for r in rows),
            "answerable_total": len(answerable),
            "answerable_passed": sum(r["ok"] for r in answerable),
            "refusal_total": len(refusals),
            "refusal_passed": sum(r["ok"] for r in refusals),
            "wrong_section": kinds.get("wrong_section", 0),
            "kinds": kinds, "rows": rows,
            "mean_latency_s": round(sum(lat) / len(lat), 3) if lat else None,
            "failures": [r for r in rows if not r["ok"]]}


def run(provider, budget, sets=("dev", "heldout")):
    """Seed throwaway DB offline, then answer with the capped provider."""
    from app.ai import llm
    from app.ai.rag import embeddings, generator
    from app.database.seed import seed
    from app.database.session import Base, SessionLocal, engine

    # Retrieval must stay offline keyword: zero embedding/rerank calls.
    embeddings.embed = lambda texts: [embeddings._keyword_vector(t)
                                      for t in texts]
    embeddings.is_semantic = lambda: False
    llm.set_provider(provider)
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        out = {}
        with SessionLocal() as db:
            seed(db, "EvalOnlyPassword1")
            for name in sets:
                cases = load(name)
                results = []
                for case in cases:
                    before = budget.requests
                    start = time.perf_counter()
                    try:
                        result = generator.answer(db, case["question"])
                    except BudgetExceeded:
                        result = {"answer": "", "citations": [],
                                  "mode": "budget_exceeded",
                                  "usage": None}
                    usage = result.get("usage")
                    results.append({
                        **result,
                        "latency_s": round(time.perf_counter() - start, 3),
                        "requests": budget.requests - before,
                        "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
                        "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
                    })
                out[name] = score_rows(cases, results)
        return out
    finally:
        llm.set_provider(None)


def render_markdown(out, budget, mode):
    lines = [f"# Gemini evaluation results ({mode})", "",
             "Same 60 questions as offline_eval (45 dev + 15 held-out), "
             "Gemini generation over offline keyword retrieval. "
             f"Requests used: {budget.requests}/{budget.max_requests}. "
             f"Tokens: {budget.prompt_tokens} prompt + "
             f"{budget.completion_tokens} completion. "
             f"Estimated cost: ${budget.estimated_cost_usd():.4f} "
             f"(cap ${budget.max_cost_usd:.4f}).", "",
             "| Set | Overall | Answerable | Refusal | Wrong-section | Mean latency |",
             "|---|---|---|---|---|---|"]
    for name, s in out.items():
        lines.append(f"| {name} ({s['total']}) | {s['passed']}/{s['total']} "
                     f"| {s['answerable_passed']}/{s['answerable_total']} "
                     f"| {s['refusal_passed']}/{s['refusal_total']} "
                     f"| {s['wrong_section']} | {s['mean_latency_s']}s |")
    for name, s in out.items():
        if s["failures"]:
            lines += ["", f"## {name} failures", ""]
            lines += [f"- [{r['kind']}] {r['question']} "
                      f"expected={r['expected']}/{r['expected_section']} "
                      f"got={r['got']}/{r['got_section']}"
                      for r in s["failures"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true",
                        help="no key, no network; proves the runner")
    parser.add_argument("--max-requests", type=int, default=60)
    parser.add_argument("--max-tokens", type=int, default=150_000)
    parser.add_argument("--max-cost-usd", type=float, default=0.0,
                        help="estimated-cost cap; 0 = free-tier only")
    parser.add_argument("--input-price-per-1m", type=float, default=0.0)
    parser.add_argument("--output-price-per-1m", type=float, default=0.0)
    parser.add_argument("--out", default=str(HERE / "GEMINI_RESULTS.md"))
    args = parser.parse_args(argv)

    budget = Budget(args.max_requests, args.max_tokens, args.max_cost_usd,
                    args.input_price_per_1m, args.output_price_per_1m)

    tmp = tempfile.mkdtemp(prefix="workmate-gemini-eval-")
    os.environ.update(
        JWT_SECRET="eval-only-secret-key-0123456789abcdef",
        DATABASE_URL=f"sqlite:///{tmp}/eval.db",
        QDRANT_URL="", QDRANT_PATH=":memory:", OPENAI_API_KEY="",
        LLM_RERANK="false")

    if args.mock:
        inner, mode = MockProvider(), "mock, no key, no network"
    else:
        key = find_api_key()
        if not key:
            print("No GEMINI_API_KEY found in environment or repo-root .env. "
                  "Refusing to run. Add the free key to .env on your Mac "
                  "(never in chat, Git, or Render), or use --mock.")
            return 2
        os.environ["GEMINI_API_KEY"] = key  # provider config only; never printed
        os.environ["LLM_PROVIDER"] = "gemini"
        from app.ai.llm.client import GeminiProvider
        from app.ai.llm.config import llm_config
        inner, mode = GeminiProvider(llm_config()), "real Gemini, free key"

    out = run(CappedProvider(inner, budget), budget)
    Path(args.out).write_text(render_markdown(out, budget, mode))
    for name, s in out.items():
        print(f"{name}: {s['passed']}/{s['total']} overall | "
              f"answerable {s['answerable_passed']}/{s['answerable_total']} | "
              f"refusal {s['refusal_passed']}/{s['refusal_total']} | "
              f"mean latency {s['mean_latency_s']}s")
    print(f"requests {budget.requests}/{budget.max_requests} | "
          f"tokens {budget.tokens} | "
          f"est cost ${budget.estimated_cost_usd():.4f} | wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
