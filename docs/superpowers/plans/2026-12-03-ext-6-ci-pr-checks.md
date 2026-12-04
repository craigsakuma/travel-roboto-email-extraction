# EXT-6: CI Checks on Every PR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the same checks as the local hooks on every PR into `main` and every push to `main`, and make `main` refuse a merge until they pass.

**Architecture:** One GitHub Actions workflow with one job. It installs uv, runs `uv sync --locked`, then `uv run --locked pre-commit run --all-files`, so CI reads the same `.pre-commit-config.yaml` as the local hooks and there is one definition of the checks. The `protect-main` ruleset then requires that job's check.

**Tech Stack:** GitHub Actions, `astral-sh/setup-uv`, uv, pre-commit, `gh api` for the ruleset.

**Issue:** EXT-6 (epic EXT-1). **Spec:** H3 in `docs/superpowers/specs/2026-12-03-harness-design.md`; "On a PR" and "CI hygiene" in D6 of `docs/superpowers/specs/2026-12-03-email-extraction-design.md`.

## Global Constraints

- **This plan is the branch's first commit** (`docs(plan): plan ci for pull requests`), made before Task 1.
- **Every commit is a human review checkpoint.** Stage the task's files, show `git diff --cached --stat` and the fast-test result, then stop. Commit only after the human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged diff (CLAUDE.md format), ending with `Refs: EXT-6` and `Co-authored-by: Claude`. Check the subject length with a command.
- No API keys, no `secrets.*`, no slow tests in CI (D6: fast, deterministic, no API cost).
- Out of scope: the commit-msg check on PR commits, Railway, the staging eval gate (phase 5), and the `golden-update` label check (phase 3, H3).
- Changing the ruleset is an outward-facing admin action: show the exact payload and get the human's go-ahead first.

## Decisions a reviewer should notice

| Decision | Why |
|---|---|
| CI runs `pre-commit run --all-files`, not its own list of commands | One definition of the checks; a hook added locally is in CI automatically |
| No path filters, even though D6 suggests them "where useful" | A required check that a path filter skips never reports, and the PR can never merge. The whole run takes well under a minute |
| Stale runs are cancelled on PRs only, never on `main` | Every commit on `main` keeps a result |
| The uv cache is saved only on pushes to `main`; PRs restore it | PR runs can't write a cache that `main` later trusts |
| Actions pinned to commit SHAs, with the tag in a comment | A moved tag can't change what runs |
| `permissions: contents: read` and `persist-credentials: false` | The job only reads code; no token is left in `.git/config` |
| Required check is not "strict" (branch needn't be up to date) | Solo repo, merge commits; strict adds a rebase on every merge for little gain. Revisit when there are more contributors |

## File Structure

| File | Responsibility |
|---|---|
| `.github/workflows/ci.yml` (create) | The CI workflow |
| `README.md` (modify Setup) | Says CI runs the same checks and `main` requires them |
| `docs/superpowers/specs/2026-12-03-harness-design.md` (modify H3 table) | "CI on PR" row says what actually runs |
| `docs/superpowers/specs/2026-12-03-email-extraction-design.md` (modify phase table) | PR CI moves from phase 5 to phase 1 |

---

### Task 1: The CI workflow

**Files:**
- Create: `.github/workflows/ci.yml`
- Modify: `README.md` (Setup section)
- Modify: `docs/superpowers/specs/2026-12-03-harness-design.md` (H3 table, "CI on PR" row)
- Modify: `docs/superpowers/specs/2026-12-03-email-extraction-design.md` (phase table rows 1 and 5)

**Interfaces:**
- Produces: a check named `checks` (workflow `CI`, job `checks`). Task 2 requires this exact name.

- [ ] **Step 1: Write the workflow**

Create `.github/workflows/ci.yml`:

```yaml
# The checks nobody can skip (harness H3). CI runs the same pre-commit config as the
# local hooks, so there is one definition of the checks. No API keys and no slow tests
# (design D6): fast, deterministic, and free.
name: CI

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

# A new push to a PR cancels that PR's older run. Runs on main are never cancelled.
concurrency:
  group: ci-${{ github.event.pull_request.number || github.sha }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}

jobs:
  checks:
    name: checks
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false

      - uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
        with:
          version: "0.10.9"
          enable-cache: true
          cache-python: true
          # Only main writes the cache; PRs restore it.
          save-cache: ${{ github.event_name == 'push' }}

      - name: Install dependencies
        run: uv sync --locked

      - name: Run the pre-commit checks
        run: uv run --locked pre-commit run --all-files --show-diff-on-failure
```

- [ ] **Step 2: Lint the workflow**

Run:

```sh
uvx --from actionlint-py actionlint .github/workflows/ci.yml
uvx zizmor --offline .github/workflows/ci.yml
```

Expected: actionlint prints nothing and exits 0. zizmor reports no findings. These are one-off checks; they don't become hooks in this issue.

- [ ] **Step 3: Run what CI runs, locally**

Run:

```sh
uv sync --locked && uv run --locked pre-commit run --all-files
```

Expected: every hook `Passed`, and the commit-msg hook doesn't appear (it is commit-msg stage only).

- [ ] **Step 4: Update the docs**

In `README.md`, replace the paragraph after the Setup code block with:

```markdown
The git hooks run lint, formatting, a secret scan, and the fast tests before each commit,
and check the commit message format. CI runs the same checks on every pull request, and
`main` only accepts a merge once they pass.
```

In `docs/superpowers/specs/2026-12-03-harness-design.md`, replace the H3 row

```markdown
| CI on PR | The full test suite | The authoritative check; nobody can skip it |
```

with

```markdown
| CI on PR | The same pre-commit checks, run with `pre-commit run --all-files`: lint, format, secret scan, and the fast tests. No API keys and no real-model tests (design D6). The `protect-main` ruleset requires it | The authoritative check; nobody can skip it |
```

In `docs/superpowers/specs/2026-12-03-email-extraction-design.md`, in the phase table:
- Phase 1 "Builds" cell becomes `Claude Code harness (see harness design), including CI on PRs`
- Phase 5 "Builds" cell becomes `Railway dev/staging/prod, the staging eval gate, and manual prod approval`

- [ ] **Step 5: Stage and stop for review**

```sh
git add .github/workflows/ci.yml README.md docs/superpowers/specs/
git diff --cached --stat
uv run pytest -m "not slow" -q
```

Commit subject: `ci(harness): run checks on every pull request`

---

### Task 2: Require the check on `main`

No commit. This task needs Task 1 pushed and a PR open (via `/open-pr`), because GitHub only knows a check name once it has run.

**Interfaces:**
- Consumes: the `checks` check from Task 1.

- [ ] **Step 1: Confirm CI ran green on the PR**

Run: `gh pr checks --watch`
Expected: `checks` passes. If it fails, fix it in a new commit on the branch (same review checkpoint) before going on.

- [ ] **Step 2: Build the new ruleset payload**

The PUT replaces the whole `rules` array, so keep the existing rules and add one. `15368` is the GitHub Actions app, so only Actions can satisfy the check.

```sh
gh api repos/craigsakuma/travel-roboto-email-extraction/rulesets/28722119 \
  --jq '{rules: (.rules + [{type: "required_status_checks", parameters: {strict_required_status_checks_policy: false, do_not_enforce_on_create: false, required_status_checks: [{context: "checks", integration_id: 15368}]}}])}' \
  > "$SCRATCH/ruleset.json"
cat "$SCRATCH/ruleset.json"
```

(`$SCRATCH` is the session scratchpad directory.) Show the payload to the human and wait for the go-ahead.

- [ ] **Step 3: Apply it**

```sh
gh api -X PUT repos/craigsakuma/travel-roboto-email-extraction/rulesets/28722119 --input "$SCRATCH/ruleset.json" --jq '.rules[].type'
```

Expected: `pull_request`, `non_fast_forward`, `deletion`, `required_status_checks`.

- [ ] **Step 4: Verify the gate**

Run: `gh pr checks --required`
Expected: `checks` is listed as required and passing.

- [ ] **Step 5: Tick the box**

Edit the PR body so the test plan's `- [ ] CI passes` reads `- [x] CI passes`, and add the ruleset change to the PR's Review notes (it isn't in the diff).
