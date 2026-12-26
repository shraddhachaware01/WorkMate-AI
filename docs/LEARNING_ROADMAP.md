# Learning roadmap (Stages 1 and 2)

Do one step a day. Explain each aloud before moving on.

1. Run the app and use every page.
2. `services/leave.py` with `tests/test_leave.py`: the business rules.
3. `services/security.py` and `tests/test_security.py`: login and permissions.
4. `ai/rag/chunking.py`: change `CHUNK_SIZE`, re-index, see what changes.
5. `ai/rag/hybrid_search.py`: work out BM25 and RRF for three tiny sentences on paper.
6. `ai/rag/retriever.py` and `generator.py`: trace one question.
7. `ai/llm/client.py` and `LLM_GUIDE.md`.
8. `ai/agents/assistant.py`: draw the graph yourself.
9. Change one thing (a new policy, a new test) without help.
