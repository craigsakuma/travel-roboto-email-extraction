"""Tests for the commit gate PreToolUse hook. Run: uv run pytest tests/harness -q"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
HOOK = ROOT / ".claude" / "hooks" / "guard_gates.py"
spec = importlib.util.spec_from_file_location("guard_gates", HOOK)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@pytest.mark.parametrize(
    "command",
    [
        "git commit --no-verify -m 'feat: x'",
        "git commit -m 'feat: x' --no-verify",
        "git commit -n -m 'feat: x'",
        "git commit -m 'feat: x' -n",
        "git commit -anm 'feat: x'",
        "git commit -an -m 'feat: x'",
        "git add . && git commit -n -m 'feat: x'",
        "cd repo; git commit -m x -n",
        "git status\ngit commit -n -m x",
        "git -C /tmp/repo commit -n -m x",
        "git commit -F - <<'EOF'\nfeat: x\nEOF\ngit commit -n -m y",
        "git commit -m fix#12 -n",
        "git commit -F - <<< 'msg'\ngit commit -n -m y",
        "git --git-dir .git commit -n -m x",
        "git --work-tree . commit -n -m x",
    ],
)
def test_blocks_no_verify(command):
    assert guard.reason_to_block(command) == guard.NO_VERIFY


@pytest.mark.parametrize(
    "command",
    [
        "git -c core.hooksPath=/dev/null commit -m x",
        "git -c core.hookspath=/dev/null commit -m x",
        "git -c core.hooksPath= commit -m x",
        "git -c core.hooksPath=/dev/null push",
    ],
)
def test_blocks_hooks_path(command):
    assert guard.reason_to_block(command) == guard.HOOKS_PATH


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'feat(harness): add a thing'",
        "git commit -q -m 'feat: x' -m 'body' -m 'Refs: EXT-4'",
        "git commit -am 'feat: x'",
        "git commit -S -m x",
        "git commit --amend --no-edit",
        "git commit -mn",
        "git commit -m -n",
        "git commit -m 'never use -n or --no-verify'",
        'git commit -m "never use -n or --no-verify"',
        "git commit -m 'subject\n\nbody with -n in it'",
        "git commit -m x && head -n 5 README.md",
        "git commit -m x | grep -v -n hook",
        "git -c user.name=x commit -m 'feat: x'",
        "git log -n 5",
        "head -n 5 README.md",
        "git commit -F - <<'EOF'\nfeat: x\n\nmention -n and --no-verify\nEOF",
    ],
)
def test_allows(command):
    assert guard.reason_to_block(command) is None


def run_hook(stdin):
    return subprocess.run([sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True)


def bash_payload(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


@pytest.mark.parametrize(
    "stdin",
    [
        "not json",
        "{}",
        '{"tool_input": null}',
        '{"tool_input": {"command": 42}}',
        bash_payload("git commit -m 'unclosed"),
    ],
)
def test_fails_closed_on_bad_input(stdin):
    result = run_hook(stdin)
    assert result.returncode == 2
    assert "couldn't check" in result.stderr


def test_no_verify_exit_code_and_stderr():
    result = run_hook(bash_payload("git commit -n -m x"))
    assert result.returncode == 2
    assert "Fix the failing check" in result.stderr
    assert "tell the user" in result.stderr


def test_normal_commit_passes():
    result = run_hook(bash_payload("git commit -m 'feat: x'"))
    assert result.returncode == 0
    assert result.stderr == ""


def test_hook_is_registered():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    bash_hooks = [
        hook["command"]
        for entry in settings["hooks"]["PreToolUse"]
        if entry["matcher"] == "Bash"
        for hook in entry["hooks"]
    ]
    assert any("guard_gates.py" in command for command in bash_hooks)
