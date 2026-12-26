# Upgrade plan

Each stage must pass all tests and leave the app runnable.

1. **LLM layer** (done): provider interface, config, prompts, structured output, streaming, tokens.
2. **RAG** (done): extraction, chunking with overlap, hybrid search, reranking, citation check,
   confidence, document versions, re-index.
3. **Tickets and agents:** IT tickets first, then IT, Employee Information and HR agents; attendance,
   profile and employee management pages; split the route file.
4. **Orchestration:** `ai/orchestration/`, database checkpoints, interrupts for confirmation.
5. **Memory:** summaries, delete own history, retention.
6. **MCP server:** tools that call the same services with the same permissions, with tests.
7. **Evaluation:** 100 questions, metrics, stored results, Lab page.
8. **Observability:** traces, latency, cost estimates, Control Center.
9. **Deployment:** Dockerfiles, compose, production settings, deployment guide.

Learning guides are written with the stage they explain.
