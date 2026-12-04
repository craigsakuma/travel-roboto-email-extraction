# EXT-3: Pre-commit Hooks and Commit-msg Check Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make lint, formatting, secret scanning, the fast tests, and the commit message format hold for every commit, human or AI.

**Architecture:** A minimal `pyproject.toml` pins the dev tools once through uv. A `.pre-commit-config.yaml` runs them as local `language: system` hooks through `uv run`, plus a `commit-msg` hook: a small, tested Python script that checks the subject and the `Refs:` trailer against the H7 convention.

**Tech Stack:** Python 3.13, uv, pre-commit, ruff, detect-secrets, pytest.

**Issue:** EXT-3 (epic EXT-1). **Spec:** H3 and H7 in `docs/superpowers/specs/2026-12-03-harness-design.md`.

## Global Constraints

- **This plan is the branch's first commit** (`docs(plan): plan the pre-commit hooks`), made before Task 1, so the history shows the plan came before the code.
- **Every commit is a human review checkpoint.** Stage the task's files, show `git diff --cached --stat` and the test result, then stop. Commit only after the human says "commit".
- Each task lists only its commit subject. Write the body at commit time from the staged diff, following H7 and CLAUDE.md: why the change was made, the decisions a reviewer should notice, then `Refs: EXT-3` and `Co-authored-by: Claude`. Check the subject length with a command.
- Types allowed: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `style`, `ci`, `perf`.
- Dev tools are pinned once, in `pyproject.toml` and `uv.lock`. No pinned `rev:` repos in `.pre-commit-config.yaml`.
- Keep the fast tests under about 10 seconds (H3).
- Out of scope: the PII scan (phase 3), CI (phase 5), blocking `--no-verify` (EXT-4).
- `.claude/settings.json` denies `git config *`, `git commit --no-verify`, and `git add -f`. Don't work around them.

## File Structure

| File | Responsibility |
|---|---|
| `pyproject.toml` (create) | Project metadata, dev dependency group, pytest markers, ruff settings |
| `.python-version` (create) | Pins Python 3.13 for uv |
| `uv.lock` (create, generated) | Exact tool versions |
| `scripts/git_hooks/check_commit_msg.py` (create) | The `commit-msg` check: pure `check()` plus a thin `main()` |
| `tests/harness/test_check_commit_msg.py` (create) | Tests for the check, including one end-to-end run in a temp git repo |
| `.pre-commit-config.yaml` (create) | Wires ruff, detect-secrets, fast tests, and the commit-msg check |
| `.secrets.baseline` (create, generated) | detect-secrets' reviewed list of known fake secrets in test fixtures |
| `tests/harness/test_guard_secrets.py` (modify line 1) | Docstring run command now uses the project environment |
| `CLAUDE.md` (modify Commands) | Install command includes the hook setup |
| `README.md` (modify) | A short Setup section |
| `docs/superpowers/specs/2026-12-03-harness-design.md` (modify H7) | Records the `Co-authored-by` check result and where the hook lives |

---

### Task 1: Python project and dev tools

**Files:**
- Create: `pyproject.toml`, `.python-version`, `uv.lock` (generated)
- Modify: `tests/harness/test_guard_secrets.py:1`; any existing `.py` file ruff reformats

**Interfaces:**
- Produces: `uv sync`, `uv run pytest -m "not slow"`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pre-commit`, and `uv run detect-secrets` all work. The `slow` marker is registered and `--strict-markers` is on.

- [ ] **Step 1: Confirm the current failure**

Run: `uv run pytest -m "not slow" -q`
Expected: fails, because there is no `pyproject.toml` (uv reports no project, or pytest isn't found).

- [ ] **Step 2: Create `.python-version`**

```
3.13
```

- [ ] **Step 3: Create `pyproject.toml`**

```toml
[project]
name = "travel-roboto-email-extraction"
version = "0.1.0"
description = "Turns a booking confirmation email into structured itinerary data."
readme = "README.md"
requires-python = ">=3.13"
dependencies = []

[dependency-groups]
dev = [
    "detect-secrets>=1.5",
    "pre-commit>=4.0",
    "pytest>=8.3",
    "ruff>=0.8",
]

[tool.uv]
package = false

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--strict-markers"
markers = [
    "slow: calls real models; costs money and needs API keys (run with -m slow)",
]

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

- [ ] **Step 4: Install**

Run: `uv sync`
Expected: creates `.venv/` and `uv.lock`; installs pytest, ruff, pre-commit, detect-secrets.

- [ ] **Step 5: Run the existing tests in the project environment**

Run: `uv run pytest -m "not slow" -q`
Expected: `55 passed`.

- [ ] **Step 6: Bring existing code in line with ruff**

Run: `uv run ruff check --fix . && uv run ruff format .`
Then: `uv run ruff check . && uv run ruff format --check .`
Expected: both report no issues. If `ruff check` still reports something it can't fix, fix it by hand without changing behavior, and list each fix for the reviewer.

- [ ] **Step 7: Update the test docstring's run command**

In `tests/harness/test_guard_secrets.py`, line 1 becomes:

```python
"""Tests for the secrets PreToolUse hook. Run: uv run pytest tests/harness -q"""
```

- [ ] **Step 8: Re-run the tests**

Run: `uv run pytest -m "not slow" -q`
Expected: `55 passed`.

- [ ] **Step 9: Stage and stop for review**

```bash
git add pyproject.toml .python-version uv.lock tests/harness/ .claude/hooks/
git diff --cached --stat
```

Commit subject: `chore(harness): add python project and dev tools`

---

### Task 2: The commit-msg check

**Files:**
- Create: `scripts/git_hooks/check_commit_msg.py`
- Test: `tests/harness/test_check_commit_msg.py`

**Interfaces:**
- Consumes: the project environment from Task 1.
- Produces:
  - `check(message: str, branch: str | None) -> tuple[list[str], list[str]]` returning `(errors, warnings)`
  - `current_branch() -> str | None`
  - `main(argv: list[str]) -> int`: `argv[1]` is the message file path (pre-commit passes it). Returns 1 on errors, 0 otherwise; prints warnings and errors to stderr.
  - Command line: `python scripts/git_hooks/check_commit_msg.py <message-file>`

- [ ] **Step 1: Write the failing tests**

Create `tests/harness/test_check_commit_msg.py`:

```python
"""Tests for the commit-msg git hook. Run: uv run pytest tests/harness -q"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "scripts" / "git_hooks" / "check_commit_msg.py"
spec = importlib.util.spec_from_file_location("check_commit_msg", SCRIPT)
commit_msg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commit_msg)

TRAILERS = "\n\nRefs: EXT-3\nCo-authored-by: Claude\n"


def errors_for(message, branch="main"):
    return commit_msg.check(message, branch)[0]


def warnings_for(message, branch="main"):
    return commit_msg.check(message, branch)[1]


@pytest.mark.parametrize(
    "subject",
    [
        "feat(graph): add the lodging extractor",
        "fix(harness): get youtrack token from keychain",
        "docs(spec): record the eval threshold",
        "ci(evals): cache uv between runs",
        "perf(graph): skip empty extractor rounds",
    ],
)
def test_valid_subjects_pass(subject):
    assert errors_for(subject + "\n") == []


@pytest.mark.parametrize(
    "subject",
    [
        "add the lodging extractor",  # no type
        "feature(graph): add the lodging extractor",  # type not in H7's list
        "feat: add the lodging extractor",  # no scope
        "feat(Graph): add the lodging extractor",  # scope not lowercase
        "feat(graph extractors): add lodging",  # scope is more than one word
        "feat(graph):add the lodging extractor",  # no space after colon
        "feat(graph): Add the lodging extractor",  # summary not lowercase
        "feat(graph): add the lodging extractor.",  # trailing period
    ],
)
def test_invalid_subjects_fail(subject):
    assert errors_for(subject + "\n") != []


def subject_of_length(n):
    prefix = "feat(graph): "
    return prefix + "a" * (n - len(prefix))


def test_subject_at_50_has_no_warning():
    message = subject_of_length(50) + "\n"
    assert errors_for(message) == []
    assert warnings_for(message) == []


def test_subject_over_50_warns_but_passes():
    message = subject_of_length(51) + "\n"
    assert errors_for(message) == []
    assert warnings_for(message) != []


def test_subject_at_72_warns_but_passes():
    message = subject_of_length(72) + "\n"
    assert errors_for(message) == []
    assert warnings_for(message) != []


def test_subject_over_72_fails():
    assert errors_for(subject_of_length(73) + "\n") != []


@pytest.mark.parametrize(
    "subject",
    [
        "Merge branch 'main' into ext-3-pre-commit-hooks",
        'Revert "feat(graph): add the lodging extractor"',
        "fixup! feat(graph): add the lodging extractor",
        "squash! feat(graph): add the lodging extractor",
        "amend! feat(graph): add the lodging extractor",
    ],
)
def test_git_generated_messages_pass_on_any_branch(subject):
    assert errors_for(subject + "\n", branch="ext-3-pre-commit-hooks") == []


def test_comment_lines_are_ignored():
    message = "# Please enter the commit message\nfeat(graph): add lodging" + TRAILERS
    assert errors_for(message, branch="ext-3-pre-commit-hooks") == []


def test_empty_message_fails():
    assert errors_for("# only a comment\n\n") != []


def test_issue_branch_requires_matching_refs_trailer():
    message = "feat(harness): check commit messages" + TRAILERS
    assert errors_for(message, branch="ext-3-pre-commit-hooks") == []


def test_issue_branch_without_refs_fails():
    message = "feat(harness): check commit messages\n\nCo-authored-by: Claude\n"
    errors = errors_for(message, branch="ext-3-pre-commit-hooks")
    assert any("Refs: EXT-3" in e for e in errors)


def test_issue_branch_with_wrong_issue_number_fails():
    message = "feat(harness): check commit messages\n\nRefs: EXT-4\n"
    assert errors_for(message, branch="ext-3-pre-commit-hooks") != []


@pytest.mark.parametrize("branch", ["main", "feature-x", None])
def test_refs_not_required_off_issue_branches(branch):
    assert errors_for("docs(spec): fix a typo\n", branch=branch) == []


def run_hook(tmp_path, branch, message):
    # These tests also run inside the pre-commit hook, where git exports GIT_DIR,
    # GIT_INDEX_FILE, and similar. Without stripping them, git here would act on
    # this repo instead of the temp one.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=tmp_path, check=True, env=env)
    message_file = tmp_path / "COMMIT_EDITMSG"
    message_file.write_text(message, encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(message_file)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
    )


def test_end_to_end_reads_branch_from_git_and_blocks(tmp_path):
    result = run_hook(tmp_path, "ext-7-demo", "feat(harness): add a thing\n")
    assert result.returncode == 1
    assert "Refs: EXT-7" in result.stderr


def test_end_to_end_passes_and_shows_warning(tmp_path):
    subject = subject_of_length(60)
    result = run_hook(tmp_path, "ext-7-demo", subject + "\n\nRefs: EXT-7\n")
    assert result.returncode == 0
    assert "warning" in result.stderr
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/harness/test_check_commit_msg.py -q`
Expected: an error at collection, because `scripts/git_hooks/check_commit_msg.py` doesn't exist.

- [ ] **Step 3: Write the implementation**

Create `scripts/git_hooks/check_commit_msg.py`:

```python
#!/usr/bin/env python3
"""commit-msg git hook: check a commit message against the repo's format (harness H7).

pre-commit passes the path of the message file as the only argument. The hook exits 1
with the reasons on stderr when the message breaks a rule. A subject over the
50-character target but within the 72-character limit only prints a warning.

Checked: the subject shape `<type>(<scope>): <summary>`, its length, and on an
`ext-<n>-*` branch a `Refs: EXT-<n>` trailer. Messages git writes itself (merges,
reverts, fixup!/squash!/amend!) pass unchecked. Wording is left to review.
"""

import re
import subprocess
import sys
from pathlib import Path

TYPES = ("feat", "fix", "refactor", "test", "docs", "chore", "style", "ci", "perf")
SUBJECT_RE = re.compile(rf"^(?:{'|'.join(TYPES)})\([a-z]+\): (?P<summary>\S.*)$")
GIT_GENERATED = ("Merge ", 'Revert "', "fixup! ", "squash! ", "amend! ")
ISSUE_BRANCH_RE = re.compile(r"^ext-(?P<number>\d+)-")
TARGET_LENGTH = 50
MAX_LENGTH = 72
FORMAT_HELP = (
    "Format: see 'Commit message format' under H7 in "
    "docs/superpowers/specs/2026-12-03-harness-design.md"
)


def check(message: str, branch: str | None) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a commit message made on `branch`."""
    lines = [line for line in message.splitlines() if not line.startswith("#")]
    nonblank = [line.rstrip() for line in lines if line.strip()]
    if not nonblank:
        return ["the commit message is empty"], []

    subject = nonblank[0]
    if subject.startswith(GIT_GENERATED):
        return [], []

    errors: list[str] = []
    warnings: list[str] = []

    match = SUBJECT_RE.match(subject)
    if not match:
        errors.append(
            f"subject must be '<type>(<scope>): <summary>', with a one-word lowercase "
            f"scope and a type from: {', '.join(TYPES)}. Got: {subject!r}"
        )
    else:
        summary = match["summary"]
        if summary[0].isupper():
            errors.append("the summary must start with a lowercase letter")
        if summary.endswith("."):
            errors.append("the subject must not end with a period")

    if len(subject) > MAX_LENGTH:
        errors.append(f"the subject is {len(subject)} characters; the limit is {MAX_LENGTH}")
    elif len(subject) > TARGET_LENGTH:
        warnings.append(
            f"the subject is {len(subject)} characters; aim for {TARGET_LENGTH} or fewer"
        )

    issue = ISSUE_BRANCH_RE.match(branch or "")
    if issue:
        expected = f"Refs: EXT-{issue['number']}"
        if expected not in (line.strip() for line in lines):
            errors.append(f"commits on {branch} need a '{expected}' trailer")

    return errors, warnings


def current_branch() -> str | None:
    """The checked-out branch, or None when HEAD is detached (for example, mid-rebase)."""
    result = subprocess.run(
        ["git", "symbolic-ref", "--short", "-q", "HEAD"],
        capture_output=True,
        text=True,
    )
    return result.stdout.strip() or None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_commit_msg.py <message-file>", file=sys.stderr)
        return 2
    message = Path(argv[1]).read_text(encoding="utf-8")
    errors, warnings = check(message, current_branch())
    for warning in warnings:
        print(f"commit-msg warning: {warning}", file=sys.stderr)
    for error in errors:
        print(f"commit-msg: {error}", file=sys.stderr)
    if errors:
        print(FORMAT_HELP, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
```

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/harness/test_check_commit_msg.py -q`
Expected: all pass.

- [ ] **Step 5: Run the whole fast suite, lint, and format**

Run: `uv run pytest -m "not slow" -q && uv run ruff check . && uv run ruff format --check .`
Expected: all tests pass (55 + the new ones), no lint or format issues. Note the suite's run time; it should be well under 10 seconds.

- [ ] **Step 6: Stage and stop for review**

```bash
git add scripts/git_hooks/check_commit_msg.py tests/harness/test_check_commit_msg.py
git diff --cached --stat
```

Commit subject: `feat(harness): check commit messages`

---

### Task 3: Wire the hooks, baseline the secrets, document setup

**Files:**
- Create: `.pre-commit-config.yaml`, `.secrets.baseline` (generated)
- Modify: `CLAUDE.md` (Commands), `README.md`, `docs/superpowers/specs/2026-12-03-harness-design.md` (H7)

**Interfaces:**
- Consumes: the tools from Task 1; `scripts/git_hooks/check_commit_msg.py` from Task 2.
- Produces: installed `pre-commit` and `commit-msg` git hooks.

- [ ] **Step 1: Create `.pre-commit-config.yaml`**

```yaml
# Checks that run on every commit, for anyone, human or AI (harness H3).
# Install once: uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
# Tools run through uv, so their versions are pinned once, in pyproject.toml and uv.lock.
default_install_hook_types: [pre-commit, commit-msg]
default_stages: [pre-commit]

repos:
  - repo: local
    hooks:
      - id: ruff-check
        name: ruff check
        entry: uv run ruff check
        language: system
        types: [python]

      - id: ruff-format
        name: ruff format
        entry: uv run ruff format --check
        language: system
        types: [python]

      - id: detect-secrets
        name: detect-secrets
        entry: uv run detect-secrets-hook --baseline .secrets.baseline
        language: system
        exclude: ^(uv\.lock|\.secrets\.baseline)$

      - id: fast-tests
        name: fast tests (mocked LLM)
        entry: uv run pytest -m "not slow" -q
        language: system
        types: [python]
        pass_filenames: false

      - id: commit-msg
        name: commit message format (H7)
        entry: uv run python scripts/git_hooks/check_commit_msg.py
        language: system
        stages: [commit-msg]
        verbose: true
```

`default_stages` keeps ruff, detect-secrets, and the tests out of the commit-msg stage. `verbose: true` makes the over-50 warning visible on a passing commit.

- [ ] **Step 2: Create the secrets baseline**

Run: `uv run detect-secrets scan --exclude-files '^uv\.lock$' > .secrets.baseline`

Then list which files it flagged:

Run: `uv run python -c "import json; print(sorted(json.load(open('.secrets.baseline'))['results']))"`

Expected: only test files whose fixtures are deliberately fake secrets (such as `tests/harness/test_guard_secrets.py`). **If any other file appears, stop and report it to the human; don't baseline a real secret.** List the flagged files for the reviewer.

- [ ] **Step 3: Install the git hooks**

Run: `uv run pre-commit install --hook-type pre-commit --hook-type commit-msg`
Expected: `pre-commit installed at .git/hooks/pre-commit` and `pre-commit installed at .git/hooks/commit-msg`.

- [ ] **Step 4: Run every pre-commit hook on the whole repo**

Run: `uv run pre-commit run --all-files`
Expected: ruff check, ruff format, detect-secrets, and fast tests all `Passed`.

- [ ] **Step 5: Check that the commit-msg hook rejects and accepts**

```bash
bad=$(mktemp) && printf 'Add pre-commit\n' > "$bad"
uv run pre-commit run commit-msg --hook-stage commit-msg --commit-msg-filename "$bad"
```
Expected: `Failed`, with the subject-shape error and the missing `Refs: EXT-3` error.

```bash
good=$(mktemp) && printf 'feat(harness): run checks before every commit\n\nRefs: EXT-3\n' > "$good"
uv run pre-commit run commit-msg --hook-stage commit-msg --commit-msg-filename "$good"
```
Expected: `Passed`.

- [ ] **Step 6: Document setup in `CLAUDE.md`**

In `# Commands`, replace the `- Install: uv sync` line with:

```markdown
- Install: uv sync && uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
```

- [ ] **Step 7: Add a Setup section to `README.md`**

Insert before `## How work happens here`:

~~~markdown
## Setup

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
uv run pytest -m "not slow"
```

The git hooks run lint, formatting, a secret scan, and the fast tests before each commit,
and check the commit message format.
~~~

- [ ] **Step 8: Record the H7 results in the harness spec**

In `docs/superpowers/specs/2026-12-03-harness-design.md`, H7, replace the bullet that starts `- **To verify on first use:**` (through `drop it from one of them.`) with:

```markdown
- **Checked (EXT-3):** commits carry one `Co-authored-by: Claude` line, so the setting and
  the format don't duplicate it. The check lives in `scripts/git_hooks/check_commit_msg.py`
  and runs from `.pre-commit-config.yaml`. It also lets git-generated messages (merges,
  reverts, `fixup!`) through, and requires the `Refs:` number to match the branch.
```

- [ ] **Step 9: Run everything once more**

Run: `uv run pre-commit run --all-files`
Expected: all `Passed`.

- [ ] **Step 10: Stage and stop for review**

```bash
git add .pre-commit-config.yaml .secrets.baseline CLAUDE.md README.md docs/superpowers/specs/2026-12-03-harness-design.md
git diff --cached --stat
```

Commit subject: `feat(harness): run checks before every commit`. This is the first commit that runs through the new hooks, so the commit itself is the last check.

After the commit, confirm the trailer appears once: `git show -s --format=%B HEAD | grep -c 'Co-authored-by'` prints `1`.
