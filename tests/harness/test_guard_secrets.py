"""Tests for the secrets PreToolUse hook. Run: uv run pytest tests/harness -q"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).parents[2] / ".claude" / "hooks" / "guard_secrets.py"
spec = importlib.util.spec_from_file_location("guard_secrets", HOOK)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@pytest.mark.parametrize(
    "command",
    [
        "cat .env",
        "grep KEY .env",
        "source .env",
        "python -c \"print(open('.env').read())\"",
        "cat services/api/.env.local",
        "export OPENAI_API_KEY=sk-live-123",
        "env ANTHROPIC_API_KEY=abc uv run pytest",
        "YOUTRACK_TOKEN=perm:abc claude",
        "uv run pytest && PGPASSWORD=hunter2 psql",
        "DATABASE_URL=postgres://u:p@host/db alembic upgrade head",
        "psql postgresql://admin:s3cret@db.example.com/app",  # pragma: allowlist secret
        "sh -c 'export API_KEY=xyz'",
        "export api_key=abc123",
        "export OpenAI_Api_Key=sk-123",
        'cat .e"n"v',
        "cat .en''v",
        "cat .e\\nv",
        "cat .en?",
        "cat .e*",
        "grep KEY ./config/.en[v]",
        "cat .ENV",
        "cat .Env.Local",
        "cat .E*",
        "cat .e*.local",
        "cat .env.p*",
    ],
)
def test_blocks(command):
    assert guard.reason_to_block(command) is not None


@pytest.mark.parametrize(
    "command",
    [
        "uv run pytest -m 'not slow'",
        "cp env.example env.local.example",
        "railway run uv run python -m evals.run",
        'curl -H "Authorization: Bearer $YOUTRACK_TOKEN" https://example.com',
        "export OPENAI_API_KEY=$OPENAI_API_KEY",
        "git commit -m 'deny reading .env files'",
        "git commit -q -m 'feat: guard .env reads' -m 'more about .env'",
        "git commit -m 'feat: guard .env reads\n\nmore about .env'",
        "ls -la .envrc-notes",
        "ls *.py",
        "rm -rf build/*",
        "git log --oneline",
    ],
)
def test_allows(command):
    assert guard.reason_to_block(command) is None


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'x' && cat .env",
        'git commit -m "$(cat .env)"',
        'git commit -m "`cat .env`"',
        "git commit -F - <<EOF\n$(cat .env)\nEOF",
        'git commit -m "notes about .env"',
        "git commit -F - <<'EOF' ; cat .env\nmsg\nEOF",
        "git commit -F - <<'EOF' && grep KEY .env\nmsg\nEOF",
        "git commit -m 'x' ; cat .env",
        "git commit -m 'x' > .env",
        "git commit -m 'x'\ncat .env",
        "git commit -F - <<'EOF'\nmsg about .env\nEOF",
        'git commit --author "a -m \'" ; cat .env ; echo "\'"',
        "git commit -m 'a'\\'' ; cat .env ; echo '",
    ],
)
def test_git_commit_exemption_cannot_hide_execution(command):
    assert guard.reason_to_block(command) is not None


@pytest.mark.parametrize(
    "stdin",
    ["not json", "{}", '{"tool_input": null}', '{"tool_input": {"command": 42}}'],
)
def test_fails_closed_on_bad_input(stdin):
    result = subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "couldn't check" in result.stderr


def test_exit_code_and_stderr():
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat .env"}})
    result = subprocess.run(
        [sys.executable, str(HOOK)], input=payload, capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "Blocked" in result.stderr
