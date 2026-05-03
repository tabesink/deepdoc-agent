---
name: RAG Cache Addendum
overview: Add lightweight cache reuse to reduce repeated navigation and synthesis cost for follow-up questions over the same document, while keeping the system simple and avoiding a vector database as the first step.
todos:
  - id: cache-scope
    content: "Define cacheable artifacts: exact answer, evidence paragraphs, selected paths, and topic summaries."
    status: pending
  - id: cache-store
    content: Design a small file-backed cache keyed by document fingerprint, query signature, and pipeline settings.
    status: pending
  - id: cache-warm-start
    content: Use cached selected paths and evidence to warm-start related follow-up navigation.
    status: pending
  - id: cache-events
    content: Emit cache hit, miss, stale, and warm-start events for CLI visibility.
    status: pending
  - id: cache-tests
    content: Plan tests for exact repeats, related follow-ups, stale document invalidation, and fallback to full navigation.
    status: pending
isProject: false
---

# Lightweight RAG Cache Addendum

## Recommendation

Add a small persisted evidence cache, not a full semantic/vector cache yet. The current system already caches PDF extraction and coarse chunks in [src/agentic_rag/retriever/document_processor.py](src/agentic_rag/retriever/document_processor.py), so the next meaningful gain is reusing previously discovered relevant document regions and answer-ready evidence across related questions.

This is worth doing if users ask multiple questions about the same document in one session or across repeated sessions. It will not help much for one-off questions, and exact answer caching is too brittle for legal/document QA.

## Current Gap

The existing flow redoes navigation for every document question:

```mermaid
flowchart TD
    Question[User question] --> CoarseChunks[Cached coarse chunks]
    CoarseChunks --> RouterDepth0[Router depth 0]
    RouterDepth0 --> ChildChunks[Expand selected chunks]
    ChildChunks --> RouterDepth1[Router depth 1]
    RouterDepth1 --> Evidence[Retrieved paragraphs]
    Evidence --> Synthesis[Answer synthesis]
```

The coarse chunks are cached, but these are not reused:

- selected chunk paths such as `4.2.7`
- router reasoning/scratchpad about where a topic lives
- expanded child chunks under useful parent chunks
- final retrieved paragraphs/evidence sets
- prior Q&A summaries from the same document session

## Proposed Lightweight Design

1. Add a document-scoped evidence cache.
   - Store under something like `data/cache/{doc_id}_evidence.json`.
   - Key entries by normalized question/topic signature, not raw question alone.
   - Include `doc_id`, `max_pages`, `depth`, question text, selected paths, paragraph texts or stable paragraph IDs, citations, short answer summary, and token/cost metadata.

2. Use the cache as a warm start, not as a blind answer shortcut.
   - For an exact or near-exact repeat, return cached answer if document and settings match.
   - For a related follow-up, seed navigation with cached selected paths and evidence before asking the router to search the whole document again.
   - If cached evidence looks insufficient, fall back to normal navigation.

3. Keep session memory separate from persisted cache.
   - In [cli/chat_handler.py](cli/chat_handler.py), keep the last few Q&A turns and cited paragraph IDs for conversational follow-ups.
   - In [src/agentic_rag/main.py](src/agentic_rag/main.py), load persisted evidence cache by `doc_id` for cross-session reuse.
   - The CLI should send an optional `session_id` or short `conversation_context` later only if needed.

4. Cache reusable navigation artifacts before caching synthesized answers.
   - Highest-value reusable artifact: selected chunk path plus retrieved paragraphs.
   - Medium-value artifact: router scratchpad summaries.
   - Lowest-confidence artifact: final answer text, because changed wording, follow-up context, or stricter citation needs may require resynthesis.

5. Add conservative invalidation.
   - Include a fingerprint of source PDF path/url plus file mtime/size for local files where possible.
   - Include chunking parameters such as `num_chunks`, `max_pages`, and `max_depth`.
   - Ignore old entries if these differ.

## Expected Gains

Meaningful gains are possible, but mainly after the first question on a document.

- First question: little to no LLM cost reduction, because the system still has to discover relevant regions.
- Related follow-up: likely saves one or more router calls, especially depth 0 over all coarse chunks.
- Exact repeat: can save navigation and synthesis entirely if you are comfortable returning cached answer plus citations.
- Combined with adaptive evaluation from the existing plan, this is much more valuable because evaluation currently adds up to three routine LLM calls per query.

## Pros And Cons

Pros:

- Keeps the architecture lightweight and file-based.
- Reuses actual prior work: chunk paths, evidence, citations, and topic summaries.
- Improves latency as much as cost.
- Avoids the complexity of embeddings, vector DBs, background indexing, or schema migrations.

Cons:

- Near-match detection without embeddings is imperfect.
- Bad cached evidence can bias follow-up answers toward the wrong part of the document.
- Needs careful invalidation when the PDF, page limit, depth, or chunking strategy changes.
- It reduces repeated navigation cost, but it does not eliminate synthesis cost unless exact-answer caching is allowed.

## Implementation Order

1. Add cache storage helpers in a new small module such as [src/agentic_rag/evidence_cache.py](src/agentic_rag/evidence_cache.py).
2. Add stable path metadata to navigation results in [src/agentic_rag/agents/navigator.py](src/agentic_rag/agents/navigator.py).
3. In [src/agentic_rag/main.py](src/agentic_rag/main.py), check cache after document chunks are ready and before full navigation.
4. Use cached evidence to either answer exact repeats or warm-start related follow-up navigation.
5. Emit cache events so [cli/agent_stream.py](cli/agent_stream.py) can show `cache hit`, `cache warm start`, or `cache miss`.
6. Add focused tests for cache hit, stale cache invalidation, and related follow-up fallback.

## Recommendation To Merge With Existing Plan

Do not add this before the current highest-return items: small-talk bypass, bounded prompts, combined router calls, and adaptive evaluation. Add it as the next phase after those because the current biggest avoidable cost is unconditional pipeline work, especially mandatory evaluators.

Best clean path:

1. Implement the existing hardening plan first.
2. Add file-based evidence cache as phase two.
3. Consider embeddings only if lexical/topic matching is too weak after real usage data.
