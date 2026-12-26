"""Runs the real OpenAI SDK against hand-written HTTP replies. No network, no key."""
import json

import httpx
from openai import OpenAI

from app.ai.llm.client import OpenAIProvider
from app.ai.llm.config import llm_config
from app.ai.llm.schemas import Ranking, Usage

USAGE = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}


def reply(content):
    return {"id": "1", "object": "chat.completion", "created": 0, "model": "m", "usage": USAGE,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}]}


def handler(request):
    body = json.loads(request.content)
    if request.url.path.endswith("/embeddings"):
        return httpx.Response(200, json={"object": "list", "model": "e", "usage": USAGE, "data": [
            {"object": "embedding", "index": i, "embedding": [0.5]} for i in range(len(body["input"]))]})
    if body.get("stream"):
        base = {"id": "1", "object": "chat.completion.chunk", "created": 0, "model": "m"}
        parts = [{**base, "choices": [{"index": 0, "delta": {"content": t}}]} for t in ("Hi ", "there")]
        parts.append({**base, "choices": [], "usage": USAGE})
        text = "".join(f"data: {json.dumps(p)}\n\n" for p in parts) + "data: [DONE]\n\n"
        return httpx.Response(200, text=text, headers={"content-type": "text/event-stream"})
    if "response_format" in body:
        return httpx.Response(200, json=reply('{"best_first": [2, 1]}'))
    return httpx.Response(200, json=reply("Hello"))


def test_all_four_calls():
    provider = OpenAIProvider.__new__(OpenAIProvider)
    provider.config = llm_config()
    provider.client = OpenAI(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    messages = [{"role": "user", "content": "x"}]
    assert provider.complete(messages)[0] == "Hello"
    *tokens, usage = provider.stream(messages)
    assert tokens == ["Hi ", "there"] and isinstance(usage, Usage) and usage.total == 10
    assert provider.parse(messages, Ranking)[0].best_first == [2, 1]
    assert provider.embed(["a", "b"]) == [[0.5], [0.5]]
