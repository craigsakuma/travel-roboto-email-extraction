# EXT-13: Readable PR Descriptions and Merge Commits Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `/open-pr` write PR descriptions a reviewer can follow, and draft a short merge commit description.

**Architecture:** Change the body template and the final report in `.claude/skills/open-pr/SKILL.md`. No code and no new tooling: the template is what shapes every PR.

**Issue:** EXT-13 (epic EXT-1). **Spec:** H4 in `docs/superpowers/specs/2026-12-03-harness-design.md`; no new decision.

## Global Constraints

- **This plan is the branch's first commit** (`docs(plan): plan readable PR descriptions`).
- **Every commit is a human review checkpoint.** Stage, show `git diff --cached --stat` and the fast-test result, then stop. Commit only after the human says "commit".
- Make file changes with the Edit tool, not shell scripts.
- The skill's other steps (state checks, tests, review, YouTrack) don't change.

## Decisions a reviewer should notice

| Decision | Why |
|---|---|
| The template's sections follow PR #4's description, and the skill names PR #4 as the example | A concrete model is easier to follow than rules alone |
| "How it works" is optional | Only a change that adds a mechanism needs it; a one-file fix doesn't |
| The merge draft is the PR title, the Why sentence, and `Refs: EXT-<n>`, with no bullets | The PR holds the detail; `git log` needs what landed and why. A full body repeats the PR |
| The merge draft goes in the final report, not a PR comment | It's pasted once into the merge box; a comment is one more thing to read |

---

### Task 1: The template, the writing rules, and the merge draft

**Changes to `.claude/skills/open-pr/SKILL.md`:**

| Where | Change |
|---|---|
| Step 5 body template | Sections in order: Summary (Resolves line, Spec line, then **Why**: one or two sentences on the problem); **How it works** (2–4 numbered steps, only for a new mechanism); **Changes** (File \| Change table, one row per file); **Review notes** (**Fixed** bullets, then **Rejected** as a Finding \| Why rejected table, or "none"); **Test plan** (unchanged) |
| Step 5, after the template | Three writing rules: write for a reviewer who wasn't in the conversation (no session shorthand or plan-task numbers); one idea per bullet or row; why before what, since the diff shows what. Name PR #4 as the example |
| Step 7 report | Add the merge commit draft in a code block: PR title, blank line, the Why sentence wrapped at 72, blank line, `Refs: EXT-<n>`. Say it goes in GitHub's merge box |

**Check:** read the edited skill top to bottom as if running it for EXT-12; every section of the template says what to write, and nothing refers to this session.

- [ ] **Step 1:** Make the three changes above.
- [ ] **Step 2:** If H4's `open-pr` row no longer describes the skill, add "a readable description and a merge commit draft" to it.
- [ ] **Step 3:** Stage, show `git diff --cached --stat`, run `uv run pytest -m "not slow" -q`, and stop for review.

Commit subject: `docs(harness): readable PR template and merge draft`
