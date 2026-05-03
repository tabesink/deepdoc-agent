# Product Requirements Document

**Product:** [Product name]
**Version:** [e.g. 0.1]
**Last Updated:** [YYYY-MM-DD]

---

## 1. Product Overview

[2–4 sentences: what the product is, who it serves, and the main problem it solves.]

**Out of scope (optional):** [List adjacent products, experiments, or stacks that are explicitly not this PRD.]

---

## 2. Users

| Role | Capabilities |
|------|--------------|
| [Role A] | [What they can do] |
| [Role B] | [What they can do] |

---

## 3. Core Workflows

### 3.1 [Workflow name]

- [Step or capability]
- [Step or capability]

### 3.2 [Workflow name]

- [Step or capability]

### 3.3 Data flow (high level)

_Add a mermaid diagram or a simple bullet flow when you have a stable model._

```text
[Input] -> [Process] -> [Storage] -> [Output]
```

---

## 4. Functional Requirements

### 4.1 [Feature area]

- [Requirement]
- [Requirement]

### 4.2 [Feature area]

- [Requirement]

### 4.3 Configuration

- [Where settings live; how environments differ.]

---

## 5. Non-Functional Requirements

### 5.1 Performance and resources

- [Latency, throughput, or scale targets if known.]

### 5.2 Security and privacy

- [Authn/z, secrets, data handling.]

### 5.3 Operability

- [Deploy, observability, runbooks.]

---

## 6. Roadmap / future work

[Multi-phase or post-MVP items.]

---

## 7. Related Documents

- `docs/tech-stack.md` — dependencies and tooling
- `docs/master-build-plan.md` — phased tasks and status
- `docs/decisions/log.md` — architecture and product decisions
