---
name: Lightweight RAG Hardening
overview: Improve Deepdoc so casual turns do not enter the expensive document pipeline, deep document search remains the core path, context windows are budgeted before each LLM call, repeated document work can be reused within a chat session, and the CLI shows token-to-cost feedback as the flow runs.
todos:
  - id: intent-router
    content: Design zero-call intent routing for obvious non-document chat while preserving terse document questions.
    status: completed
  - id: token-budget
    content: Add lightweight token budget utilities and apply them before router, synthesis, and evaluation prompts.
    status: completed
  - id: navigation-cost
    content: Reduce navigation LLM calls and cap selected chunk expansion without weakening deep document search.
    status: completed
  - id: adaptive-eval
    content: Make evaluation optional or adaptive instead of mandatory for every query.
    status: completed
  - id: cost-cli
    content: Emit token/cost metrics and render per-query plus session totals in the CLI.
    status: completed
  - id: session-evidence-cache
    content: Add an in-memory session evidence cache that reuses retrieved chunks, citations, and selected paths for related follow-up questions.
    status: completed
  - id: tests
    content: Plan focused tests for small talk bypass, document query path, budget trimming, session evidence reuse, and cost metrics.
    status: completed
isProject: false
---

# Lightweight RAG Hardening Plan

## Recommendation
Use an adaptive pipeline: start with zero-call deterministic routing for obvious non-document turns, then run a budgeted deep-document search for document questions, reuse previously discovered evidence within the active chat session, and make expensive evaluation steps optional or conditional.

Pros and cons:
- Fast by default with eval optional: lowest cost and simplest UX, but weaker confidence signals unless the user opts in.
- Quality by default with strict budgets: preserves current scoring behavior, but still spends 3 extra evaluator calls per query and can feel heavy for routine questions.
- Adaptive with session evidence memory: best fit for an extremely lightweight system because it avoids obvious wasted work, keeps deep document search for real questions, reuses prior drill-down work for follow-ups, and escalates only when retrieval or answer confidence is uncertain. The tradeoff is a bit more control-flow complexity and careful cache-hit gating.

## Current System Map

```mermaid
flowchart TD
    UserTurn["User turn"] --> ChatHandler["ChatHandler._process_query"]
    ChatHandler --> StreamAPI["POST /invoke/stream"]
    StreamAPI --> RunSample["run_sample"]
    RunSample --> DocumentProcessor["DocumentProcessor.process"]
    DocumentProcessor --> CoarseChunks["20 coarse chunks"]
    CoarseChunks --> Navigator["navigate_document"]
    Navigator --> Router["route_to_chunks"]
    Router --> LeafParagraphs["retrieved paragraphs"]
    LeafParagraphs --> Synthesizer["generate_answer"]
    Synthesizer --> Evaluators["evaluate_*"]
    Evaluators --> CLI["render_stream_event"]
```

Relevant files:
- [cli/chat_handler.py](cli/chat_handler.py): every non-command chat line currently posts to the full RAG stream.
- [src/api.py](src/api.py): validates only non-empty questions before forwarding to `run_sample_events`.
- [src/agentic_rag/main.py](src/agentic_rag/main.py): always runs document processing, navigation, synthesis, and all three evaluators.
- [src/agentic_rag/agents/router.py](src/agentic_rag/agents/router.py): performs two LLM calls per depth and repeats chunk previews.
- [src/agentic_rag/agents/navigator.py](src/agentic_rag/agents/navigator.py): expands selected chunks into 10 child chunks each.
- [src/agentic_rag/agents/synthesizer.py](src/agentic_rag/agents/synthesizer.py): sends all retrieved paragraph text unbounded into synthesis.
- [src/agentic_rag/llm.py](src/agentic_rag/llm.py): has token estimation but no context-budget enforcement.
- [cli/agent_stream.py](cli/agent_stream.py): renders events but does not currently show cost totals.
- Potential new module [src/agentic_rag/session_evidence_cache.py](src/agentic_rag/session_evidence_cache.py): in-memory, per-chat evidence reuse for related follow-up questions.

## Plan

1. Add a tiny zero-call turn classifier before RAG invocation.
   - Put shared routing logic in a small module such as [src/agentic_rag/query_intent.py](src/agentic_rag/query_intent.py), or keep it CLI/API-local if you want minimal surface area.
   - Detect only high-confidence small talk and app/meta-help patterns: `hi`, `hello`, `thanks`, `what can you do`, `help`, etc.
   - Return deterministic assistant replies for those turns without document prep, navigation, synthesis, or evaluation.
   - Do not classify terse but plausible document questions like `page 7?`, `deadline?`, `opposition period?`, or `what does section 2 say?` as small talk.

2. Keep deep document search as the primary path, but make it budget-aware.
   - Add per-stage budgets for router previews, scratchpad, synthesis context, and evaluator context.
   - Use `llm.count_tokens` from [src/agentic_rag/llm.py](src/agentic_rag/llm.py) as the lightweight estimator.
   - Trim by evidence priority, not arbitrary order: selected chunk path, display id, excerpt length, then paragraph count.
   - Emit budget events so the CLI can show when context was reduced before a model call.

3. Make navigation cheaper without flattening quality.
   - Combine router reasoning and selection into one JSON-producing call per depth instead of two calls.
   - Cap selected chunks per depth, for example top 3 to 5.
   - Cap child expansion per selected chunk and chunk size; the current `split_text_into_chunks(..., num_chunks=10)` can create many large leaves.
   - If depth 0 selects nothing, return a short “not found in document” answer immediately instead of synthesizing from all current chunks.

4. Bound synthesis, which is the context-length failure point.
   - Before `generate_answer`, enforce a synthesis token budget over retrieved paragraphs.
   - Prefer fewer complete paragraphs over many huge paragraphs.
   - Add a fallback answer when no relevant paragraphs survive retrieval: clearly state that the document search did not find supporting evidence.

5. Make evaluation adaptive.
   - Default CLI mode should run retrieval + synthesis, then show citations and cost.
   - Add an opt-in flag such as `--evaluate` or an adaptive setting that runs evaluators only when requested, when no citations are produced, or when retrieval confidence is low.
   - This removes up to three routine LLM calls from most successful queries.

6. Show token-to-cost translations in the CLI.
   - Reuse [src/agentic_rag/config.py](src/agentic_rag/config.py) `pricing_config` to compute cost per call and total session/query cost.
   - Include per-step metrics in emitted events from `run_sample` or add a final `metrics` event.
   - Render compact output in [cli/agent_stream.py](cli/agent_stream.py), for example: `Tokens: 12,430 in / 620 out | Est. cost: $0.0022`.
   - Track a chat-session running total in [cli/chat_handler.py](cli/chat_handler.py) if the API emits per-query totals.

7. Add an in-memory session evidence cache for follow-up reuse.
   - Scope it to the active chat session and active document; do not persist vectors as the first implementation.
   - Store previously retrieved paragraphs, citation IDs, selected chunk paths, short evidence summaries, and optionally lightweight embeddings for those evidence snippets.
   - On each new document question, search cached evidence first. Exact repeats may reuse the prior answer; related follow-ups should reuse cached evidence for synthesis or warm-start navigation.
   - If cached evidence is weak, stale, or from a different document/settings combination, fall back to normal deep navigation.
   - Emit cache events such as `cache hit`, `cache warm start`, `cache miss`, and `cache bypassed` so cost savings are visible.

8. Add focused tests around the risky branches.
   - Unit tests for intent classification: obvious small talk, app-help, ambiguous short questions, document-looking queries.
   - Unit tests for token-budget trimming to ensure it respects max budget and keeps stable paragraph IDs.
   - Unit tests for session evidence cache matching: exact repeat, related follow-up, unrelated query, and document switch.
   - A smoke test that `hi` produces no document/navigation/synthesis events.
   - A smoke test that a real document question still reaches navigation and synthesis.

## Design Guardrails

The classifier should be conservative. Its job is not to understand every intent; it should only intercept obvious non-document turns. Ambiguous turns should go to the document pipeline so quality does not regress.

The context-length fix should happen before every LLM call, not only after an API error. Once a 400 context error occurs, the user has already paid latency and lost the turn.

The lightweight target still argues against a persistent vector DB or full-document semantic index as the first move. A small in-memory evidence cache is acceptable because it only reuses work already done in the active chat session: retrieved chunks, selected paths, citations, and summaries. Build embeddings only for discovered evidence first; consider full-document session indexing only after real usage shows repeated follow-up queries justify the upfront embedding cost.