# VisiProof AI — implementation documentation

**Project:** VisiProof AI, a visual-intelligence benchmarking platform for **Innodata Hackathon Track 2: Visual Task Factory**.  
**Starting codebase:** `Visual_Task_Factory(2).zip` (the user's existing application).  
**Source product guide:** `VisiProof_AI_Project_Guide.pdf` (12 pages, provided by the team).  
**Document status:** Migration specification — **not evidence that VisiProof AI has been implemented or tested**.

## Product in one sentence

Generate synthetic manufacturing-surface images with known defects, independently verify image-grounded answers, and compare vision-language models to explain where their visual understanding fails.

## Scope decision

The **manufacturing surface-defect benchmark is the primary workflow**. This is not an industrial pass/reject automation product. The application evaluates existing AI models; it does not operate or control industrial hardware. The existing charts/gauges generation code may remain archived or feature-flagged internally, but must not distract from the manufacturing demo or appear as the main product.

## End-to-end critical path

1. Select a clean surface and generation options.
2. Generate defect images with ground-truth masks and labeled defect instances.
3. Derive five types of visual questions from those annotations.
4. Independently validate rendered evidence, mask alignment, and reference-answer correctness; reject ambiguous tasks.
5. Send **image + question only** to at least two configured multimodal models.
6. Score predictions using type-appropriate rules and analyze errors by defect, question type, difficulty, and visual condition.
7. Export reproducible datasets with **public tasks** and **restricted answer keys** separated.

## Read in this order

1. `PRD.md` — required behavior and non-goals.
2. `MIGRATION_PLAN.md` — exact existing files to retain and adapt.
3. `IMPLEMENTATION_PLAN.md` — execution phases, gates, and three-person ownership.
4. `INTEGRATION_PLAN.md` + `REPOSITORY_EVIDENCE.md` — three external repositories and evidence/permission gaps.
5. `ARCHITECTURE.md` + `DATA_SCHEMA.md` + `API.md` — component interfaces.
6. `DEFECT_GENERATION_SPEC.md` + `BENCHMARK_VALIDATION_SPEC.md` — synthetic-data scientific correctness.
7. `SECURITY.md`, `SECURITY_ARCHITECTURE.md`, `TESTING.md`, `THIRD_PARTY.md` — non-negotiable boundaries.
8. `UI_SPEC.md`, `SETUP.md`, `DEPLOYMENT.md`, `DEMO_PLAN.md`, `AGENTS.md` — delivery.

## Baseline and evidence rules

- The existing ZIP contains Next.js/React/TypeScript/Tailwind, Python/FastAPI/Pydantic, SQLite, generation adapters, evaluator, exporter, and tests. **Presence does not prove every path works.**
- Previous chart-related audits describe an older domain and must not be presented as proof of manufacturing capability.
- All three new upstream projects are **references/integration candidates**, not verified integrated dependencies. Pin exact commits and run license checks and a safe smoke test before importing source.
- Never display mock results as live model results or claim 100% validated tasks without measurements.

## Locked hackathon demonstration

A clean installation must generate one metal surface with visible defects; persist its image, pixel mask, bounding boxes and metadata; create at least five answerable questions; show independent verification; evaluate the **same tasks** with two models when legitimate credentials exist; then explain one verified model failure. See `DEMO_PLAN.md`.

## Core links

- [IndustrialDefectLib](https://github.com/SimonThomine/IndustrialDefectLib)
- [AutoDefect-CV](https://github.com/IshankMittal/AutoDefect-CV)
- [MMAD](https://github.com/jam-cc/MMAD)

Upstream names belong in internal documentation/attribution, **not as user-facing app branding**.
