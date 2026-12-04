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
        "Merge branches 'ext-3-a' and 'ext-3-b'",
        "Merge remote-tracking branch 'origin/main' into ext-3-pre-commit-hooks",
        "Merge tag 'v0.1.0'",
        "Merge commit 'abc1234'",
        "Merge pull request #12 from craigsakuma/ext-3-pre-commit-hooks",
        'Revert "feat(graph): add the lodging extractor"',
        "fixup! feat(graph): add the lodging extractor",
        "squash! feat(graph): add the lodging extractor",
        "amend! feat(graph): add the lodging extractor",
        'Reapply "feat(graph): add the lodging extractor"',
    ],
)
def test_git_generated_messages_pass_on_any_branch(subject):
    assert errors_for(subject + "\n", branch="ext-3-pre-commit-hooks") == []


@pytest.mark.parametrize(
    "subject",
    [
        "Merge the lodging and flight extractors",
        "Merge: combine extractors",
        "Revert the lodging change",
    ],
)
def test_hand_typed_lookalikes_are_still_checked(subject):
    message = subject + "\n\nRefs: EXT-3\n"
    assert errors_for(message, branch="ext-3-pre-commit-hooks") != []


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
