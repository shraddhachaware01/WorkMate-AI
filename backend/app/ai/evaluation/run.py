"""Retrieval check against the seeded database. Run: python -m app.ai.evaluation.run"""
import json
from pathlib import Path

from app.ai.rag import generator
from app.database.session import SessionLocal

cases = json.loads((Path(__file__).parent / "questions.json").read_text())
passed = 0
for case in cases:
    with SessionLocal() as db:
        result = generator.answer(db, case["question"])
    got = result["citations"][0]["title"] if result["citations"] else None
    ok = got == case["source"]
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {case['question']}  expected={case['source']}  got={got}")
print(f"\n{passed}/{len(cases)} passed (checks the cited document, not answer wording)")
