import json

import pytest

from app.ai.rag import citation_validator, hybrid_search
from app.ai.rag.chunking import chunk
from app.ai.rag.extractor import extract


def upload(client, hr, name, text, category="General"):
    return client.post("/api/documents", headers=hr, data={"category": category},
                       files={"file": (name, text.encode())})


def ask(client, headers, question, **extra):
    return client.post("/api/chat", headers=headers, json={"message": question, **extra}).json()


def test_chunks_respect_size_and_overlap():
    text = "# Title\n\n## Rules\n\n" + " ".join(f"Sentence number {i} is here." for i in range(60))
    parts = chunk(text, size=200, overlap=60)
    assert len(parts) > 3 and all(len(p.text) <= 200 and p.section == "Rules" for p in parts)
    assert parts[1].text.split(".")[0] in parts[0].text
    assert all(len(p.text) <= 100 for p in chunk("word " * 300, size=100, overlap=0))
    with pytest.raises(ValueError):
        chunk("x", size=10, overlap=10)


def test_pdf_pages_and_empty_files():
    assert [p.page for p in chunk("first page.\fsecond page.")] == [1, 2]
    with pytest.raises(ValueError):
        extract("empty.txt", b"   ")


def test_keyword_ranking_and_fusion():
    docs = {1: "parking for bicycles", 2: "expense claims and receipts", 3: "bicycle bicycle parking"}
    assert set(hybrid_search.bm25("bicycle parking", docs)) == {1, 3}
    scores = hybrid_search.fuse([1, 2], [2, 3])
    assert max(scores, key=scores.get) == 2


def test_citation_validator():
    assert citation_validator.validate("Yes [1] and [2].", 2) == [1, 2]
    assert citation_validator.validate("No citation.", 2) is None
    assert citation_validator.validate("Invented [1] [7].", 2) is None


def test_new_version_replaces_old(client, hr, employee):
    first = upload(client, hr, "canteen_guide.md", "## Lunch\n\nCanteen lunch opens at noon.").json()
    second = upload(client, hr, "canteen_guide.md", "## Lunch\n\nCanteen lunch opens at 1 pm.").json()
    assert (first["version"], second["version"]) == (1, 2)
    reply = ask(client, employee, "When does canteen lunch open?")
    assert [c["version"] for c in reply["meta"]["citations"]] == [2]
    assert "1 pm" in reply["reply"] and reply["meta"]["confidence"] == "high"
    assert client.get(f"/api/documents/{first['id']}", headers=employee).status_code == 404
    listed = [d["id"] for d in client.get("/api/documents", headers=employee).json()]
    assert second["id"] in listed and first["id"] not in listed
    assert client.post(f"/api/documents/{second['id']}/archive", headers=hr).status_code == 200
    assert not ask(client, employee, "When does canteen lunch open?")["meta"]["citations"]


def test_category_filter(client, employee):
    assert ask(client, employee, "lost laptop", category="IT")["meta"]["citations"]
    assert not ask(client, employee, "lost laptop", category="Finance")["meta"]["citations"]


def test_reindex_is_hr_only(client, hr, employee):
    assert client.post("/api/documents/reindex", headers=employee).status_code == 403
    assert client.post("/api/documents/reindex", headers=hr).json()["documents"] >= 10
    assert client.get("/api/health").json()["index_ready"] is True


def test_stream_offline_sends_one_final_event(client, employee):
    response = client.post("/api/chat/stream", headers=employee,
                           json={"message": "How long is the probation period?"})
    events = [json.loads(line[6:]) for line in response.text.split("\n\n") if line]
    assert len(events) == 1 and events[0]["meta"]["citations"][0]["title"] == "Onboarding Guide"
