# How DeepDoc Retrieves, Drills Down, and Answers Questions

This document explains the DeepDoc question-answering flow for a junior developer.

DeepDoc is an **agentic RAG** system for PDF documents. RAG means **retrieval augmented generation**: before the LLM answers, the system first retrieves document evidence, then asks the LLM to answer using only that evidence.

In this project, retrieval does **not** use a vector database. Instead, DeepDoc uses a recursive LLM-guided drill-down:

```text
User question + PDF
  -> load and split the PDF into large chunks
  -> ask a router LLM which chunks look relevant
  -> split selected chunks into smaller chunks
  -> ask the router again
  -> treat the final smaller chunks as evidence paragraphs
  -> ask a synthesis LLM to answer using only those paragraphs
  -> return the answer, citations, optional evaluation, and metrics
```

The main architecture reference is `docs/architecture/deepdoc-system-architecture.md`. The main runtime code is in `src/agentic_rag/main.py`.

---

## 1. The Big Picture

DeepDoc has five main jobs:

1. **Accept the question** from the API, CLI, or direct Python call.
2. **Prepare the PDF** by downloading or copying it locally, extracting text, and splitting it into chunks.
3. **Retrieve relevant evidence** by recursively routing through chunks.
4. **Generate the final answer** using only the retrieved paragraphs.
5. **Return results** with citations, metrics, optional quality evaluation, and streaming events.

The easiest mental model is:

```text
Question
  -> Intent check
  -> Cache check
  -> PDF processing
  -> Navigation / drill-down
  -> Answer synthesis
  -> Optional evaluation
  -> API or stream response
```

---

## 2. Main Files to Know

These are the most important files for understanding the system:

| File | What It Does |
| --- | --- |
| `src/api.py` | FastAPI HTTP API. Defines `/invoke`, `/invoke/stream`, `/upload`, and `/health`. |
| `src/agentic_rag/main.py` | Main pipeline orchestrator. The `run_sample` function controls the full RAG flow. |
| `src/agentic_rag/retriever/document_processor.py` | Downloads or copies PDFs, extracts text, chunks the document, and caches processed chunks. |
| `src/agentic_rag/agents/navigator.py` | Runs the recursive drill-down through document chunks. |
| `src/agentic_rag/agents/router.py` | Uses an LLM to choose which chunks are relevant at each drill-down depth. |
| `src/agentic_rag/agents/synthesizer.py` | Uses an LLM to produce the final cited answer from retrieved paragraphs. |
| `src/agentic_rag/agents/evaluator.py` | Optionally evaluates answer faithfulness, answer relevance, and retrieval relevance. |
| `src/agentic_rag/evidence_cache.py` | Stores and reuses retrieved evidence and answers for repeated or similar questions. |
| `src/agentic_rag/token_budget.py` | Controls how much text can be sent to the LLM at each step. |

---

## 3. How a User Question Enters the System

The usual HTTP path starts in `src/api.py`.

A client calls:

```text
POST /invoke
```

or:

```text
POST /invoke/stream
```

The request body looks like this:

```json
{
  "question": "What does the document say about filing deadlines?",
  "pdf_path": "data/uploads/example.pdf",
  "max_pages": 500,
  "depth": 2,
  "evaluate": false,
  "session_id": "session-1"
}
```

Important request fields:

| Field | Meaning |
| --- | --- |
| `question` | The user's question. Required. |
| `url` | Optional remote PDF URL. |
| `pdf_path` | Optional local PDF path, often returned from `/upload`. |
| `max_pages` | Maximum PDF pages to process. |
| `depth` | How many drill-down rounds to run. Default is usually `2`. |
| `evaluate` | Whether to run optional quality checks after answering. |
| `session_id` | Passed into cache records, but the current evidence cache is primarily document/question/settings based. |

Before running the full RAG pipeline, the API calls `classify_turn`.

That intent check handles simple local messages like:

```text
hi
help
what can you do?
```

If the question is just small talk or help, the API returns a local answer without loading a PDF or calling the LLM pipeline.

If the question needs document evidence, the API calls:

```text
run_sample(...)
```

That function lives in `src/agentic_rag/main.py` and is the center of the system.

---

## 4. The Orchestrator: `run_sample`

`run_sample` is responsible for the complete document question-answering run.

Its high-level flow is:

```text
run_sample
  -> require a PDF URL or local PDF path
  -> create a document ID
  -> build document and settings fingerprints
  -> check evidence cache
  -> process the PDF if cache cannot answer
  -> navigate through document chunks
  -> synthesize final answer
  -> store evidence in cache
  -> optionally evaluate quality
  -> summarize metrics
  -> return structured result
```

The first important rule is that document RAG requires a document source.

If neither `url` nor `local_pdf` is provided, `run_sample` raises:

```text
Provide a PDF URL, a local PDF path, or upload a PDF before asking questions.
```

That means DeepDoc cannot answer real document questions from memory. It needs a PDF source.

---

## 5. Document IDs and Fingerprints

DeepDoc creates a stable document ID from the PDF source:

```text
doc_<first 12 chars of SHA1 hash>
```

For example:

```text
doc_eddab98b4e83
```

This ID is used for local artifacts such as:

```text
data/raw/{doc_id}.pdf
data/processed/{doc_id}_chunks.json
data/cache/{doc_id}_evidence.json
```

The cache also uses fingerprints.

A **document fingerprint** describes the document source:

- For a local PDF, it includes the resolved path, file size, and modified time when available.
- For a URL, it includes the URL and metadata for the cached raw PDF when available.

A **settings fingerprint** describes retrieval settings:

- `max_pages`
- `max_depth`
- number of top-level chunks
- maximum selected chunks per depth
- maximum children per selected chunk

These fingerprints prevent unsafe cache reuse. If the document changes or the retrieval settings change, old cache entries become stale.

---

## 6. Evidence Cache: When DeepDoc Can Skip Work

Before loading and navigating the PDF, `run_sample` checks `evidence_cache`.

The cache lives on disk under:

```text
data/cache/{doc_id}_evidence.json
```

There are four important cache outcomes:

| Cache Status | Meaning | What Happens |
| --- | --- | --- |
| `miss` | No usable cache file or no entries. | Process document and run full drill-down. |
| `stale` | Cache exists, but schema, document fingerprint, or settings fingerprint changed. | Ignore old cache and run full drill-down. |
| `hit` | Same normalized question was asked before. | Reuse previous paragraphs, answer, and citations. |
| `warm_start` | A related question is similar enough to a previous one. | Reuse previous paragraphs, but generate a new answer. |

Exact cache hit:

```text
same document + same settings + same normalized question
  -> reuse previous answer directly
```

Related warm start:

```text
same document + same settings + similar question terms
  -> reuse previous retrieved paragraphs
  -> call the synthesizer again for the new question
```

The related-question threshold is `0.65`, based on overlapping important terms after removing stopwords.

This means cache can save time, but it is still conservative:

- If the document changed, cache is stale.
- If settings changed, cache is stale.
- If the related question is not similar enough, DeepDoc falls back to full retrieval.
- Empty paragraph results are not stored.

---

## 7. PDF Processing and First-Level Retrieval Chunks

If cache cannot answer the request, DeepDoc processes the PDF with `DocumentProcessor`.

This happens in `src/agentic_rag/retriever/document_processor.py`.

The processing flow is:

```text
DocumentProcessor
  -> create data/raw and data/processed directories
  -> check if processed chunk JSON already exists
  -> if yes, load chunks from JSON
  -> if no, make the PDF available locally
  -> load PDF pages with PyPDFLoader
  -> limit pages using max_pages
  -> concatenate page text
  -> split text into sentence-aware chunks
  -> cache chunks as JSON
```

There are two PDF source paths:

1. **Local PDF path**

   If `pdf_path` is provided, DeepDoc copies that file into:

   ```text
   data/raw/{doc_id}.pdf
   ```

2. **Remote PDF URL**

   If `url` is provided, DeepDoc downloads it into:

   ```text
   data/raw/{doc_id}.pdf
   ```

After the PDF is local, `PyPDFLoader` extracts pages. DeepDoc then applies the `max_pages` limit before chunking.

The top-level chunking strategy is simple:

```text
all extracted page text
  -> split into sentences
  -> divide sentences into about 20 large chunks
```

In code, `NUM_CHUNKS = 20`.

These top-level chunks are large sections of the document. They are not final answer citations yet. They are the starting points for the drill-down process.

---

## 8. What "Drill Down" Means in DeepDoc

DeepDoc does not immediately ask the final answer model to read the whole PDF.

Instead, it drills down recursively.

At each depth:

1. The router LLM reviews the current chunks.
2. It selects the chunks most likely to contain evidence.
3. DeepDoc splits those selected chunks into smaller child chunks.
4. The next depth repeats the same process on the smaller chunks.

With the default depth of `2`, the flow looks like this:

```text
Depth 0
  Input: about 20 large document chunks
  Router selects: up to 4 relevant chunks
  System splits each selected chunk into up to 6 child chunks

Depth 1
  Input: smaller child chunks from selected parents
  Router selects: up to 4 relevant child chunks
  System splits each selected child into smaller evidence paragraphs

Final
  The last generated child chunks become retrieved paragraphs
```

The important constants are:

| Constant | Value | Meaning |
| --- | --- | --- |
| `NUM_CHUNKS` | `20` | Initial number of large document chunks. |
| `MAX_SELECTED_PER_DEPTH` | `4` | Router can select at most 4 chunks per depth. |
| `MAX_CHILDREN_PER_CHUNK` | `6` | Each selected chunk is split into at most 6 child chunks. |

This drill-down is handled by:

```text
src/agentic_rag/agents/navigator.py
```

The router decision is handled by:

```text
src/agentic_rag/agents/router.py
```

---

## 9. Router Agent: How Chunks Are Selected

At each drill-down depth, `navigate_document` calls `route_to_chunks`.

The router receives:

- the user question
- the current chunks
- a scratchpad containing previous routing reasoning
- the current depth
- a maximum number of chunks it can select

The router prompt asks the LLM:

```text
Review the following text chunks and select only the chunks most likely to contain evidence for the answer.
Return at most {max_selected} chunk IDs.
If no chunk is relevant, return an empty list.
```

The router must respond as JSON:

```json
{
  "reasoning": "brief reasoning",
  "selected_chunk_ids": [1, 5]
}
```

Then DeepDoc:

1. Parses the JSON.
2. Converts selected IDs to integers.
3. Keeps only the first `max_selected` IDs.
4. Records LLM metrics for that routing call.
5. Emits streaming events for reasoning and selected IDs.

If the router returns no selected IDs, navigation stops and no paragraphs are returned.

That usually leads to this final answer:

```text
I could not find relevant information to answer the question.
```

---

## 10. Scratchpad: Memory During Drill-Down

The scratchpad is a short running record of router reasoning.

After each routing step, DeepDoc appends something like:

```text
[Depth 0 Reasoning]: The deadline section appears in chunks 3 and 7.
```

At the next depth, the router receives that reasoning so it understands why previous chunks were selected.

This is not long-term memory. It only exists during one navigation run, then a shortened version may be stored in the evidence cache.

The scratchpad helps the router stay consistent across drill-down levels.

---

## 11. Citation Lineage and `display_id`

Chunk IDs are reassigned during drill-down.

That means raw local IDs like `0`, `1`, and `2` are not stable enough for final citations.

DeepDoc solves this with `display_id`.

`display_id` records the path through the drill-down tree.

Example:

```text
3.1.0
```

This means:

```text
top-level chunk 3
  -> child chunk 1
  -> child chunk 0
```

The final evidence paragraphs receive `display_id` values. The synthesizer is expected to cite those IDs.

This is why final citations look like:

```text
(ID: 3.1.0)
```

Instead of:

```text
(ID: 0)
```

The `display_id` matters because it preserves where the evidence came from, even though internal chunk IDs are reused at each depth.

---

## 12. Token Budgets: Why Text Gets Trimmed

LLMs have context limits. DeepDoc cannot always send every full chunk or every full paragraph.

`src/agentic_rag/token_budget.py` controls text limits for:

- router chunk previews
- router scratchpad
- synthesis paragraph context
- evaluator context

Before sending chunks to the router, DeepDoc builds trimmed previews.

Before sending paragraphs to the synthesizer, DeepDoc builds a paragraph context that fits inside the synthesis budget.

If text is trimmed or skipped, DeepDoc can emit `budget` events during streaming.

This is important for debugging because a bad answer might happen because:

- the router selected the wrong chunk
- the right chunk was selected but trimmed too aggressively
- too many paragraphs competed for the synthesis context budget
- no paragraphs fit into the final prompt

---

## 13. Final Answer Synthesis

After navigation finishes, DeepDoc has a list of retrieved paragraphs.

Then `run_sample` calls:

```text
generate_answer(question, paragraphs, ...)
```

This function lives in:

```text
src/agentic_rag/agents/synthesizer.py
```

The synthesizer receives:

- the original user question
- the retrieved paragraphs
- paragraph IDs for citation

The synthesizer system prompt tells the LLM:

```text
Answer based only on the provided paragraphs.
Cite every statement using paragraph IDs.
Do not use external knowledge.
Return JSON with answer and citations.
```

The expected output shape is:

```json
{
  "answer": "The document says ... (ID: 3.1.0)",
  "citations": ["3.1.0"]
}
```

DeepDoc parses that JSON and normalizes citations into sorted unique strings.

If there are no retrieved paragraphs, the synthesizer does not call the LLM. It returns:

```json
{
  "answer": "I could not find relevant information to answer the question.",
  "citations": []
}
```

If no paragraphs fit into the synthesis context budget, it returns:

```json
{
  "answer": "I could not fit relevant document evidence into the model context budget.",
  "citations": []
}
```

---

## 14. Optional Evaluation

If `evaluate` is `false`, DeepDoc skips evaluation.

The response summary will show:

```text
faithfulness_check: SKIPPED
answer_relevance_score: 0.0
retrieval_relevance_score: 0.0
```

If `evaluate` is `true`, DeepDoc runs three evaluator checks:

| Evaluation | What It Checks |
| --- | --- |
| Faithfulness | Does the answer match the cited paragraphs? |
| Answer relevance | Does the answer respond to the question? |
| Retrieval relevance | Were the retrieved paragraphs relevant to the question? |

Faithfulness is citation-aware. It tries to match answer citations against paragraph `display_id` values.

If the answer cites IDs that do not exist in the retrieved paragraphs, faithfulness can fail.

---

## 15. What the API Returns

For regular `/invoke`, the API returns a compact JSON response:

```json
{
  "question": "What does the document say about filing deadlines?",
  "answer": "The document says ... (ID: 3.1.0)",
  "citations": ["3.1.0"],
  "faithfulness": "SKIPPED",
  "answer_relevance": 0.0,
  "retrieval_relevance": 0.0,
  "metrics": {
    "prompt_tokens": 1234,
    "completion_tokens": 200,
    "total_tokens": 1434,
    "estimated_cost_usd": 0.001
  }
}
```

Internally, `run_sample` returns more detail:

- `navigation_result`
- `final_answer_result`
- `faithfulness_result`
- `answer_relevance_result`
- `retrieval_relevance_result`
- `metrics`
- `metrics_summary`
- `summary`

The API flattens this into the client-facing response.

---

## 16. Streaming Response Flow

`POST /invoke/stream` uses the same pipeline, but returns progress events as newline-delimited JSON.

The streaming path is:

```text
/invoke/stream
  -> run_sample_events
  -> background thread runs run_sample
  -> events are placed into a queue
  -> API yields one JSON object per line
```

Common event types:

| Event Type | Meaning |
| --- | --- |
| `cache` | Cache hit, miss, stale, fallback, or warm start. |
| `step` | A major stage started, is running, or completed. |
| `document` | Document chunks are ready. |
| `navigation_depth` | Drill-down depth started, selected, expanded, or stopped. |
| `navigation_reasoning` | Router reasoning from the LLM. |
| `navigation_selection` | Chunk IDs selected by the router. |
| `budget` | Text was trimmed or skipped due to token limits. |
| `answer` | Final answer and citations. |
| `evaluation` | Evaluation result or skipped message. |
| `metrics` | Token and cost summary. |
| `summary` | Final quality summary. |
| `error` | Pipeline failed. |
| `done` | Pipeline completed successfully. |

Streaming does not change retrieval behavior. It only changes how progress is delivered to the client.

---

## 17. Full Happy Path Example

Here is the complete happy path for a new question with no usable cache.

```text
1. User uploads or provides a PDF.

2. User asks:
   "What are the requirements for filing a motion?"

3. API receives POST /invoke or POST /invoke/stream.

4. API validates that the question is not empty.

5. API calls classify_turn.
   The question is document-related, so it does not return a local reply.

6. API calls run_sample.

7. run_sample requires url or pdf_path.
   If neither exists, the request fails.

8. run_sample creates doc_id from the PDF source.

9. run_sample builds document and settings fingerprints.

10. run_sample checks data/cache/{doc_id}_evidence.json.
    There is no usable cache, so it continues.

11. DocumentProcessor loads cached chunks from data/processed if available.
    If not available, it copies/downloads the PDF, extracts page text, and creates chunks.

12. The PDF text becomes about 20 top-level chunks.

13. navigate_document starts depth 0.

14. route_to_chunks asks the router LLM which top-level chunks are relevant.

15. Router selects up to 4 chunk IDs.

16. navigate_document splits selected chunks into up to 6 child chunks each.

17. navigate_document starts depth 1.

18. route_to_chunks asks the router LLM which child chunks are relevant.

19. Router selects up to 4 child chunk IDs.

20. navigate_document splits selected child chunks again.

21. The final child chunks become retrieved paragraphs.

22. Each final paragraph receives a display_id such as 3.1.0.

23. generate_answer sends the question and retrieved paragraphs to the synthesis LLM.

24. The synthesis LLM returns JSON with answer and citations.

25. run_sample stores paragraphs, answer, citations, selected paths, and scratchpad summary in evidence cache.

26. If evaluate is true, evaluator agents score faithfulness and relevance.

27. Metrics are summarized.

28. API returns the final answer, citations, quality fields, and metrics.
```

---

## 18. Why This Is Called Agentic RAG

Traditional RAG often looks like this:

```text
question
  -> embedding search
  -> top matching chunks
  -> answer
```

DeepDoc is different:

```text
question
  -> LLM router decides where to look
  -> selected chunks are split smaller
  -> LLM router decides again
  -> final evidence is synthesized into an answer
```

It is "agentic" because an LLM is making step-by-step retrieval decisions instead of relying only on embedding similarity.

The router acts like a document analyst:

- It reads previews.
- It reasons about relevance.
- It chooses where to look next.
- It keeps a scratchpad of why it chose those areas.

The synthesizer acts like a cautious answer writer:

- It receives only the retrieved evidence.
- It must cite source paragraph IDs.
- It must avoid external knowledge.

---

## 19. Important Limitations

DeepDoc is useful, but a junior developer should know its limits.

1. **No vector database**

   Retrieval depends on the router LLM choosing the right chunks from previews.

2. **Router misses are serious**

   If the router does not select the chunk containing the answer, the synthesizer may never see the correct evidence.

3. **Chunk IDs are reused internally**

   Always use final `display_id` values for citations, not temporary chunk IDs.

4. **Token budgets can hide evidence**

   Even if a chunk is selected, text can be trimmed before the LLM sees it.

5. **Streaming does not cancel work**

   The stream runs `run_sample` in a background thread. If the client disconnects, the current implementation does not fully cancel ongoing PDF or LLM work.

6. **PDF artifacts are local files**

   Raw PDFs, processed chunks, uploads, logs, and cache entries live under `data`.

7. **Remote URL fetching is not production-hardened**

   Before public deployment, URL validation, file limits, authentication, and cleanup policies should be added.

---

## 20. The Most Important Thing to Remember

DeepDoc answers questions in two separate phases:

```text
Retrieval phase:
  Find the most relevant document paragraphs through recursive drill-down.

Generation phase:
  Generate a cited answer using only those retrieved paragraphs.
```

If the answer is wrong, debug in this order:

1. Did the PDF load and chunk correctly?
2. Did the evidence cache reuse old evidence?
3. Did the router select the right top-level chunks?
4. Did the router select the right child chunks?
5. Did the final paragraphs include the actual answer?
6. Did token budgets trim away important text?
7. Did the synthesizer cite real `display_id` values?
8. If evaluation ran, did faithfulness fail because citations did not match retrieved paragraphs?

That debugging order follows the real system flow from user question to final response.
