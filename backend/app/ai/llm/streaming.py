"""Server-Sent Events: each event is one JSON object."""
import json


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"
