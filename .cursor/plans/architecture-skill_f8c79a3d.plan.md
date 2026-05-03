---
name: architecture-skill
overview: Create a reusable Cursor skill in `.cursor/skills/kolla-create-architecture-markdown/SKILL.md` that guides a coding agent to review a codebase and produce architecture Markdown in the same style and depth as `docs/architecture/llm-wiki-system-architecture.md`.
todos:
  - id: write-skill
    content: Write the complete `kolla-create-architecture-markdown` skill with frontmatter, workflow, output template, guardrails, and validation.
    status: completed
  - id: verify-skill
    content: Read the finished skill and verify it captures the reference document structure, zoom-out behavior, and grill-me behavior.
    status: completed
isProject: false
---

# Architecture Skill Plan

I will replace the currently empty [`d:\Projects\deepdoc-agent\.cursor\skills\kolla-create-architecture-markdown\SKILL.md`](d:\Projects\deepdoc-agent\.cursor\skills\kolla-create-architecture-markdown\SKILL.md) with a complete Cursor skill.

The skill will use the reference architecture document at [`d:\Projects\deepdoc-agent\docs\architecture\llm-wiki-system-architecture.md`](d:\Projects\deepdoc-agent\docs\architecture\llm-wiki-system-architecture.md) as the style target: numbered major sections, `---` separators, diagrams, directory trees, operation specs, invariants, quality gates, failure modes, agent instructions, and final compressed summary.

It will include these core instructions:

- Review the codebase first before writing: identify entrypoints, modules, callers, data stores, config, tests, deployment files, and docs.
- Go up one abstraction layer when the user is unfamiliar with the area: build a domain glossary, module map, caller map, and workflow map using project vocabulary.
- Interview the user only when code exploration cannot answer a meaningful architecture decision; otherwise answer questions through codebase review.
- Produce an architecture document with a fixed outline inspired by the reference doc: Purpose, System Goal, Mental Model, Main Principle, High-Level Architecture, Layers/Subsystems, Project Structure, Core Responsibilities, Domain Types, Naming/Metadata, Invariants, Core Operations, Agent Instructions, Implementation Plan, Quality Gates, Human vs Agent Responsibilities, Failure Modes, Roadmap, Security, Definition of Done, First Agent Task, and Final Summary.
- Require evidence-backed writing: every architectural claim should be grounded in actual paths, symbols, configs, tests, or marked as an open question.
- Include reusable output templates for diagrams, operation sections, quality gates, failure modes, and final summary.

The skill will follow local skill conventions from files such as [`d:\Projects\deepdoc-agent\.cursor\skills\general-docs\SKILL.md`](d:\Projects\deepdoc-agent\.cursor\skills\general-docs\SKILL.md): YAML frontmatter with `name` and `description`, then short Markdown sections for goal, when to apply, workflow, output format, guardrails, and validation.

After writing the skill, I will read it back and check it for completeness and formatting. Since this is a Markdown-only skill file, no code tests are expected.