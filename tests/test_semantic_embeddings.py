"""Semantic embeddings: real provider path when a key exists, honest label otherwise.

Mock transport only -- this proves wiring, not semantic quality. Quality needs
the real Gemini run on Shraddha's Mac.
"""
import pytest

from app.ai import llm
from app.ai.llm.client import GeminiProvider
from app.ai.llm.config import LLMConfig
from app.ai.rag import embeddings


class FakeProvider:
    def embed(self, texts):
        return [[1.0, 0.0, 0.0] for _ in texts]


class BrokenProvider:
    def __init__(self, vectors):
        self.vectors = vectors

    def embed(self, texts):
        return self.vectors


def test_offline_mode_labelled_not_semantic():
    llm.set_provider(None)
    assert embeddings.is_semantic() is False
    assert "not semantic" in embeddings.mode()
    assert embeddings.space() == "keyword"
    vectors = embeddings.embed(["casual leave"])
    assert len(vectors[0]) == embeddings.KEYWORD_DIM


def test_provider_vectors_used_when_key_present():
    llm.set_provider(FakeProvider())
    try:
        assert embeddings.is_semantic() is True
        assert embeddings.embed(["anything"]) == [[1.0, 0.0, 0.0]]
        assert "semantic" in embeddings.mode()
    finally:
        llm.set_provider(None)


@pytest.mark.parametrize("vectors", [
    [],                      # wrong count
    [[1.0], [1.0, 2.0]],    # inconsistent dimensions (count also wrong for 1 text -> still error)
    [[]],                    # empty vector
    [[float("nan")]],        # non-finite
])
def test_broken_provider_vectors_rejected(vectors):
    llm.set_provider(BrokenProvider(vectors))
    try:
        with pytest.raises(llm.LLMError):
            embeddings.embed(["one text"])
    finally:
        llm.set_provider(None)


def test_gemini_embed_mock_transport():
    config = LLMConfig(provider="gemini", api_key="test", model="m",
                       embedding_model="gemini-embedding-001", temperature=0.0,
                       max_tokens=10, timeout=5, retries=0)
    provider = GeminiProvider.__new__(GeminiProvider)
    provider.config = config
    calls = []

    class Models:
        def embed_content(self, model, contents):
            calls.append((model, contents))
            return type("R", (), {"embeddings": [
                type("E", (), {"values": [0.1, 0.2]})() for _ in contents]})()

    provider.client = type("C", (), {"models": Models()})()
    assert provider.embed(["a", "b"]) == [[0.1, 0.2], [0.1, 0.2]]
    assert calls == [("gemini-embedding-001", ["a", "b"])]
