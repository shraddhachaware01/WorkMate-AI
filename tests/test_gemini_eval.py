"""Gemini eval runner: caps, scoring, no-key refusal. No network, no key."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ai.evaluation import gemini_eval as ge  # noqa: E402
from app.ai.llm.prompts import UNKNOWN  # noqa: E402
from app.ai.llm.schemas import Usage  # noqa: E402


def test_hard_cap_60_cannot_be_raised():
    with pytest.raises(ValueError):
        ge.Budget(max_requests=61)
    assert ge.Budget(max_requests=60).max_requests == 60


def test_request_cap_stops_before_61st_call():
    budget = ge.Budget(max_requests=2)
    provider = ge.CappedProvider(ge.MockProvider(), budget)
    messages = [{"role": "user", "content": '<source id="1">\nT - S\nfact\n</source>'}]
    provider.complete(messages)
    provider.complete(messages)
    with pytest.raises(ge.BudgetExceeded):
        provider.complete(messages)
    assert budget.requests == 2


def test_token_and_cost_caps():
    budget = ge.Budget(max_requests=60, max_tokens=15)
    budget.record(Usage(prompt_tokens=10, completion_tokens=10))
    with pytest.raises(ge.BudgetExceeded):
        budget.check_before()
    priced = ge.Budget(max_cost_usd=0.0, input_price_per_1m=1.0)
    priced.record(Usage(prompt_tokens=1000, completion_tokens=0))
    assert priced.estimated_cost_usd() > 0
    with pytest.raises(ge.BudgetExceeded):
        priced.check_before()


def test_every_call_type_counts():
    class Inner:
        def embed(self, texts):
            return [[0.0] for _ in texts]

        def parse(self, messages, schema):
            return None, Usage(prompt_tokens=1, completion_tokens=1)

    budget = ge.Budget(max_requests=60)
    provider = ge.CappedProvider(Inner(), budget)
    provider.embed(["x"])
    provider.parse([], None)
    assert budget.requests == 2


def test_no_key_refuses_to_run(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(ge, "ROOT", tmp_path)  # no .env here
    assert ge.find_api_key(env={}, env_file=tmp_path / ".env") == ""
    assert ge.main([]) == 2


def test_key_presence_without_printing(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_API_KEY=dummy-test-value\n")
    assert bool(ge.find_api_key(env={}, env_file=env_file))


def test_scoring_pass_refusal_and_failures():
    cases = [
        {"question": "q1", "source": "Leave Policy", "section": "Types",
         "facts": ["8 days"]},
        {"question": "q2", "source": None, "section": None, "facts": []},
        {"question": "q3", "source": "Leave Policy", "section": "Types",
         "facts": ["8 days"]},
    ]
    results = [
        {"answer": "You get 8 days [1]",
         "citations": [{"title": "Leave Policy", "section": "Types"}],
         "mode": "llm", "latency_s": 0.1, "requests": 1},
        {"answer": UNKNOWN, "citations": [], "mode": "none",
         "latency_s": 0.0, "requests": 0},
        {"answer": UNKNOWN, "citations": [], "mode": "none",
         "latency_s": 0.0, "requests": 0},
    ]
    scored = ge.score_rows(cases, results)
    assert scored["passed"] == 2
    assert scored["answerable_passed"] == 1
    assert scored["refusal_passed"] == 1
    assert scored["failures"][0]["kind"] == "refused_answerable"


def test_render_markdown_reports_caps_and_failures():
    budget = ge.Budget(max_requests=60)
    budget.record(Usage(prompt_tokens=100, completion_tokens=50))
    out = {"dev": ge.score_rows(
        [{"question": "q", "source": None, "section": None, "facts": []}],
        [{"answer": "made up", "citations": [{"title": "X", "section": "Y"}],
          "mode": "llm", "latency_s": 0.2, "requests": 1}])}
    text = ge.render_markdown(out, budget, "mock")
    assert "Requests used: 1/60" in text
    assert "answered_out_of_scope" in text
