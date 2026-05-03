---
name: Implement RAG Cache
overview: Complete the lightweight RAG cache addendum by adding a durable evidence cache with conservative invalidation, exact-answer hits, strong-match related follow-up reuse, cache events, and focused tests.
todos:
  - id: cache-module
    content: Add durable evidence cache module with file-backed storage, fingerprints, normalization, lookup, and store APIs.
    status: completed
  - id: main-integration
    content: Integrate durable cache into run_sample with exact-answer hits, conservative related warm starts, stale handling, and cache events.
    status: completed
  - id: navigator-metadata
    content: Ensure navigation results carry stable display paths and useful metadata for cache entries.
    status: completed
  - id: cli-events
    content: Update CLI stream rendering for stale and fallback cache statuses.
    status: completed
  - id: tests
    content: Add focused cache tests and run the lightweight test suite.
    status: completed
isProject: false
---

# Implement Lightweight RAG Cache

## Target Behavior

Implement the addendum as a persisted, document-scoped evidence cache. Exact repeat questions may return the cached final answer when the document fingerprint and pipeline settings match. Related follow-ups should only reuse cached evidence when the lexical/topic match is strong; otherwise the system should emit a cache miss/fallback event and run normal navigation.

```mermaid
flowchart TD
    question[Question] --> docIdentity[Document Identity]
    docIdentity --> cacheLookup[Evidence Cache Lookup]
    cacheLookup --> exactHit[Exact Hit]
    cacheLookup --> relatedHit[Strong Related Hit]
    cacheLookup --> miss[Miss Or Stale]
    exactHit --> cachedAnswer[Return Cached Answer]
    relatedHit --> cachedEvidence[Reuse Cached Evidence]
    cachedEvidence --> synthesize[Synthesize Fresh Answer]
    miss --> documentProcessor[Process Cached Chunks]
    documentProcessor --> navigate[Full Navigation]
    navigate --> synthesize
    synthesize --> storeCache[Store Evidence Entry]
```

## Files To Change

- Add `[src/agentic_rag/evidence_cache.py](src/agentic_rag/evidence_cache.py)` for durable cache storage, cache keys, document/settings fingerprinting, lookup, invalidation, and entry serialization.
- Update `[src/agentic_rag/main.py](src/agentic_rag/main.py)` to use the durable cache instead of only `[src/agentic_rag/session_evidence_cache.py](src/agentic_rag/session_evidence_cache.py)`, emit `hit`, `miss`, `stale`, and `warm_start` statuses, and store successful navigation/synthesis artifacts.
- Update `[src/agentic_rag/agents/navigator.py](src/agentic_rag/agents/navigator.py)` if needed so cached entries include stable selected/display paths and scratchpad summaries, not just paragraphs.
- Update `[cli/agent_stream.py](cli/agent_stream.py)` to render the new `stale` and fallback cache statuses clearly.
- Add focused tests in `[tests/test_lightweight_hardening.py](tests/test_lightweight_hardening.py)` or a new cache-specific test module.
- Consider adding `data/cache/` to `[.gitignore](.gitignore)` so runtime cache files are not committed.

## Implementation Details

- Cache storage:
  - Store JSON files under `data/cache/`, keyed by `doc_id`, for example `data/cache/doc_xxx_evidence.json`.
  - Keep the file schema small: `version`, `doc_id`, `document_fingerprint`, `settings_fingerprint`, and `entries`.
  - Each entry should include normalized question signature, original question, paragraphs, citations, answer, selected paths/display IDs, scratchpad summary if available, and lightweight metadata such as timestamps and cache mode.

- Invalidation:
  - For local PDFs, fingerprint source path plus file size and mtime.
  - For URLs, fingerprint the URL and downloaded/cached PDF file metadata when available.
  - Include pipeline settings that affect evidence shape: `max_pages`, `max_depth`, `num_chunks`, and child chunk/nav limits if they are exposed.
  - Treat mismatches as stale and ignore old entries.

- Lookup behavior:
  - Exact normalized question match returns cached answer/citations immediately.
  - Related lookup uses the existing lexical overlap idea but raises the bar for persisted reuse, then re-synthesizes from cached paragraphs rather than returning old wording.
  - If no strong related match exists, run full navigation and store the new result.
  - Preserve the existing `session_id` path as an optional dimension for in-session memory, but do not require it for persisted document cache reuse.

- Events:
  - Emit `cache` events with statuses: `miss`, `hit`, `warm_start`, `stale`, and optionally `fallback` when related evidence is insufficient.
  - Include `mode`, `score`, `paragraphs`, and enough metadata for CLI display without exposing full cache contents.

## Test Plan

- Unit-test cache serialization/deserialization and schema stability.
- Unit-test exact repeat lookup returns a cached answer only when document/settings fingerprints match.
- Unit-test stale invalidation for changed local PDF mtime/size and changed `max_pages` or `max_depth`.
- Unit-test related follow-up behavior: strong overlap reuses cached evidence; weak overlap falls back to full navigation.
- Unit-test CLI/event rendering for `hit`, `miss`, `stale`, and `warm_start` statuses.
- Run the existing lightweight test suite after implementation.