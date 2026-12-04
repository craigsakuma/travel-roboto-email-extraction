# EXT-11: Spec Drift Checks Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep the scope overview and the epic specs from drifting apart: a fast test for the mechanical drift, and a rule plus a review step for the rest.

**Architecture:** One pytest file reads the Markdown under `docs/superpowers/` and reports problems as a list of messages. The overview gets an intro and a spec index for the test to read. CLAUDE.md and the `open-pr` skill each get one line.

**Tech Stack:** Python 3 standard library (`re`, `pathlib`), pytest.

**Issue:** EXT-11 (epic EXT-1). **Spec:** H10 in `docs/superpowers/specs/2026-12-03-harness-design.md`.

## Global Constraints

- **This plan is the branch's second commit** (`docs(plan): plan the spec drift checks`), after the H10 spec commit and before Task 1.
- **Every commit is a human review checkpoint.** Stage the task's files, show `git diff --cached --stat` and the fast-test result, then stop. Commit only after the human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged diff (CLAUDE.md format), ending with `Refs: EXT-11` and `Co-authored-by: Claude`. Check the subject length with its own command, separate from the commit.
- Build test-first: write the tests from the cases below, see them fail, then make them pass.
- Make file changes with the Edit/Write tools, not shell scripts.
- The test file holds its own helper logic; there is no new module. It checks the repo's documents, not product code.
- It runs in the fast suite (no `slow` marker), so pre-commit and CI pick it up with no config change. It must stay well under a second.
- **Plans are scanned too.** Don't write a decision ID that no spec defines in this plan or any doc; describe such examples in words. Bad IDs live only in the test's `tmp_path` fixtures.

## Decisions a reviewer should notice

| Decision | Why |
|---|---|
| One function returns every problem as a message, and the real-repo test asserts the list is empty | One failing test shows all the drift at once, each message naming the file and the ID |
| The helpers take the docs root as a parameter | The bad cases run against small specs in `tmp_path` instead of editing the real docs |
| A decision is a line starting `### ` then uppercase letters, digits, and a `.` | That's how D1–D9 and H1–H10 are written today |
| Prefixes are learned from headings; only references using a known prefix are checked | A new epic spec joins the checks by defining decisions; `EXT-4`, `v1` and `2026` are never flagged |
| References are scanned in `docs/superpowers/specs/` and `docs/superpowers/plans/` | Plans cite decisions too; issues live in YouTrack and can't be checked |
| The index is the table under `## Spec index` in the overview; a spec is named in backticks in its Spec column | Easy for a human to read and for a regex to parse |
| The overview itself isn't listed in its own index | It's the index's home; every other file in `specs/` must be listed |

## File Structure

| File | Responsibility |
|---|---|
| `tests/harness/test_spec_index.py` (create) | The drift checks and their cases |
| `docs/superpowers/specs/2026-12-03-email-extraction-design.md` (modify) | Intro marking it as the scope overview; `## Spec index` section |
| `CLAUDE.md` (modify `# Workflow`) | The spec rule |
| `.claude/skills/open-pr/SKILL.md` (modify step 4) | The spec review line |

---

### Task 1: The drift test and the spec index

**Interfaces:**
- Produces, inside the test file: `find_drift(docs: Path) -> list[str]`, where `docs` is a folder shaped like `docs/superpowers/` (with `specs/` and optionally `plans/`) and the overview file name is the constant `OVERVIEW = "2026-12-03-email-extraction-design.md"`. An empty list means no drift.

**Overview changes:**
- An intro paragraph right after the Status line: this document is the scope overview. It holds the goals, the cross-cutting decisions (D1–D9) and the phase table. Each epic has its own spec, listed in the spec index, and the rules for keeping them in step are in H10 of the harness spec.
- A `## Spec index` section after `## Phasing`: a table with columns Phase | Epic | Spec, and one row: `1` | `EXT-1` | `` `2026-12-03-harness-design.md` ``. One sentence above it: each epic's first issue adds its row.

**Test cases.** The real-repo case runs on `ROOT / "docs" / "superpowers"`; the others build a small `specs/` (and `plans/`) folder in `tmp_path` with an overview that defines `### D1.` and `### D2.` and an index.

| Case | Setup | Expected |
|---|---|---|
| The real repo | the committed docs | `[]` |
| Clean minimal docs | overview + one indexed spec defining `### C1.`, citing D1 and C1 | `[]` |
| Unlisted spec | a spec file not in the index | one message naming the file |
| Missing file | an index row naming a file that doesn't exist | one message naming the file |
| Duplicate ID | two specs each with a `### C1.` heading | one message naming the ID |
| Prefix in two specs | one spec defines C1, another defines C2 | one message naming the prefix |
| Dangling reference in a spec | a spec cites a D-number the overview doesn't define | one message naming the file and the ID |
| Dangling reference in a plan | a file in `plans/` cites an undefined C-number | one message naming the file and the ID |
| Look-alikes | a spec mentioning `EXT-4`, `v1`, `2026`, and A1 (no spec defines the A prefix) | `[]` |
| No index section | the overview has no `## Spec index` | a message saying the index is missing |

- [ ] **Step 1:** Write `tests/harness/test_spec_index.py` with the cases above, each case its own test (the real-repo case named `test_repo_docs_have_no_drift`). Run `uv run pytest tests/harness/test_spec_index.py -q`; expect failures because `find_drift` isn't written yet.
- [ ] **Step 2:** Write `find_drift` until every case except the real-repo one passes.
- [ ] **Step 3:** Add the intro and the spec index to the overview. The real-repo case passes.
- [ ] **Step 4:** `uv run ruff check --fix . && uv run ruff format .`, stage the two files, show `git diff --cached --stat`, run `uv run pytest -m "not slow" -q`, and stop for review.

Commit subject: `test(harness): check the spec index and decision IDs`

---

### Task 2: The rule and the review step

- [ ] **Step 1:** In `CLAUDE.md` `# Workflow`, after the line about plans holding the design, add: each epic's first issue writes its spec, with its own decision prefix, and adds it to the overview's spec index. Specs cite other specs' decisions by ID instead of restating them; a decision changes only in the spec that owns it, in the same PR (H10).
- [ ] **Step 2:** In `.claude/skills/open-pr/SKILL.md` step 4, add a bullet: when the diff touches `docs/superpowers/`, check it against the decisions it cites (read the owning spec's section). A conflict is a finding, fixed by editing the owning spec in the same PR.
- [ ] **Step 3:** Stage both files, show `git diff --cached --stat`, run the fast tests, and stop for review.

Commit subject: `docs(harness): add the spec rule to CLAUDE.md`
