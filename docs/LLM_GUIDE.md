# LLM guide

**What it is.** A large language model (LLM) predicts text one token (word piece) at a time.
**Why we use it.** To write a clear answer from policy passages and to read dates from free text.
**How it works.** We send messages (a system instruction plus the user content). The model returns
text and a token count. Providers charge by tokens. `temperature` controls randomness; we use 0.

## In WorkMate
| File in `backend/app/ai/llm/` | Job |
|---|---|
| `config.py` | model, temperature, limits, timeout, retries from `.env` |
| `client.py` | `LLMProvider` interface and the OpenAI implementation |
| `prompts.py` | prompt templates and their version |
| `schemas.py` | Pydantic shapes for structured output and token usage |
| `streaming.py` | formats Server-Sent Events |

**Data flow.** question -> retrieval -> `policy_messages` -> provider -> citation check -> reply.
While the model writes, the browser shows the draft; the checked answer then replaces it. A user can
briefly see draft text that is later rejected. That is the cost of streaming before validating.

**Structured output** makes the model return data matching `LeaveExtraction`. It is still untrusted:
the leave rules check it and you must press Confirm.

**Another provider:** write a class with `complete`, `stream`, `parse`, `embed` and add it to `PROVIDERS`.

**Offline mode:** no key means no model. The app says so on screen.

**Test it:** `pytest tests/test_llm.py tests/test_openai_client.py` (no key, no network).

## Common errors
| Symptom | Cause |
|---|---|
| "AI model is unavailable" | wrong key, no credit, rate limit or network |
| Banner "search index is out of date" | mode changed; HR presses Re-index |

## Interview questions
- **Why not trust the model for permissions?** It can be talked into anything; the backend checks identity.
- **What is prompt injection?** Text in a message or document that tries to act as an instruction. We mark
  sources as data and escape tags, and the model has no tool that can submit or approve. This lowers the
  risk; it does not remove it.
- **Why an interface for providers?** To swap vendors and to test without network calls.
