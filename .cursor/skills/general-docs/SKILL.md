---
name: general-docs
description: Create and normalize project documentation into reusable, project-agnostic templates while preserving folder and document structure, including app design-guideline folders. Use when the user asks to make docs generic, remove project-specific details, create clean-slate docs, or scaffold standard docs.
---

# General Docs Template Builder

Use this skill to transform documentation into a reusable baseline for future projects.
Default approach: copy/paste the entire `docs` folder and any `design` guideline folder first, then clean the copied folders.

## Outcomes

- Preserve the existing docs folder layout unless the user asks to change it.
- Preserve design-guideline folder layout (for example `docs/design/` or `design/`) unless asked to change it.
- Preserve document structure (headings, section order, table shape) where possible.
- Remove project-specific details (names, internal paths, IDs, implementation specifics).
- Replace concrete content with concise placeholders and fill-in prompts.

## When to apply

Apply this skill when the user asks for any of the following:

- "make docs generic"
- "clean slate docs"
- "remove project-specific content"
- "create templates from docs"
- "scaffold docs for a new project"

## Workflow

1. Copy/paste docs and design first:
   - Duplicate the full source docs directory (for example copy `docs/` to `docs-template/` or to the user-selected target).
   - Duplicate the design-guideline directory too (for example `docs/design/` or `design/`) into the same target root.
   - Perform all clean-slate edits in the copied folder unless the user explicitly wants in-place edits.
2. Identify scope:
   - Confirm target folders/files (for example `docs/`, `docs/templates/`, `docs/tasks/`, `docs/design/`, or `design/`).
   - Keep out-of-scope reference content unchanged unless user requests scrubbing.
3. Preserve structure:
   - Keep existing file names and hierarchy by default.
   - Keep heading hierarchy and table columns intact.
4. Remove specific content:
   - Replace product names, codepaths, IDs, task numbers, historical decisions, and stack-specific claims.
   - Remove dates/statuses tied to completed historical work unless they are template examples.
5. Insert reusable placeholders:
   - Use neutral placeholders like `[Product name]`, `[YYYY-MM-DD]`, `[Requirement]`, `TODO`.
   - Keep placeholders short and actionable.
6. Normalize special files:
   - Decision logs: keep entry schema (Context, Decision, Rationale, Impact) and optional clearly labeled example.
   - Task notes: provide one template file with Goal, What changed, Key files, Result.
   - Planning docs: keep phase/task table schema but reset content to template rows.
   - Design guidelines: keep design principles/components/tokens section structure, but replace app-specific branding, copy, and implementation callouts with reusable placeholders.
7. Verify:
   - Search for leftover project-specific terms.
   - Ensure no broken references created by renames/deletes.
   - Confirm docs remain readable and ready for reuse.

## Guardrails

- Keep edits minimal and surgical.
- Favor copy-first workflows over in-place rewrites to preserve a rollback path.
- Do not introduce new architecture decisions while templating docs.
- Do not remove useful structure just to reduce length.
- Prefer plain Markdown with short sections and scannable bullets.

## Design assets policy

- Keep original design assets in the copied workspace by default (screenshots, mockups, diagrams, tokens files).
- Do not edit or regenerate binary assets unless the user explicitly requests it.
- If asset filenames are product-branded, rename only in the copied folder and update references consistently.
- Preserve token schema structure (`colors`, `spacing`, `typography`, etc.) while replacing brand-specific values with neutral placeholders when asked.
- For large reference image sets, keep files intact and scrub only nearby Markdown captions/notes that contain project-specific language.

## Output format

When reporting completion, include:

1. What was generalized (by file path).
2. What structure was preserved.
3. Any files intentionally left unchanged and why.
4. Optional next step: "populate templates for [new project name]".
