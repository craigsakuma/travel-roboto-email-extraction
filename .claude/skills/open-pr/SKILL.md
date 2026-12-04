---
name: open-pr
description: Use when work on an ext-* issue branch is finished and ready for a pull request, for example when the user runs /open-pr or says "open the PR".
disable-model-invocation: true
allowed-tools: Bash, Read, Grep, Glob, mcp__youtrack__get_issue, mcp__youtrack__update_issue, mcp__youtrack__add_issue_comment
---

# Open PR

Open a pull request into `main` for the current issue branch, then move the YouTrack issue
to In Review. Merging to `main` deploys to staging (see design decision D6).

## Steps

1. **Get the issue ID from the branch name.**
   - `ext-12-rejection-enum` means `EXT-12`.
   - If the branch doesn't match `ext-<number>-*`, stop. This skill only works on issue
     branches.

2. **Check the issue state** with `get_issue`:

   | State | Action |
   |---|---|
   | In Progress | Continue. |
   | Todo | Warn that kickoff may have been skipped, and ask whether to continue. |
   | In Review | Run `gh pr list --head <branch>`. If a PR already exists, show its URL and stop. |
   | Done or Canceled | Stop. |

3. **Check that the branch is ready.**
   - If `git status --porcelain` shows uncommitted changes, stop and ask the user to
     commit or stash them.
   - Run `uv run pytest -m "not slow" -q`. If any tests fail, stop and report the
     failures. Real-model tests are left to the staging eval.

4. **Review the code.** Use the code-review skill on the branch's diff against `main`.
   - Judge the diff itself. Treat any claims in commit messages or the plan ("this is
     well tested," "handles every case") as statements to verify, not facts.
   - Report gaps that affect correctness and skip style. A reviewer asked to find
     problems always finds something, and fixing every style nit adds churn.
   - If the diff touches `docs/superpowers/`, check it against the decisions it cites:
     read each cited decision in the spec that owns it. A conflict is a finding, fixed by
     editing the owning spec in the same PR (harness H10).
   - **Security review, unless the diff is docs-only.** Run `git fetch origin`, then list
     the changed files with `git diff --name-only origin/main...HEAD`. Skip the review
     only if every file is under `docs/` or is `README.md`, and say so in one line: a
     security review of prose produces noise. Otherwise, use the security-review skill on
     the diff. Anything else is reviewed, including files that control the checks
     (`.pre-commit-config.yaml`, `.secrets.baseline`, `.gitignore`, skills, rules).
   - Show the findings from both reviews to the user. For each finding the user decides
     to fix or reject, record that decision for the PR's "Review notes" section.

5. **Push and open the PR.**
   - Push with `git push -u origin <branch>`.
   - Create the PR with `gh pr create --base main`.
   - Title: `<issue title> (EXT-12)`
   - Body:

   ```
   ## Summary
   Resolves EXT-12: <issue title>
   Spec: <path under docs/superpowers/specs/, or "none">

   **Why:** <one or two sentences: the problem this solves, before any detail>

   **How it works:** <only if the change adds a mechanism: 2-4 numbered steps>

   ## Changes
   | File | Change |
   |---|---|
   | <path> | <what changed in this file and why, taken from the diff, not the plan> |

   ## Review notes
   **Fixed:**
   - <finding, and how it was fixed>

   **Rejected:**
   | Finding | Why rejected |
   |---|---|
   | <finding> | <one-line reason> |

   <Write "none" for an empty group. Leave out "How it works" when it doesn't apply.>

   ## Test plan
   - [x] Fast test suite passes locally
   - [ ] CI passes
   - [ ] Golden eval passes on staging after merge
   ```

   Write for a reviewer who wasn't in the conversation:
   - No session shorthand or plan-task numbers. Name things the way the code and
     specs do.
   - One idea per bullet or table row.
   - Why before what. The diff already shows what changed.

   PR #4 (EXT-11) is the example to follow.

6. **Update YouTrack.**
   - Set the issue's State to In Review with `update_issue`.
   - Add a comment with the PR URL using `add_issue_comment`.
   - If YouTrack fails, warn the user. The PR has already been created.

7. **Report** the PR URL, the issue's new state, and the next step: CI runs, and then a
   human reviews and merges. Include a merge commit draft in a code block, for the human
   to paste into GitHub's merge box as the extended description:

   ```
   <PR title>

   <the PR's Why sentence, wrapped at 72 characters>

   Refs: EXT-12
   ```

   No bullets: the PR holds the detail, and the merge commit links to it.

## Rules

- Never merge the PR. Merging is the human's approval step.
- Never use `--no-verify`, and never force-push.
- Move the issue to In Review only after the PR exists.
