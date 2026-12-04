#!/usr/bin/env python3
"""commit-msg git hook: check a commit message against the repo's format (harness H7).

pre-commit passes the path of the message file as the only argument. The hook exits 1
with the reasons on stderr when the message breaks a rule. A subject over the
50-character target but within the 72-character limit only prints a warning.

Checked: the subject shape `<type>(<scope>): <summary>`, its length, and on an
`ext-<n>-*` branch a `Refs: EXT-<n>` trailer. Messages git writes itself (merges,
reverts and reapplies, fixup!/squash!/amend!) pass unchecked. Wording is left to review.
"""

import re
import subprocess
import sys
from pathlib import Path

TYPES = ("feat", "fix", "refactor", "test", "docs", "chore", "style", "ci", "perf")
SUBJECT_RE = re.compile(rf"^(?:{'|'.join(TYPES)})\([a-z]+\): (?P<summary>\S.*)$")
# Subjects git (or GitHub) writes itself. Merges are matched on their exact forms, so a
# hand-typed "Merge the extractors" is still checked.
GIT_GENERATED_RE = re.compile(
    r"^(?:Merge (?:branch|branches|remote-tracking branch|tag|commit) '"
    r"|Merge pull request #\d+ "
    r"|Revert \"|Reapply \"|fixup! |squash! |amend! )"
)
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
    if GIT_GENERATED_RE.match(subject):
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
