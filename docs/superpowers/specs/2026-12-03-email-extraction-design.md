# Email Extraction Service: Design

**Date:** 2026-12-03
**Status:** Draft

This is the scope overview. It holds the goals, the decisions that cut across the whole
service (D1–D9), and the phase table. Each epic's detailed design is in its own spec,
listed in the spec index at the end; harness H10 has the rules that keep them in step.

## Purpose

Travel Roboto turns a traveler's booking confirmation emails into a structured itinerary.
This repo is the extraction step as a standalone service: one email in, structured
booking JSON out.

**Goals:**

- Extraction accuracy that is measured on a golden set, not judged by eye.
- No dependency on one model provider, with the claim backed by eval results.
- Email content treated as untrusted input throughout.
- Changes promoted dev → staging → prod, with an eval gate before prod.

How the code is built (the Claude Code harness, review checkpoints, and enforcement) is
described separately in `2026-12-03-harness-design.md`.

## Decisions

### D1. Scope

**In scope for v1:**

- **Input:** one email (Mailgun JSON or plain text). **Output:** structured booking JSON.
- **Coordinator agent:** decides which extractors to run, or rejects the email with a
  rejection category. The category is a validated enum, so an unexpected value fails
  loudly instead of being coerced.
- **Four specialist extractors:** flight, other transportation, lodging, and activity.
  Each has its own Pydantic schema (fields in C1).
- **Deterministic cleanup in Python**, such as validating airport codes. The LLM extracts
  fields; Python assembles and validates the final payload.
- **Guardrails:**
  - a cap on agent rounds
  - a timeout
  - the email is injected on the server side and never passed as a tool argument
    ("scope comes from the server")
- **Golden-set eval** (D5).
- **A FastAPI endpoint** with thin handlers.

**Out of scope:** inbound email webhooks, a database, deduplication, reply emails,
third-party tracing, and any web UI beyond the optional comparison page (D7).

### D2. LangGraph for orchestration, LangChain chat models so the model can be swapped

- **Why:**
  - The graph makes the agent's control flow explicit, testable, and easy to explain.
  - The design isn't tied to one model provider.
- **Be precise about which part does what:** LangGraph handles orchestration. Swapping
  models comes from LangChain's chat model interface. All model calls go through one
  factory.
- **Back the claim with data:** run the golden eval on a Claude model and an OpenAI model
  and compare accuracy, cost, and latency. Model IDs are pinned in config, not code. The
  winner becomes the prod default; switching is a config change that goes through the
  same eval gate (D6).
- **Rejected:** a hand-written tool loop on one provider's SDK. It's simpler, but it's tied
  to that provider and has no graph to inspect.

### D3. A coordinator agent, not one big extraction call

One LLM call with a combined schema would handle most emails. The coordinator earns its
place in two cases:

- emails with several bookings (for example, a flight + hotel + car package)
- routing rejections, and later, clarification requests (D9)

### D4. A thin FastAPI service; MCP later

- Route handlers stay thin. Request and response fields get descriptions written as if an
  LLM will read them.
- That makes a later MCP adapter (`FastMCP.from_fastapi(app)`) close to mechanical, so MCP
  is deferred rather than designed now.
- **Watch the latency:** extraction can take 30–90 seconds, which may exceed some MCP
  clients' timeouts.

### D5. Evaluation: a synthetic golden set, scored field by field

- About 10 emails covering all four booking types, multi-booking emails, rejections, and
  hallucination negatives (emails where a field is absent and must stay empty).
- Each email has an expected output. Scoring is per field and deterministic, with no LLM
  judge.
- **Synthetic data only.** The emails follow real confirmation formats, but every name,
  code, address, and header is invented. Real confirmations never enter the repo: it is
  public, and git history is permanent.
- Expected outputs change only by a human, in their own commit, with the reason stated.

### D6. Environments and promotion: dev → staging → prod on Railway, with an eval gate

- **Environments:**
  - **dev:** a Railway environment for trying out a branch by hand before its PR merges
  - **staging:** deployed automatically from `main`
  - **prod:** promoted from staging only through the gate below
- **CI:** GitHub Actions on GitHub-hosted runners.
- **On a PR:**
  - lint, unit tests, and graph tests with a mocked LLM
  - fast, deterministic, and no API cost
- **On merge to `main`:**
  - deploy to staging automatically
  - run the golden eval against staging with real model calls
- **Promotion to prod requires both:**
  - eval scores at or above a threshold
  - manual approval (GitHub environment protection rules)
- **Prod is gated on quality, not on a feature checklist.**
  - Every merge goes to staging. Nothing is promoted by hand outside the pipeline.
  - The gate fails closed: no eval results means no promotion. Until the staging eval
    gate is running (phase 5), prod can't receive a deploy at all.
  - The first prod release is the first build that passes the gate. After that, every
    merge that passes is eligible, and a human approves the promotion.
- **Threshold:** at least 90% field-level accuracy on the golden set, and zero
  hallucinated fields on the negative emails. The second is a hard rule: a confidently
  wrong booking is worse than a missing one.
- **Why staging runs real model calls:** it catches what mocked tests can't, such as
  missing keys, timeouts, and provider errors in the deployed environment.
- **CI hygiene:** cancel stale runs on new pushes and cache uv. No path filters on a
  required check: a run that a filter skips never reports, and the PR can't merge.
- **The point:** a prompt change is a code change and goes through the same gates.

### D7. Compare prompts offline, not with live A/B tests

- Live A/B tests mean nothing without users.
- Instead:
  - Keep prompt versions as files (`prompts/flight_v1.md`, `flight_v2.md`). A change adds a
    new version rather than editing an old one.
  - One eval command runs both versions on the golden set.
  - It produces a side-by-side HTML report: per-field accuracy, cost, latency, and which
    emails changed result.
- The same eval runner compares models (D2).
- Optional stretch: a single FastAPI/Jinja page with no database.

### D8. Built fresh, with the earlier prototype as a domain reference

- An earlier Travel Roboto prototype is used only as a reference for email formats and
  booking fields.
- Anything carried over comes through its own issue, spec, tests, and review. For example:
  "port the airport-code cleanup."

### D9. Roadmap after v1

Each item becomes an `EXT` issue, a spec, and a PR:

1. A "needs clarification" outcome next to extract and reject.
2. Prompt caching, so the extractors don't each pay full price to read the same email.
3. Score the specific rejection category in the evals. v1 scores only whether an email
   was correctly rejected.

## Phasing

Phases are ordered by dependency: a phase starts only when what it builds on exists, and
each ends at a working, reviewable stopping point. Phase 5 needs both the evaluation
(phase 3) and the service (phase 4), because staging runs the golden eval against the
deployed endpoint. Each phase becomes one or more issues in the YouTrack project
`EXT`.

| Phase | Builds | Stopping point |
|---|---|---|
| 1. Harness | Claude Code harness (see harness design), including CI on PRs | Every later change runs through the issue → spec → plan → PR workflow |
| 2. Extraction core | Pydantic schemas, the chat-model factory, the coordinator and four extractors as a LangGraph graph, deterministic cleanup, the round cap and timeout, and the allowlist-only logging helper with its no-leak test | The graph extracts an email end to end; tests pass with a mocked LLM |
| 3. Evaluation | The synthetic golden set, the field-by-field scorer, the PII scan (harness H8), a one-email verification command, and the two-model comparison | Accuracy is a number, and the model-swap claim has data behind it |
| 4. Service | The FastAPI endpoint with thin handlers, with tests that request bodies aren't logged or echoed in errors | One email in over HTTP, booking JSON out |
| 5. Delivery | Railway dev/staging/prod, the staging eval gate, and manual prod approval | A merged change reaches prod only through the gates in D6 |
| 6. Prompt comparison | A second prompt version, the eval command that runs both, and the side-by-side report (D7) | Prompt changes are compared with evidence before they ship |

Phases 2–4 make a complete service. Phases 5 and 6 add the path to production and the
prompt workflow. The roadmap (D9) comes after phase 6.

## Spec index

Every other spec in this folder, one row per epic. Each epic's first issue writes its
spec and adds its row here (harness H10).

| Phase | Epic | Spec |
|---|---|---|
| 1 | EXT-1 | `2026-12-03-harness-design.md` |
| 2 | EXT-7 | `2026-12-03-extraction-core-design.md` |