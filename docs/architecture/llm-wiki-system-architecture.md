# LLM Wiki System Architecture

## Purpose

This document converts the transcript idea of an “LLM Wiki” into a detailed system architecture that junior developers and coding agents can read, understand, and implement.

The core idea is simple:

> Instead of asking an LLM to rediscover knowledge from raw files every time, the LLM maintains a persistent, interlinked Markdown wiki. Raw sources remain immutable. The wiki becomes the accumulated understanding layer. The schema file tells the agent how to structure, update, lint, and grow the knowledge base.

This architecture is designed for local-first use with tools like Obsidian, Cursor, Claude Code, OpenCode, Aider, or any coding agent that can read and write files.

---

# 1. System Goal

Build a local knowledge system where an LLM agent can:

1. Ingest raw sources.
2. Extract concepts, entities, claims, data points, and open questions.
3. Write structured Markdown pages.
4. Cross-link related pages using Obsidian-style links.
5. Maintain an index and changelog.
6. Detect contradictions and stale claims.
7. Answer questions using the maintained wiki.
8. File useful answers back into the wiki so knowledge compounds over time.

---

# 2. Mental Model

Think of the system like this:

| Concept         | Analogy                               |
| --------------- | ------------------------------------- |
| Raw sources     | The source material / evidence vault  |
| Wiki            | The compiled knowledge base           |
| Obsidian        | The IDE for browsing knowledge        |
| LLM agent       | The programmer / knowledge maintainer |
| Schema file     | The style guide and operating manual  |
| Lint workflow   | Maintenance and QA pass               |
| Query workflow  | Research assistant mode               |
| Ingest workflow | ETL pipeline for knowledge            |

The LLM should not merely answer questions. It should act like a knowledge-base engineer.

---

# 3. Main Architectural Principle

## Traditional RAG

Traditional RAG works like this:

```text
User question → retrieve chunks → generate answer
```

The problem is that knowledge does not accumulate unless there is an external memory or database. Every query may require rediscovering relationships from scratch.

## LLM Wiki Pattern

The LLM Wiki pattern works like this:

```text
Raw sources → agent-maintained wiki → user questions → answers → optional wiki updates
```

Knowledge is processed before query time. The wiki becomes the persistent intermediate layer between the user and the raw sources.

---

# 4. High-Level Architecture

```text
┌────────────────────────────┐
│        Human User           │
│ - chooses sources           │
│ - asks questions            │
│ - approves major changes    │
└─────────────┬──────────────┘
              │
              ▼
┌────────────────────────────┐
│        LLM Agent            │
│ - reads raw sources         │
│ - writes wiki pages         │
│ - updates cross-links       │
│ - flags contradictions      │
│ - answers questions         │
└─────────────┬──────────────┘
              │
              ▼
┌────────────────────────────┐
│      Local File System      │
│                            │
│  /raw                       │
│  /wiki                      │
│  /schema                    │
│  /logs                      │
│  /exports                   │
└─────────────┬──────────────┘
              │
              ▼
┌────────────────────────────┐
│       Viewer / Editor       │
│ - Obsidian                  │
│ - VS Code / Cursor          │
│ - CLI                       │
│ - custom web app later      │
└────────────────────────────┘
```

---

# 5. Three-Layer System

## Layer 1: Raw Sources

Raw sources are immutable files. The LLM can read them but should not edit them.

Examples:

```text
/raw/articles/
/raw/papers/
/raw/transcripts/
/raw/tweets/
/raw/videos/
/raw/images/
/raw/datasets/
/raw/manuals/
/raw/customer-calls/
/raw/meeting-notes/
```

Rules:

1. Never modify raw sources.
2. Preserve original filenames when possible.
3. Add metadata only in a separate sidecar file if needed.
4. Treat raw sources as the source of truth.
5. Every wiki claim should trace back to one or more sources where possible.

---

## Layer 2: Wiki

The wiki is a directory of Markdown files owned by the LLM agent.

The wiki contains:

```text
/wiki/index.md
/wiki/concepts/
/wiki/entities/
/wiki/sources/
/wiki/synthesis/
/wiki/comparisons/
/wiki/questions/
/wiki/contradictions/
/wiki/glossary/
/wiki/maps/
/wiki/logs/
```

The wiki is where knowledge compounds.

The LLM creates and maintains:

1. Source summaries.
2. Concept pages.
3. Entity pages.
4. Synthesis pages.
5. Comparison pages.
6. Open question pages.
7. Contradiction reports.
8. Index pages.
9. Changelogs.

---

## Layer 3: Schema and Workflows

The schema tells the LLM how to operate.

Example files:

```text
/schema/LLM_WIKI.md
/schema/page_templates/source_summary.md
/schema/page_templates/concept.md
/schema/page_templates/entity.md
/schema/page_templates/synthesis.md
/schema/workflows/ingest.md
/schema/workflows/query.md
/schema/workflows/lint.md
/schema/workflows/backfill.md
/schema/workflows/refactor.md
```

This layer defines:

1. Page types.
2. Naming conventions.
3. Metadata conventions.
4. Link conventions.
5. Agent workflows.
6. Update rules.
7. Quality checks.
8. Contradiction handling.
9. Logging requirements.

---

# 6. Recommended Project Structure

```text
llm-wiki/
├── README.md
├── CLAUDE.md
├── AGENTS.md
├── .gitignore
├── raw/
│   ├── articles/
│   ├── papers/
│   ├── transcripts/
│   ├── images/
│   ├── datasets/
│   └── _inbox/
│
├── wiki/
│   ├── index.md
│   ├── concepts/
│   ├── entities/
│   ├── sources/
│   ├── synthesis/
│   ├── comparisons/
│   ├── questions/
│   ├── contradictions/
│   ├── glossary/
│   ├── maps/
│   └── logs/
│
├── schema/
│   ├── LLM_WIKI.md
│   ├── naming.md
│   ├── link_rules.md
│   ├── citation_rules.md
│   ├── quality_rules.md
│   ├── page_templates/
│   │   ├── source_summary.md
│   │   ├── concept.md
│   │   ├── entity.md
│   │   ├── synthesis.md
│   │   ├── comparison.md
│   │   ├── contradiction.md
│   │   └── question.md
│   └── workflows/
│       ├── ingest.md
│       ├── query.md
│       ├── lint.md
│       ├── backfill.md
│       └── refactor.md
│
├── scripts/
│   ├── ingest_source.py
│   ├── validate_links.py
│   ├── find_orphans.py
│   ├── build_index.py
│   ├── export_graph.py
│   └── check_frontmatter.py
│
├── exports/
│   ├── slides/
│   ├── reports/
│   └── diagrams/
│
└── logs/
    ├── ingest.log.md
    ├── lint.log.md
    └── agent_decisions.log.md
```

---

# 7. Core File Responsibilities

## `CLAUDE.md` or `AGENTS.md`

This is the main instruction file for coding agents.

It should answer:

1. What is this project?
2. What can the agent edit?
3. What must the agent never edit?
4. How should sources be ingested?
5. How should wiki pages be structured?
6. How should contradictions be handled?
7. How should the index be updated?
8. How should logs be written?

Use `CLAUDE.md` when working with Claude Code.
Use `AGENTS.md` when working with broader coding-agent tooling.
Use both if you want compatibility.

---

## `/raw`

Stores source material.

Rules:

```text
- Agent may read.
- Agent must not modify.
- Agent must not delete.
- Agent must not rename without explicit user approval.
```

---

## `/wiki`

Stores agent-authored knowledge.

Rules:

```text
- Agent may create pages.
- Agent may update pages.
- Agent may cross-link pages.
- Agent may refactor pages if links and index are updated.
- Agent must log substantial changes.
```

---

## `/schema`

Stores operating rules.

Rules:

```text
- Agent may suggest schema changes.
- Agent should not rewrite schema heavily unless asked.
- Schema changes should be logged.
- Schema should become more specific over time.
```

---

## `/logs`

Stores system-level logs.

Rules:

```text
- Every ingest operation should append a log entry.
- Every lint operation should append a log entry.
- Every major refactor should append a log entry.
```

---

# 8. Page Types

## 8.1 Source Summary Page

Purpose: summarize one raw source.

Location:

```text
/wiki/sources/{source-slug}.md
```

Template:

```markdown
---
type: source_summary
title: "Source Title"
source_path: "raw/transcripts/example.txt"
created: YYYY-MM-DD
updated: YYYY-MM-DD
status: processed
tags:
  - source
  - transcript
related_concepts:
  - "[[concept-name]]"
related_entities:
  - "[[entity-name]]"
confidence: medium
---

# Source Title

## One-Sentence Summary

Write a concise summary.

## Key Ideas

- Idea 1
- Idea 2
- Idea 3

## Extracted Claims

| Claim | Evidence Location | Confidence | Notes |
|---|---|---|---|
| Claim text | Source section or quote reference | high/medium/low | Notes |

## Concepts Mentioned

- [[concept-1]]
- [[concept-2]]

## Entities Mentioned

- [[entity-1]]
- [[entity-2]]

## Contradictions or Tensions

- None found.

## Open Questions

- Question 1
- Question 2

## Links Created or Updated

- [[concept-1]]
- [[entity-1]]
```

---

## 8.2 Concept Page

Purpose: explain a reusable idea.

Location:

```text
/wiki/concepts/{concept-slug}.md
```

Template:

```markdown
---
type: concept
title: "Concept Name"
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags:
  - concept
related_sources:
  - "[[source-summary]]"
related_concepts:
  - "[[related-concept]]"
status: active
confidence: medium
---

# Concept Name

## Definition

Explain the concept clearly.

## Why It Matters

Explain why this concept is important.

## How It Works

Describe the mechanism or process.

## Examples

- Example 1
- Example 2

## Related Concepts

- [[related-concept-1]]
- [[related-concept-2]]

## Source Evidence

- [[source-summary-1]]
- [[source-summary-2]]

## Known Contradictions or Nuances

- Note any disagreement, uncertainty, or domain-specific nuance.

## Open Questions

- Question 1
```

---

## 8.3 Entity Page

Purpose: document a person, company, product, tool, paper, framework, or project.

Location:

```text
/wiki/entities/{entity-slug}.md
```

Template:

```markdown
---
type: entity
title: "Entity Name"
entity_type: person | company | product | tool | paper | project | dataset
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags:
  - entity
related_sources:
  - "[[source-summary]]"
related_concepts:
  - "[[concept-name]]"
status: active
confidence: medium
---

# Entity Name

## What It Is

Describe the entity.

## Role in This Knowledge Base

Explain why this entity matters.

## Key Facts

- Fact 1
- Fact 2

## Related Concepts

- [[concept-1]]
- [[concept-2]]

## Source Evidence

- [[source-summary-1]]

## Open Questions

- Question 1
```

---

## 8.4 Synthesis Page

Purpose: combine multiple concepts and sources into a higher-level understanding.

Location:

```text
/wiki/synthesis/{topic-slug}.md
```

Template:

```markdown
---
type: synthesis
title: "Synthesis Topic"
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags:
  - synthesis
related_sources:
  - "[[source-summary-1]]"
related_concepts:
  - "[[concept-1]]"
status: active
confidence: medium
---

# Synthesis Topic

## Main Thesis

State the synthesized conclusion.

## Supporting Evidence

- Evidence 1 from [[source-summary-1]]
- Evidence 2 from [[source-summary-2]]

## Integrated Explanation

Explain how the ideas connect.

## Trade-Offs

| Option | Benefit | Limitation | Best Use |
|---|---|---|---|
| Option A | Benefit | Limitation | Use case |

## Contradictions or Tensions

- Tension 1

## Practical Implications

- Implication 1
- Implication 2

## Next Questions

- Question 1
```

---

## 8.5 Comparison Page

Purpose: compare two or more approaches, tools, theories, methods, or entities.

Location:

```text
/wiki/comparisons/{a}-vs-{b}.md
```

Template:

```markdown
---
type: comparison
title: "A vs B"
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags:
  - comparison
related_concepts:
  - "[[a]]"
  - "[[b]]"
status: active
confidence: medium
---

# A vs B

## Summary

Briefly explain the comparison.

## Comparison Table

| Dimension | A | B | Notes |
|---|---|---|---|
| Cost | | | |
| Complexity | | | |
| Best Use | | | |

## When to Use A

- Situation 1

## When to Use B

- Situation 1

## Sources

- [[source-summary-1]]
```

---

## 8.6 Contradiction Page

Purpose: track conflicts between sources or claims.

Location:

```text
/wiki/contradictions/{contradiction-slug}.md
```

Template:

```markdown
---
type: contradiction
created: YYYY-MM-DD
updated: YYYY-MM-DD
status: open | resolved | needs-review
severity: low | medium | high
related_sources:
  - "[[source-a]]"
  - "[[source-b]]"
related_concepts:
  - "[[concept]]"
---

# Contradiction: Short Description

## Conflicting Claims

| Claim | Source | Confidence | Notes |
|---|---|---|---|
| Claim A | [[source-a]] | medium | |
| Claim B | [[source-b]] | medium | |

## Possible Explanations

- Explanation 1
- Explanation 2

## Current Resolution

Unresolved.

## Needed Follow-Up

- Find authoritative source.
- Ask domain expert.
- Recheck original source.
```

---

## 8.7 Question Page

Purpose: preserve high-value questions and answers.

Location:

```text
/wiki/questions/{question-slug}.md
```

Template:

```markdown
---
type: question
title: "Question"
created: YYYY-MM-DD
updated: YYYY-MM-DD
status: answered | open | partial
related_concepts:
  - "[[concept]]"
related_sources:
  - "[[source-summary]]"
---

# Question

## User Question

Write the original question.

## Answer

Write the synthesized answer.

## Evidence Used

- [[source-summary-1]]
- [[concept-1]]

## Confidence

High / Medium / Low

## Should This Create or Update Other Pages?

- [ ] Create concept page
- [ ] Update concept page
- [ ] Create synthesis page
- [ ] Add contradiction
```

---

# 9. Naming Conventions

## File Names

Use lowercase kebab-case:

```text
llm-wiki-pattern.md
raw-source-ingestion.md
contradiction-detection.md
query-workflow.md
```

Avoid:

```text
LLM Wiki Pattern.md
llm_wiki_pattern.md
LLMWikiPattern.md
```

## Wiki Links

Use Obsidian-style links:

```markdown
[[llm-wiki-pattern]]
[[raw-source-ingestion]]
[[contradiction-detection]]
```

For display aliases:

```markdown
[[llm-wiki-pattern|LLM Wiki Pattern]]
```

## Page Title

The Markdown heading should be human-readable:

```markdown
# LLM Wiki Pattern
```

---

# 10. Metadata Standard

Every wiki page should start with YAML frontmatter.

Minimum required frontmatter:

```yaml
---
type: concept
created: 2026-05-01
updated: 2026-05-01
status: active
confidence: medium
tags:
  - concept
---
```

Recommended fields:

```yaml
related_sources:
  - "[[source-name]]"
related_concepts:
  - "[[concept-name]]"
related_entities:
  - "[[entity-name]]"
owner: llm-agent
review_status: unreviewed | reviewed | needs-human-review
```

---

# 11. System Invariants

The agent must preserve these rules at all times:

1. Raw sources are immutable.
2. Every important source gets a source summary page.
3. Every source summary links back to its raw file path.
4. Every concept page links to at least one source or marks itself as speculative.
5. Every new concept should be linked from the index or a related map page.
6. Every substantial change should be logged.
7. Contradictions should be flagged, not silently resolved.
8. The wiki should remain navigable without a database.
9. Markdown is the primary storage format.
10. The system should work even if the LLM provider changes.

---

# 12. Core Operations

The system has five main operations:

1. Bootstrap
2. Ingest
3. Query
4. Backfill
5. Lint

---

# 13. Operation 1: Bootstrap

Bootstrap creates the initial project structure and schema.

## Input

A folder of raw sources or an empty project.

## Output

A working LLM Wiki scaffold.

## Steps

```text
1. Create folder structure.
2. Create README.md.
3. Create CLAUDE.md / AGENTS.md.
4. Create schema files.
5. Create wiki/index.md.
6. Create logs.
7. Optionally seed high-level concept categories.
```

## Bootstrap Acceptance Criteria

The project is ready when:

* `/raw`, `/wiki`, `/schema`, `/logs`, and `/scripts` exist.
* `CLAUDE.md` or `AGENTS.md` explains the agent rules.
* `wiki/index.md` exists.
* Page templates exist.
* Ingest workflow exists.
* Lint workflow exists.

---

# 14. Operation 2: Ingest

Ingest turns a raw source into wiki knowledge.

## Input

A new raw source file:

```text
raw/transcripts/karpathy-llm-wiki.txt
```

## Output

Updated wiki pages:

```text
wiki/sources/karpathy-llm-wiki.md
wiki/concepts/llm-wiki-pattern.md
wiki/concepts/raw-sources.md
wiki/concepts/agent-maintained-wiki.md
wiki/concepts/wiki-linting.md
wiki/synthesis/llm-wiki-vs-rag.md
wiki/index.md
logs/ingest.log.md
```

## Ingest Pipeline

```text
Raw Source
   ↓
Read Source
   ↓
Extract Metadata
   ↓
Extract Concepts / Entities / Claims / Questions
   ↓
Create Source Summary
   ↓
Create or Update Concept Pages
   ↓
Create or Update Entity Pages
   ↓
Create or Update Synthesis Pages
   ↓
Detect Contradictions
   ↓
Update Index
   ↓
Append Log Entry
```

## Ingest Algorithm

```pseudo
function ingest_source(source_path):
    assert source_path starts with /raw
    source_text = read(source_path)

    metadata = extract_metadata(source_text, source_path)
    concepts = extract_concepts(source_text)
    entities = extract_entities(source_text)
    claims = extract_claims(source_text)
    questions = extract_open_questions(source_text)

    source_page = create_or_update_source_summary(
        metadata,
        concepts,
        entities,
        claims,
        questions
    )

    for concept in concepts:
        page = find_or_create_concept_page(concept)
        integrate_new_information(page, source_page, claims)
        add_cross_links(page, related_concepts)

    for entity in entities:
        page = find_or_create_entity_page(entity)
        integrate_entity_information(page, source_page)

    contradictions = detect_conflicts(claims, existing_claims)
    for contradiction in contradictions:
        create_or_update_contradiction_page(contradiction)

    update_index()
    append_ingest_log(source_path, pages_created, pages_updated, contradictions)
```

---

# 15. Operation 3: Query

Query answers user questions using the wiki first.

## Input

User asks:

```text
How does an LLM Wiki differ from traditional RAG?
```

## Output

A synthesized answer based on existing wiki pages.

Optionally, the answer is saved as a question page or synthesis page.

## Query Pipeline

```text
User Question
   ↓
Search Wiki Index
   ↓
Read Relevant Concept / Source / Synthesis Pages
   ↓
Detect Gaps
   ↓
Answer From Wiki
   ↓
Optionally Save Answer Back to Wiki
```

## Query Rules

1. Search the wiki before raw sources.
2. Use source summaries before reading full raw files.
3. If the wiki is insufficient, say what is missing.
4. If external research is allowed, perform backfill.
5. Useful answers should become persistent wiki pages.

## Query Algorithm

```pseudo
function answer_question(question):
    candidate_pages = search_wiki(question)
    relevant_pages = rank_pages(candidate_pages, question)

    if relevant_pages are sufficient:
        answer = synthesize_answer(question, relevant_pages)
    else:
        gaps = identify_gaps(question, relevant_pages)
        answer = partial_answer_with_gaps(question, relevant_pages, gaps)

    if answer_is_reusable(answer):
        create_or_update_question_page(question, answer, relevant_pages)

    return answer
```

---

# 16. Operation 4: Backfill

Backfill happens when the wiki does not contain enough information.

The agent can search external sources, ingest the new findings, and update the wiki.

## Input

A user asks a question that the wiki cannot fully answer.

Example:

```text
Are there other ways to identify this concept outside the current wiki?
```

## Output

1. Answer to the user.
2. New or updated source pages.
3. New or updated concept pages.
4. New synthesis or comparison pages if needed.
5. Log entry.

## Backfill Pipeline

```text
Question
   ↓
Search Wiki
   ↓
Identify Knowledge Gap
   ↓
Search External Sources
   ↓
Validate Source Quality
   ↓
Ingest New Sources
   ↓
Update Existing Wiki Pages
   ↓
Answer User
   ↓
Append Log Entry
```

## Backfill Rules

1. Prefer authoritative sources.
2. Record where new information came from.
3. Do not overwrite older claims without noting the change.
4. If external sources disagree, create a contradiction page.
5. If new information creates new concepts, create concept pages.

---

# 17. Operation 5: Lint

Lint is the maintenance pass.

It checks wiki health.

## Lint Checks

1. Broken links.
2. Orphan pages.
3. Missing metadata.
4. Missing source references.
5. Duplicate concept pages.
6. Stale claims.
7. Contradictions.
8. Empty pages.
9. Overly long pages that should be split.
10. Important source pages not linked from any concept.

## Lint Pipeline

```text
Scan Wiki
   ↓
Check Links
   ↓
Check Metadata
   ↓
Check Orphans
   ↓
Check Duplicates
   ↓
Check Contradictions
   ↓
Suggest Fixes
   ↓
Apply Safe Fixes
   ↓
Log Results
```

## Lint Algorithm

```pseudo
function lint_wiki():
    pages = list_markdown_pages(/wiki)
    links = extract_wiki_links(pages)

    broken_links = find_broken_links(links, pages)
    orphan_pages = find_orphan_pages(pages, links)
    missing_metadata = check_frontmatter(pages)
    duplicate_concepts = detect_duplicate_concepts(pages)
    stale_claims = detect_stale_claims(pages)

    report = create_lint_report(
        broken_links,
        orphan_pages,
        missing_metadata,
        duplicate_concepts,
        stale_claims
    )

    safe_fixes = identify_safe_fixes(report)
    apply_safe_fixes(safe_fixes)

    append_lint_log(report, safe_fixes)
```

---

# 18. Index Design

The index is the navigation hub.

Location:

```text
/wiki/index.md
```

Recommended structure:

```markdown
# Wiki Index

## Start Here

- [[llm-wiki-pattern]]
- [[llm-wiki-vs-rag]]
- [[source-ingestion-workflow]]

## Concepts

- [[raw-sources]]
- [[agent-maintained-wiki]]
- [[schema-driven-agent]]
- [[wiki-linting]]
- [[cross-linking]]
- [[knowledge-compounding]]

## Entities

- [[andrej-karpathy]]
- [[obsidian]]
- [[claude-code]]

## Synthesis Pages

- [[llm-wiki-vs-rag]]
- [[local-first-knowledge-systems]]

## Open Questions

- [[how-to-scale-llm-wiki-for-teams]]
- [[when-to-use-rag-vs-llm-wiki]]

## Recent Changes

See [[ingest-log]] and [[lint-log]].
```

---

# 19. Logs

## Ingest Log

Location:

```text
/logs/ingest.log.md
```

Template:

```markdown
# Ingest Log

## YYYY-MM-DD HH:MM

Source: raw/transcripts/example.txt

Pages created:
- wiki/sources/example.md
- wiki/concepts/example-concept.md

Pages updated:
- wiki/index.md
- wiki/concepts/related-concept.md

Contradictions:
- None

Notes:
- Initial ingest completed.
```

---

## Lint Log

Location:

```text
/logs/lint.log.md
```

Template:

```markdown
# Lint Log

## YYYY-MM-DD HH:MM

Checks performed:
- Broken links
- Orphan pages
- Missing metadata
- Duplicate concepts

Issues found:
- 3 orphan pages
- 1 broken link

Fixes applied:
- Updated wiki/index.md
- Fixed link to [[raw-source-ingestion]]

Needs human review:
- Possible duplicate pages: [[llm-wiki]] and [[llm-wiki-pattern]]
```

---

# 20. Agent Instructions

Add this to `AGENTS.md` or `CLAUDE.md`.

```markdown
# Agent Operating Rules for LLM Wiki

You are maintaining a local-first LLM Wiki.

## Mission

Convert raw source material into a persistent, interlinked Markdown knowledge base.

## Permissions

You may:
- Read files in `/raw`.
- Create and update files in `/wiki`.
- Create and update logs in `/logs`.
- Suggest schema improvements in `/schema`.

You must not:
- Modify files in `/raw`.
- Delete source files.
- Silently remove claims.
- Resolve contradictions without noting uncertainty.
- Create unlinked pages unless explicitly temporary.

## Ingest Rules

When ingesting a source:
1. Read the full source if possible.
2. Create a source summary page.
3. Extract concepts, entities, claims, and open questions.
4. Create or update concept pages.
5. Create or update entity pages.
6. Add cross-links.
7. Update `/wiki/index.md`.
8. Append an entry to `/logs/ingest.log.md`.

## Query Rules

When answering a question:
1. Search the wiki first.
2. Prefer concept and synthesis pages over raw source files.
3. Use raw sources only when wiki pages are insufficient.
4. State uncertainty when the wiki is incomplete.
5. If the answer is reusable, create or update a question or synthesis page.

## Lint Rules

When linting:
1. Find broken links.
2. Find orphan pages.
3. Find missing metadata.
4. Find duplicate concepts.
5. Find contradictions.
6. Apply safe fixes.
7. Log all changes.

## Writing Style

- Write clearly for future readers.
- Use short sections.
- Use tables when comparing.
- Use Obsidian links for related concepts.
- Prefer durable explanations over chat-style answers.
- Separate facts, interpretations, and open questions.
```

---

# 21. MVP Implementation Plan

## Phase 1: Local Markdown Wiki

Goal: working local-first system.

Tasks:

```text
1. Create folder structure.
2. Create AGENTS.md / CLAUDE.md.
3. Create page templates.
4. Create index page.
5. Manually ingest 3 to 5 sources with an LLM coding agent.
6. Open wiki in Obsidian.
7. Run manual lint pass.
```

No database required.
No embeddings required.
No web app required.

---

## Phase 2: Helper Scripts

Goal: reduce repetitive work.

Build scripts for:

```text
1. Validating frontmatter.
2. Finding broken links.
3. Finding orphan pages.
4. Building index sections.
5. Listing source files not yet ingested.
6. Exporting a graph of wiki links.
```

Example CLI commands:

```bash
python scripts/find_orphans.py
python scripts/validate_links.py
python scripts/check_frontmatter.py
python scripts/list_unprocessed_sources.py
```

---

## Phase 3: Agentic Workflow Automation

Goal: make ingest, query, and lint agent-friendly.

Add workflow prompts:

```text
/schema/workflows/ingest.md
/schema/workflows/query.md
/schema/workflows/lint.md
/schema/workflows/backfill.md
```

Add commands for coding agents:

```text
/ingest raw/transcripts/file.txt
/query "What are the main ideas?"
/lint
/backfill "What is missing about this topic?"
```

These can be implemented as:

1. Cursor rules.
2. Claude Code slash commands.
3. Python CLI wrappers.
4. Shell scripts.
5. Agent prompt templates.

---

## Phase 4: Optional Search Layer

Goal: improve retrieval from the wiki.

Options:

```text
1. Ripgrep-based search.
2. SQLite full-text search.
3. Local vector index.
4. Postgres + pgvector.
5. Hybrid keyword + vector search.
```

Recommended junior-dev path:

```text
Start with ripgrep.
Then add SQLite FTS.
Only add vector search after the Markdown workflow is stable.
```

Reason: the value of this pattern comes from maintained pages and cross-links, not from fancy retrieval infrastructure.

---

## Phase 5: Optional Web App

Goal: make a browser UI.

Possible stack:

```text
Frontend: Next.js
Backend: FastAPI
Storage: Markdown files + SQLite index
Search: SQLite FTS or pgvector
Auth: optional for team use
Viewer: Markdown renderer with backlinks
```

Basic web app pages:

```text
/pages
  /wiki
  /wiki/[slug]
  /sources
  /concepts
  /entities
  /contradictions
  /logs
```

API routes:

```text
GET /api/pages
GET /api/pages/{slug}
GET /api/search?q=
GET /api/backlinks/{slug}
POST /api/ingest
POST /api/lint
```

---

# 22. Recommended Data Model for Optional App

Even if Markdown is the source of truth, an app can maintain an index.

## Pages Table

```sql
CREATE TABLE pages (
    id TEXT PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    type TEXT NOT NULL,
    path TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    status TEXT,
    confidence TEXT,
    content TEXT NOT NULL
);
```

## Links Table

```sql
CREATE TABLE links (
    id TEXT PRIMARY KEY,
    source_slug TEXT NOT NULL,
    target_slug TEXT NOT NULL,
    link_text TEXT,
    created_at TEXT
);
```

## Sources Table

```sql
CREATE TABLE sources (
    id TEXT PRIMARY KEY,
    raw_path TEXT UNIQUE NOT NULL,
    source_type TEXT,
    title TEXT,
    processed BOOLEAN DEFAULT 0,
    processed_at TEXT,
    summary_page_slug TEXT
);
```

## Claims Table

```sql
CREATE TABLE claims (
    id TEXT PRIMARY KEY,
    claim_text TEXT NOT NULL,
    source_slug TEXT,
    page_slug TEXT,
    confidence TEXT,
    status TEXT,
    created_at TEXT,
    updated_at TEXT
);
```

## Contradictions Table

```sql
CREATE TABLE contradictions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    severity TEXT,
    status TEXT,
    page_slug TEXT,
    created_at TEXT,
    updated_at TEXT
);
```

---

# 23. Example Scripts

## 23.1 Find Orphan Pages

```python
from pathlib import Path
import re

WIKI_DIR = Path("wiki")
LINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")

pages = list(WIKI_DIR.rglob("*.md"))
slugs = {p.stem: p for p in pages}
linked_slugs = set()

for page in pages:
    text = page.read_text(encoding="utf-8")
    for match in LINK_RE.findall(text):
        linked_slugs.add(Path(match).stem)

orphans = []
for slug, path in slugs.items():
    if slug == "index":
        continue
    if slug not in linked_slugs:
        orphans.append(path)

print("Orphan pages:")
for path in orphans:
    print(f"- {path}")
```

---

## 23.2 Validate Broken Links

```python
from pathlib import Path
import re

WIKI_DIR = Path("wiki")
LINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")

pages = list(WIKI_DIR.rglob("*.md"))
slugs = {p.stem for p in pages}

broken = []

for page in pages:
    text = page.read_text(encoding="utf-8")
    for link in LINK_RE.findall(text):
        slug = Path(link).stem
        if slug not in slugs:
            broken.append((page, link))

if not broken:
    print("No broken links found.")
else:
    print("Broken links:")
    for page, link in broken:
        print(f"- {page}: [[{link}]]")
```

---

## 23.3 List Unprocessed Raw Sources

```python
from pathlib import Path

RAW_DIR = Path("raw")
SOURCE_SUMMARY_DIR = Path("wiki/sources")

raw_files = [p for p in RAW_DIR.rglob("*") if p.is_file()]
summary_slugs = {p.stem for p in SOURCE_SUMMARY_DIR.glob("*.md")}

unprocessed = []

for raw in raw_files:
    candidate_slug = raw.stem.lower().replace(" ", "-")
    if candidate_slug not in summary_slugs:
        unprocessed.append(raw)

print("Unprocessed raw sources:")
for path in unprocessed:
    print(f"- {path}")
```

---

# 24. Agent Workflow Prompts

## 24.1 Ingest Prompt

```markdown
You are ingesting a new source into the LLM Wiki.

Source path: {{source_path}}

Follow this process:

1. Read the source completely.
2. Extract:
   - title
   - source type
   - one-sentence summary
   - key ideas
   - claims
   - concepts
   - entities
   - open questions
3. Create a source summary page in `/wiki/sources`.
4. Create or update concept pages in `/wiki/concepts`.
5. Create or update entity pages in `/wiki/entities`.
6. Add Obsidian links between related pages.
7. Update `/wiki/index.md`.
8. Detect contradictions with existing pages.
9. Append to `/logs/ingest.log.md`.

Do not edit `/raw` files.
Do not invent claims not supported by the source.
Mark uncertainty clearly.
```

---

## 24.2 Query Prompt

```markdown
You are answering a question using the LLM Wiki.

Question: {{question}}

Follow this process:

1. Search `/wiki/index.md`.
2. Search relevant pages under `/wiki/concepts`, `/wiki/synthesis`, `/wiki/entities`, and `/wiki/sources`.
3. Read only the raw source if wiki pages are insufficient.
4. Answer clearly.
5. Include uncertainty and gaps.
6. If the answer is reusable, create or update a page under `/wiki/questions` or `/wiki/synthesis`.
7. Add links from related concept pages if useful.
8. Log major changes.
```

---

## 24.3 Lint Prompt

```markdown
You are linting the LLM Wiki.

Perform these checks:

1. Broken Obsidian links.
2. Orphan pages.
3. Missing frontmatter.
4. Missing source references.
5. Duplicate concepts.
6. Contradictions.
7. Pages that should be split.
8. Pages that should be merged.
9. Index sections that need updating.

Apply safe fixes automatically.
For risky fixes, create a `needs-human-review` note.
Append results to `/logs/lint.log.md`.
```

---

## 24.4 Backfill Prompt

```markdown
The wiki does not fully answer the user question.

Question: {{question}}

Follow this process:

1. Identify exactly what is missing.
2. Search trusted external sources if tools are available.
3. Summarize findings.
4. Create or update source summary pages.
5. Create or update concept pages.
6. Flag contradictions.
7. Answer the user.
8. Log the backfill.

Do not treat external findings as certain unless source quality is high.
```

---

# 25. Example Initial Wiki From the Transcript

A first ingest of the transcript should create pages like:

```text
wiki/sources/karpathy-llm-wiki-transcript.md
wiki/concepts/llm-wiki-pattern.md
wiki/concepts/traditional-rag.md
wiki/concepts/knowledge-compounding.md
wiki/concepts/raw-sources.md
wiki/concepts/agent-maintained-wiki.md
wiki/concepts/schema-driven-agent.md
wiki/concepts/wiki-linting.md
wiki/concepts/backfill-workflow.md
wiki/concepts/obsidian-as-ide.md
wiki/synthesis/llm-wiki-vs-rag.md
wiki/synthesis/local-first-ai-knowledge-base.md
wiki/questions/how-does-an-llm-wiki-accumulate-knowledge.md
wiki/index.md
logs/ingest.log.md
```

---

# 26. Example Concept Page: LLM Wiki Pattern

```markdown
---
type: concept
title: "LLM Wiki Pattern"
created: 2026-05-01
updated: 2026-05-01
status: active
confidence: medium
tags:
  - concept
  - knowledge-base
  - llm-agent
related_concepts:
  - "[[traditional-rag]]"
  - "[[knowledge-compounding]]"
  - "[[agent-maintained-wiki]]"
  - "[[schema-driven-agent]]"
related_sources:
  - "[[karpathy-llm-wiki-transcript]]"
---

# LLM Wiki Pattern

## Definition

The LLM Wiki Pattern is a local-first knowledge architecture where an LLM agent maintains a persistent, interlinked Markdown wiki between the user and raw source materials.

## Why It Matters

It allows knowledge to compound over time. Instead of re-reading and re-synthesizing raw documents for every query, the agent keeps reusable summaries, concept pages, entity pages, contradictions, and synthesis pages.

## Core Layers

1. Raw sources.
2. Agent-maintained wiki.
3. Schema and workflow instructions.

## Core Operations

1. Ingest.
2. Query.
3. Lint.
4. Backfill.

## Related Concepts

- [[traditional-rag]]
- [[knowledge-compounding]]
- [[wiki-linting]]
- [[backfill-workflow]]
```

---

# 27. Quality Gates

Before considering an ingest complete, check:

| Gate                   | Question                                | Pass Criteria |
| ---------------------- | --------------------------------------- | ------------- |
| Source summary exists  | Did the source get a summary page?      | Yes           |
| Raw path preserved     | Does the summary point to the raw file? | Yes           |
| Concepts extracted     | Were major concepts identified?         | Yes           |
| Cross-links added      | Are related pages linked?               | Yes           |
| Index updated          | Can a user navigate to the new pages?   | Yes           |
| Contradictions checked | Were conflicts considered?              | Yes           |
| Log updated            | Was the ingest recorded?                | Yes           |

---

# 28. Human vs Agent Responsibilities

## Human Responsibilities

The human should:

1. Choose good sources.
2. Ask important questions.
3. Decide which directions matter.
4. Review risky merges or contradictions.
5. Approve schema changes.
6. Periodically prune low-value material.

## Agent Responsibilities

The agent should:

1. Summarize sources.
2. Extract concepts.
3. Write pages.
4. Maintain links.
5. Update indexes.
6. Detect contradictions.
7. Suggest missing research.
8. Keep logs.
9. Maintain page quality.

---

# 29. Common Failure Modes

## Failure Mode 1: The Wiki Becomes a Dump

Symptom:

```text
Every source creates huge pages, but nothing is synthesized.
```

Fix:

```text
Require concept pages and synthesis pages for each ingest.
```

---

## Failure Mode 2: Too Many Duplicate Concepts

Symptom:

```text
llm-wiki.md
llm-wikis.md
agentic-wiki.md
ai-wiki.md
```

Fix:

```text
Add duplicate detection in lint.
Maintain glossary and aliases.
```

---

## Failure Mode 3: No Source Traceability

Symptom:

```text
Pages contain claims but no source links.
```

Fix:

```text
Require `related_sources` frontmatter and source evidence sections.
```

---

## Failure Mode 4: Broken Link Graph

Symptom:

```text
Many pages exist but cannot be discovered.
```

Fix:

```text
Run orphan-page lint.
Update index and map pages.
```

---

## Failure Mode 5: Agent Overwrites Nuance

Symptom:

```text
The agent simplifies disagreement into one confident answer.
```

Fix:

```text
Require contradiction pages and confidence fields.
```

---

# 30. Development Roadmap for Junior Developers

## Week 1: Static Wiki MVP

Deliverables:

```text
- Folder structure
- AGENTS.md
- Page templates
- Index page
- Manual ingest of 3 sources
- Obsidian graph working
```

## Week 2: Validation Scripts

Deliverables:

```text
- Broken link checker
- Orphan page checker
- Frontmatter checker
- Unprocessed raw source checker
```

## Week 3: Agent Workflows

Deliverables:

```text
- Ingest prompt
- Query prompt
- Lint prompt
- Backfill prompt
- Example agent run logs
```

## Week 4: Search and UI

Deliverables:

```text
- Basic keyword search
- Optional SQLite index
- Optional Next.js viewer
- Optional FastAPI backend
```

---

# 31. Implementation Stack Options

## Minimal Stack

```text
Markdown
Obsidian
Git
Claude Code / Cursor / OpenCode
Python helper scripts
```

Best for:

```text
Solo researchers
Personal knowledge bases
Fast prototyping
```

---

## Developer Stack

```text
Markdown
Python CLI
SQLite FTS
FastAPI
Next.js
Git
```

Best for:

```text
Internal tools
Small teams
Custom dashboards
```

---

## Scaled Team Stack

```text
Markdown or database-backed documents
Postgres
pgvector
FastAPI
Next.js
Auth
Background workers
Versioning
Review workflow
```

Best for:

```text
Company knowledge bases
Team research systems
Customer-support knowledge systems
Technical documentation systems
```

---

# 32. Git Strategy

Use Git from day one.

Recommended `.gitignore`:

```gitignore
.DS_Store
.obsidian/workspace.json
.obsidian/cache
__pycache__/
*.pyc
.env
exports/tmp/
```

Commit after major operations:

```bash
git add .
git commit -m "Ingest Karpathy LLM Wiki transcript"
```

Why Git matters:

1. You can review agent changes.
2. You can revert bad edits.
3. You can see how the wiki evolves.
4. You can safely let agents update many files.

---

# 33. Review Workflow

For serious use, add review states.

```yaml
review_status: unreviewed
```

Allowed values:

```text
unreviewed
reviewed
needs-human-review
deprecated
```

Review process:

```text
1. Agent ingests source.
2. New pages are marked `unreviewed`.
3. Human reviews important pages.
4. Human changes status to `reviewed`.
5. Lint flags stale unreviewed pages later.
```

---

# 34. Scaling Guidance

## For 1 User

Use:

```text
Markdown + Obsidian + Git + coding agent
```

Avoid:

```text
Database too early
Complex auth
Background jobs
Custom UI before workflow is proven
```

---

## For 5 to 25 Users

Add:

```text
GitHub repo or shared drive
Branching or review workflow
Clear ownership rules
Page locking or review status
Optional web viewer
```

Be careful with:

```text
Multiple agents editing the same pages
Conflicting updates
Permission control
Sensitive sources
```

---

## For 50+ Users

Add:

```text
Database index
Auth
Role-based permissions
Background ingest queue
Human review workflow
Audit logs
Search service
Monitoring
```

At this stage, Markdown can still be the export format, but you may want a database-backed operational layer.

---

# 35. Security and Privacy

Rules:

1. Do not put secrets in raw sources.
2. Do not put API keys in Markdown.
3. Use `.env` for credentials.
4. Do not ingest private customer data without access controls.
5. Keep source provenance.
6. For company use, add review and permissions.
7. For medical, legal, or financial content, mark pages as requiring expert review.

---

# 36. Definition of Done

The LLM Wiki system is working when:

1. A new raw source can be added.
2. The agent can ingest it without modifying the raw file.
3. A source summary page is created.
4. Related concept pages are created or updated.
5. Cross-links work in Obsidian.
6. The index is updated.
7. A log entry is written.
8. The agent can answer questions from the wiki.
9. Useful answers can be saved back to the wiki.
10. Lint can detect broken links, orphans, and contradictions.

---

# 37. Minimal First Task for a Coding Agent

Give this to a coding agent:

```markdown
Build the MVP scaffold for an LLM Wiki.

Requirements:

1. Create this folder structure:
   - raw/
   - wiki/
   - wiki/concepts/
   - wiki/entities/
   - wiki/sources/
   - wiki/synthesis/
   - wiki/questions/
   - wiki/contradictions/
   - schema/
   - schema/page_templates/
   - schema/workflows/
   - logs/
   - scripts/

2. Create AGENTS.md with operating rules.
3. Create wiki/index.md.
4. Create page templates for source, concept, entity, synthesis, question, and contradiction pages.
5. Create workflow docs for ingest, query, lint, and backfill.
6. Create Python scripts:
   - validate_links.py
   - find_orphans.py
   - list_unprocessed_sources.py
7. Do not build a web app yet.
8. Do not add a database yet.
9. Keep everything local-first and Markdown-based.
```

---

# 38. Best Practical Starting Point

Start with this exact stack:

```text
Obsidian + Markdown folders + Git + Claude Code/Cursor + Python lint scripts
```

Then ingest 5 to 10 sources.

Only after the workflow feels useful should you add:

```text
SQLite search
Next.js viewer
FastAPI backend
pgvector
multi-user permissions
```

The system’s value comes from the agent-maintained knowledge graph, not from infrastructure complexity.

---

# 39. Final Architecture Summary

The LLM Wiki is a file-based knowledge architecture with three layers:

```text
Raw Sources → Agent-Maintained Wiki → Schema and Workflows
```

It has three core actions:

```text
Ingest → Query → Lint
```

It becomes powerful because:

1. Knowledge accumulates.
2. Pages are visible and editable.
3. Cross-links are explicit.
4. Contradictions are tracked.
5. The human focuses on judgment.
6. The LLM handles maintenance.
7. The system stays local, portable, and model-agnostic.

For junior developers, the implementation should begin as a simple Markdown file system, not as a complex database application. Once the workflow is proven, search, UI, automation, and team features can be added incrementally.
