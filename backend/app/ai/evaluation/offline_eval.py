"""Offline retrieval evaluation over the 10 seeded fictional policies.

Run from the repo root (no API key, no network, throwaway SQLite + in-memory
Qdrant):
    python backend/app/ai/evaluation/offline_eval.py dev
    python backend/app/ai/evaluation/offline_eval.py heldout
    python backend/app/ai/evaluation/offline_eval.py all --json

60 questions total: 45 dev (used to choose fixes) + 15 held-out (never tuned
on; final reporting only). A question passes when the top citation is the
expected document AND section and the quoted answer contains every expected
fact. Refusal questions pass when there is no citation and the answer is the
standard refusal. This measures offline keyword mode only; it says nothing
about real-LLM quality.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "backend"))

_tmp = tempfile.mkdtemp(prefix="workmate-eval-")
os.environ.update(
    JWT_SECRET="eval-only-secret-key-for-offline-evaluation-0123456789",
    DATABASE_URL=f"sqlite:///{_tmp}/eval.db",
    QDRANT_URL="", QDRANT_PATH=":memory:",
    OPENAI_API_KEY="", GEMINI_API_KEY="",
)


def load(name: str) -> list[dict]:
    return json.loads((HERE / f"{name}_questions.json").read_text())


def score(cases: list[dict]) -> dict:
    from app.ai.llm.prompts import UNKNOWN
    from app.ai.rag import generator
    from app.database.seed import seed
    from app.database.session import Base, SessionLocal, engine

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db, "EvalOnlyPassword1")
        rows = []
        for case in cases:
            result = generator.answer(db, case["question"])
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
            elif not all(f.lower() in result["answer"].lower() for f in case["facts"]):
                ok, kind = False, "missing_fact"
            else:
                ok, kind = True, "pass"
            rows.append({"question": case["question"], "expected": case["source"],
                         "expected_section": case["section"],
                         "got": top["title"] if top else None,
                         "got_section": top["section"] if top else None,
                         "ok": ok, "kind": kind})
    answerable = [r for r in rows if r["expected"]]
    refusals = [r for r in rows if not r["expected"]]
    kinds: dict[str, int] = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    return {
        "total": len(rows), "passed": sum(r["ok"] for r in rows),
        "answerable_total": len(answerable),
        "answerable_passed": sum(r["ok"] for r in answerable),
        "refusal_total": len(refusals),
        "refusal_passed": sum(r["ok"] for r in refusals),
        "wrong_section": kinds.get("wrong_section", 0),
        "kinds": kinds, "rows": rows,
    }


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "dev"
    names = ["dev", "heldout"] if which == "all" else [which]
    out = {name: score(load(name)) for name in names}
    if "--json" in sys.argv:
        print(json.dumps(out, indent=1))
        return
    for name, s in out.items():
        print(f"{name}: {s['passed']}/{s['total']} overall | "
              f"answerable {s['answerable_passed']}/{s['answerable_total']} | "
              f"refusal {s['refusal_passed']}/{s['refusal_total']} | "
              f"wrong-section {s['wrong_section']} | kinds {s['kinds']}")
        for r in s["rows"]:
            if not r["ok"]:
                print(f"  FAIL [{r['kind']}] {r['question']} "
                      f"expected={r['expected']}/{r['expected_section']} "
                      f"got={r['got']}/{r['got_section']}")


if __name__ == "__main__":
    main()
