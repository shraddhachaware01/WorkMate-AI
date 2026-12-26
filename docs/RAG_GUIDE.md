# RAG guide

**What it is.** Retrieval-Augmented Generation: find relevant text first, then answer only from it.
**Why.** The model does not know TechNova's rules and would otherwise guess.

## Pipeline and files (`backend/app/ai/rag/`)
| Step | File | How |
|---|---|---|
| Extract and clean | `extractor.py` | PDF or text; 100 page limit; scanned PDFs not supported |
| Chunk | `chunking.py` | by heading and sentence, 700 characters, overlap up to 100 |
| Embed | `embeddings.py` | OpenAI embeddings; offline uses **keyword hashing, which is not semantic** |
| Store | `vector_store.py` | Qdrant; one collection per embedding model |
| Index, versions | `ingestion.py` | database is the source of truth |
| Keyword + vector | `hybrid_search.py` | BM25 and Reciprocal Rank Fusion |
| Rerank | `reranker.py` | heuristic by default; `LLM_RERANK=true` uses the model |
| Gate and confidence | `retriever.py` | refuses if evidence is too weak |
| Answer | `generator.py` | model, or quote the passage offline |
| Check citations | `citation_validator.py` | rejects missing or invented numbers |

**Key ideas.** BM25 rewards rare words that appear in a chunk. Vector search compares meanings (only
with real embeddings). RRF adds `1 / (60 + rank)` from both lists, so their scores need not be comparable.
Overlap stops a fact being lost at a chunk boundary.

**Limits.** The citation check proves the source exists, not that it supports the sentence. "Evidence
match" is a rough label, not a probability. `MIN_SEMANTIC_SCORE` (0.30) has not been tuned with real
embeddings.

**Test it:** `pytest tests/test_rag.py tests/test_rag_v2.py`, or `python -m app.ai.evaluation.run`.

## Common errors
| Symptom | Fix |
|---|---|
| Good question refused (offline) | use words from the policy, or enable a model |
| "No readable text" | the PDF is scanned images |

## Interview questions
- **Why hybrid search?** Keywords catch exact terms such as codes; vectors catch paraphrases.
- **How do you handle a new policy version?** Index the new one, retire the old, filter by active documents.
- **How do you reduce hallucination?** Evidence gate, strict prompt, temperature 0, citation check, evaluation.
