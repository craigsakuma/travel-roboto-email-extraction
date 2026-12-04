# EXT-4: Block Skipping the Commit Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop Claude from skipping the git hooks with `--no-verify`, `-n`, or a `core.hooksPath` override, and clear the secrets baseline deferred from EXT-3.

**Architecture:** A second PreToolUse hook on Bash, `.claude/hooks/guard_gates.py`, beside `guard_secrets.py`. It splits the command the way a shell roughly does, finds each `git` call, and checks git's global options and the `commit` arguments. Phase 3 extends the same file to the golden files.

**Tech Stack:** Python 3 standard library (`shlex`, `re`, `json`), pytest, detect-secrets.

**Issue:** EXT-4 (epic EXT-1). **Spec:** H3 in `docs/superpowers/specs/2026-12-03-harness-design.md`.

## Global Constraints

- **This plan is the branch's first commit** (`docs(plan): plan the commit gate guard`), made before Task 1.
- **Every commit is a human review checkpoint.** Stage the task's files, show `git diff --cached --stat` and the fast-test result, then stop. Commit only after the human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged diff (CLAUDE.md format), ending with `Refs: EXT-4` and `Co-authored-by: Claude`. Check the subject length with a command.
- Build test-first: write the tests from the cases below, see them fail, then write the hook.
- Make file changes with the Edit/Write tools, not shell scripts.
- Follow `guard_secrets.py` and `tests/harness/test_guard_secrets.py` for structure: a module docstring stating what's blocked and the scope, a pure `reason_to_block()`, a thin `main()`, and tests that load the hook with `importlib`.
- The hook runs with the system `python3` and uses only the standard library.
- Hook contract (H3): exit 2 with the reason on stderr to block; exit 0 to allow; fail closed on any error, including input it can't parse.
- Out of scope: the golden-file and thresholds checks (phase 3, once those files exist).
- **Good enough, not hardened:** cover what Claude would actually type, not deliberate disguises. Known limits, not handled: abbreviated long options (`--no-veri`), `--config-env`, `sh -c` scripts, `eval`, git aliases, `GIT_CONFIG_*` variables, a git path or prefix command (`/usr/bin/git`, `env X=1 git`), line continuations, and long options other than `--message`/`--file` whose value contains `-n` (blocked, a false positive). Same stance as H8.

## Decisions a reviewer should notice

| Decision | Why |
|---|---|
| A new `guard_gates.py`, not more rules in `guard_secrets.py` | H3 calls it "a second hook"; it guards the gates (commit hooks now, golden files in phase 3), a different job from secrets |
| Parse with `shlex` instead of a regex over the whole command | `-n` is only the flag inside `git commit`'s own arguments; a regex can't tell `git commit -m x && head -n 5` from `git commit -n` |
| Only the message options' values are skipped: `-m`, `-F`, `--message`, `--file` | That's where `-n` shows up in practice. `-mn` is the message "n"; `-m -n` is the message "-n" |
| Heredoc bodies are dropped before parsing | Claude often commits with a heredoc message; a false block there would slow every commit |
| `core.hooksPath` overrides block on every git subcommand, not just `commit` | Any hook can be skipped that way; Claude has no legitimate need for it |
| Only commands whose first word is `git` are checked | Simple, and it's how Claude writes git commands |
| The `deny` rules for `git commit --no-verify *` and `-n *` stay | Defense in depth; they're cheap |
| The fake URL password in `guard_secrets.py`'s docstring is reworded, not given a pragma | A pragma comment would show up inside the docstring text; rewording removes the false positive |

## File Structure

| File | Responsibility |
|---|---|
| `.claude/hooks/guard_gates.py` (create) | The hook: parsing and the two checks |
| `tests/harness/test_guard_gates.py` (create) | The cases below, fail-closed input, exit codes, and the settings registration |
| `.claude/settings.json` (modify `hooks.PreToolUse`) | Registers the hook on Bash, after `guard_secrets.py` |
| `docs/superpowers/specs/2026-12-03-harness-design.md` (modify H3 table) | Names the hook and what it blocks today |
| `.claude/hooks/guard_secrets.py` (modify line 11) | Docstring reworded so detect-secrets doesn't flag it |
| `tests/harness/test_guard_secrets.py` (modify line 30) | Inline `# pragma: allowlist secret` |
| `.secrets.baseline` (regenerate) | No results left |

---

### Task 1: The commit gate guard

**Interfaces:**
- Produces: `reason_to_block(command: str) -> str | None`, returning one of two message constants, `NO_VERIFY` or `HOOKS_PATH`, or `None` to allow. Both messages say to fix the failing check, or to stop and tell the user if the check itself is wrong. Phase 3 adds an Edit/Write check to the same file.

**Test cases.** Each row is a parametrized test case (the commands are Python string literals, so `\n` is a newline).

Blocked with `NO_VERIFY`:

| Command | Shows |
|---|---|
| `git commit --no-verify -m 'feat: x'` | long flag first |
| `git commit -m 'feat: x' --no-verify` | long flag last |
| `git commit -n -m 'feat: x'` / `git commit -m 'feat: x' -n` | short flag, either position |
| `git commit -anm 'feat: x'` / `git commit -an -m 'feat: x'` | combined short flags |
| `git add . && git commit -n -m 'feat: x'` / `cd repo; git commit -m x -n` | after `&&` and `;` |
| `git status\ngit commit -n -m x` | newline separator |
| `git -C /tmp/repo commit -n -m x` | a global option before `commit` |
| `git commit -F - <<'EOF'\nfeat: x\nEOF\ngit commit -n -m y` | a command after a heredoc |

Blocked with `HOOKS_PATH`:

| Command | Shows |
|---|---|
| `git -c core.hooksPath=/dev/null commit -m x` / `git -c core.hookspath=/dev/null commit -m x` | the key is case-insensitive |
| `git -c core.hooksPath= commit -m x` | empty value |
| `git -c core.hooksPath=/dev/null push` | any subcommand |

Allowed (`None`):

| Command | Shows |
|---|---|
| `git commit -m 'feat(harness): add a thing'` / `git commit -q -m 'feat: x' -m 'body' -m 'Refs: EXT-4'` | normal commits |
| `git commit -am 'feat: x'` / `git commit -S -m x` / `git commit --amend --no-edit` | other flags |
| `git commit -mn` / `git commit -m -n` | `n` as a message value |
| `git commit -m 'never use -n or --no-verify'` (also double-quoted) / `git commit -m 'subject\n\nbody with -n in it'` | flags inside a message |
| `git commit -m x && head -n 5 README.md` / `git commit -m x \| grep -v -n hook` | `-n` in another command |
| `git -c user.name=x commit -m 'feat: x'` | other `-c` settings |
| `git log -n 5` / `head -n 5 README.md` | `-n` outside `git commit` |
| `git commit -F - <<'EOF'\nfeat: x\n\nmention -n and --no-verify\nEOF` | heredoc text |

Also test, by running the hook as a subprocess:
- Fails closed (exit 2, stderr contains "couldn't check") on `not json`, `{}`, a null `tool_input`, a non-string command, and an unbalanced quote (`git commit -m 'unclosed`).
- `git commit -n -m x` exits 2 with the fix-the-check message on stderr.
- A normal commit exits 0 with empty stderr.
- `.claude/settings.json` registers a `Bash` PreToolUse hook whose command names `guard_gates.py`.

- [ ] **Step 1:** Write `tests/harness/test_guard_gates.py` with the cases above. Run `uv run pytest tests/harness/test_guard_gates.py -q`; expect a collection error because the hook doesn't exist.
- [ ] **Step 2:** Write `.claude/hooks/guard_gates.py` until the tests pass, except the registration test.
- [ ] **Step 3:** Register the hook in `.claude/settings.json` (a second command in the `Bash` matcher's `hooks` list, same shape as `guard_secrets.py`). All tests in the file pass.
- [ ] **Step 4:** In the H3 table's PreToolUse row, replace "A second hook blocks Edit/Write on … and blocks `git commit --no-verify`" with: "`guard_gates.py` blocks `git commit --no-verify` or `-n` and `-c core.hooksPath` overrides; from phase 3 it also blocks Edit/Write on `evals/golden/*.expected.json` and `evals/thresholds.yaml`".
- [ ] **Step 5:** `uv run ruff check --fix . && uv run ruff format .`, then stage the four files, show `git diff --cached --stat`, run `uv run pytest -m "not slow" -q`, and stop for review.

Commit subject: `feat(harness): block commits that skip the hooks`. This is the first commit made with the hook active, so the commit command itself is a live check that a normal commit passes.

---

### Task 2: Allowlist the fake secrets inline

- [ ] **Step 1:** In `.claude/hooks/guard_secrets.py` line 11, reword the docstring bullet that starts `- embeds a password in a URL (` so its example no longer contains a URL with credentials, for example "(a user:password pair before the host)".
- [ ] **Step 2:** In `tests/harness/test_guard_secrets.py` line 30, add `  # pragma: allowlist secret` after the fixture string with the `admin` URL credentials.
- [ ] **Step 3:** Run `uv run detect-secrets scan --baseline .secrets.baseline`. The baseline's `results` must be `{}`.
- [ ] **Step 4:** Run `uv run pre-commit run detect-secrets --all-files`; expect `Passed`.
- [ ] **Step 5:** Stage the three files, show `git diff --cached --stat`, run the fast tests, and stop for review.

Commit subject: `chore(harness): allowlist fake secrets inline`
