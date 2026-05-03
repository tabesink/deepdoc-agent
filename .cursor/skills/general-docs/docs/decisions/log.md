# Decision Log

Append a new dated section when a choice affects architecture, data, security, or team workflow. Each entry should be reversible in principle (link to superseding decision if replaced).

Use this shape:

- **Context:** What problem or constraint triggered the discussion?
- **Decision:** What did we choose?
- **Rationale:** Why this over alternatives?
- **Impact:** What code, docs, or operations change?

---

## Example format (remove this block after your first real entry)

### YYYY-MM-DD — Short title in plain language

- **Context:** Example: two valid approaches existed for configuration loading.
- **Decision:** Example: adopt a single config file at the repository root.
- **Rationale:** Example: reduces drift between environments and matches operator expectations.
- **Impact:** Example: update onboarding docs; migrate legacy env-only flags in one release.
