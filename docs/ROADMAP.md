# Roadmap

Done: LLM provider layer (Gemini/OpenAI, streaming, structured output, token
tracking, native tool calling for both providers), RAG (chunking with overlap,
hybrid search, reranking, citation existence + support check, document
versions, re-index), LangGraph leave agent with human confirmation, security
hardening, 60-question offline evaluation, Gemini eval runner (mock-tested),
deployment on free tiers (Vercel + Render + Neon) with CI.

Next, in order:
1. Real Gemini run on the developer's Mac (free key, 60-question cap) and
   publish measured results.
2. MCP server exposing the same Toolbox tools with the same permissions.
3. IT tickets + IT agent; split the route file.
4. Evaluation Lab screen over the existing eval runners.
5. Observability: latency/cost dashboard over execution logs.

Deliberately skipped for now: fine-tuning, Kubernetes, more agents before the
core proof above, planner/reviewer orchestration.
