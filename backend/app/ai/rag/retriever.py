"""candidates (SQL filter) -> keyword + vector search -> fusion -> rerank -> evidence check."""
import re
from sqlalchemy import select

from app.ai.llm.schemas import Usage
from app.ai.rag import embeddings, hybrid_search, reranker, vector_store
from app.ai.rag.embeddings import query_concepts, query_terms, terms
from app.config import get_settings
from app.models import Document, DocumentChunk


# Out-of-scope guard. TechNova policies cannot answer about another named
# company/person/place, or an impossible work location, even when the rest of
# the question matches a policy ("casual leave at Google", "work from the
# moon"). Heuristic and honest about it: a capitalised name that appears
# nowhere in the policy corpus blocks the answer; TechNova itself, acronyms
# (HR, IT, IST) and corpus words (April, Monday) never block. A lowercase
# company name will not be caught -- that limit is documented in the README.
_QUESTION_WORDS = {"how", "what", "when", "where", "who", "why", "which", "can",
                   "could", "do", "does", "is", "are", "should", "may", "am"}
_IMPOSSIBLE_PLACES = {"moon", "mars", "venus", "jupiter", "saturn", "planet", "orbit"}


def out_of_scope(question: str, corpus_vocab: set[str]) -> bool:
    tokens = re.findall(r"[A-Za-z]+", question)
    if {t.lower() for t in tokens} & _IMPOSSIBLE_PLACES:
        return True
    for index, token in enumerate(tokens):
        lower = token.lower()
        if lower in ("technova", "i") or token.isupper() or not terms(token):
            continue  # stopwords ("In", "The") are not names
        if index == 0 and lower in _QUESTION_WORDS:
            continue
        if token[0].isupper() and not set(terms(token)) & corpus_vocab:
            return True
    return False


def retrieve(db, question: str, category: str | None = None, usage: Usage | None = None) -> list[dict]:
    settings = get_settings()
    query = select(DocumentChunk, Document).join(Document, Document.id == DocumentChunk.document_id) \
        .where(Document.is_active)
    if category:
        query = query.where(Document.category == category)
    rows = {c.id: (c, d) for c, d in db.execute(query).all()}
    concepts = query_concepts(question)
    if not concepts or not rows:
        return []
    searchable = {i: f"{d.title}. {c.section}. {c.text}" for i, (c, d) in rows.items()}
    corpus_vocab = set().union(*(set(terms(text)) for text in searchable.values()))
    if out_of_scope(question, corpus_vocab):
        return []
    keyword = hybrid_search.bm25(question, searchable)[:20]
    vector = vector_store.search(embeddings.embed([" ".join(sorted(query_terms(question)))])[0],
                                 sorted({d.id for _, d in rows.values()}))
    similarity = dict(vector)
    fused = hybrid_search.fuse(keyword, [i for i, _ in vector])
    candidates = []
    for i in sorted(fused, key=fused.get, reverse=True)[:10]:
        if i not in rows:
            continue
        chunk, document = rows[i]
        candidates.append({
            "chunk_id": i, "doc_id": document.id, "title": document.title, "version": document.version,
            "section": chunk.section, "page": chunk.page, "text": chunk.text, "fused": fused[i],
            "similarity": similarity.get(i, 0.0),
            "coverage": sum(bool(c & set(terms(searchable[i]))) for c in concepts) / len(concepts)})
    semantic = embeddings.is_semantic()
    supported = [c for c in candidates if c["coverage"] >= 0.6
                 or (semantic and c["similarity"] >= settings.min_semantic_score)]
    ranked = reranker.rerank(question, supported, usage if usage is not None else Usage())
    return ranked[:settings.retrieval_top_k]


def confidence(passages: list[dict]) -> str:
    """A rough label from the evidence, not a probability."""
    if not passages:
        return "none"
    best = passages[0]
    if best["coverage"] >= 0.8:
        return "high"
    return "medium" if best["coverage"] >= 0.6 or best["similarity"] >= 0.45 else "low"
