#!/usr/bin/env python3
"""PreToolUse hook for Bash: keep secrets out of Claude's context and off the command line.

Permission rules match command text by prefix, so `export API_KEY=...` or
`python -c "open('.env')"` get past them. This hook reads the whole command and
blocks it (exit 2, reason on stderr) when it:

- refers to a .env file, including split by quotes or matched by a glob
  (the template is `env.example`, which is allowed)
- assigns a literal value to a secret-like variable (KEY, TOKEN, SECRET, PASSWORD, ...)
- embeds a password in a URL (a user:password pair before the host)

A `git commit` message is exempt from the .env check, so commit text can name the file.

Scope: this catches accidental exposure. A deliberate attempt to disguise a path
(for example, building it with printf) will get past any text check; the sandbox is
the boundary for that. If the hook can't read its input, it blocks (fails closed).
"""

import json
import posixpath
import re
import sys
from fnmatch import fnmatch

# Case-insensitive: macOS file names are, so `.ENV` opens `.env`.
ENV_FILE = re.compile(r"(?<![\w.])\.env(?:\.[\w.-]+)?(?![\w])", re.IGNORECASE)
# Names a glob is tested against: `.env` and the usual `.env.*` variants.
ENV_NAMES = (".env", ".env.local", ".env.development", ".env.production", ".env.test")

SECRET_ASSIGNMENT = re.compile(
    r"\b(?:[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIALS?)[A-Z0-9_]*"
    r"|PGPASSWORD|DATABASE_URL)=(?![$\s]|$)",
    re.IGNORECASE,
)
QUOTES = re.compile(r"[\"'\\]")
WORD_SPLIT = re.compile(r"[\s;&|<>()=]+")

URL_PASSWORD = re.compile(r"://[^/\s:@]+:[^/\s@]+@")

# The only exemption: a command that is entirely `git commit`, optional value-less
# flags, and one or more single-quoted -m messages. Single-quoted text can't run
# anything, and the anchors leave no room for a second command. Any other shape,
# including double quotes, backslashes, or heredocs, gets the full check.
PLAIN_COMMIT = re.compile(
    r"\A\s*git\s+commit(?:\s+-[-\w]+)*(?:\s+(?:-m|--message)(?:=|\s+)'[^']*')+\s*\Z"
)


def strip_commit_message(command: str) -> str:
    """Return the text to check: '' for a plain single-quoted git commit, else everything."""
    if '"' in command or "\\" in command:
        return command
    return "" if PLAIN_COMMIT.match(command) else command


def names_env_file(text: str) -> bool:
    """True if the text names a .env file, even split by quotes or written as a glob."""
    dequoted = QUOTES.sub("", text)
    if ENV_FILE.search(text) or ENV_FILE.search(dequoted):
        return True
    for word in WORD_SPLIT.split(dequoted):
        base = posixpath.basename(word).lower()
        if base.startswith(".") and any(c in base for c in "*?["):
            if any(fnmatch(name, base) for name in ENV_NAMES):
                return True
    return False


def reason_to_block(command: str) -> str | None:
    if names_env_file(strip_commit_message(command)):
        return (
            "Blocked: this command touches a .env file, which would put secrets in the "
            "conversation. Let the app load .env itself, or use `railway run <cmd>` for "
            "deployed values. The template is env.example."
        )
    if SECRET_ASSIGNMENT.search(command) or SECRET_ASSIGNMENT.search(QUOTES.sub("", command)):
        return (
            "Blocked: this command assigns a literal value to a secret-like variable. "
            "Approving it would save the secret to .claude/settings.local.json. Put the "
            "value in .env, or use `railway run <cmd>`; reference it as $NAME if needed."
        )
    if URL_PASSWORD.search(command):
        return (
            "Blocked: this command embeds a password in a URL. Use a credential file "
            "(such as ~/.pgpass) or `railway run <cmd>` instead."
        )
    return None


def main() -> int:
    """Fail closed: if the hook can't read the call, it blocks rather than allows."""
    try:
        payload = json.load(sys.stdin)
        command = (payload.get("tool_input") or {}).get("command")
        if not isinstance(command, str):
            raise ValueError("no command string in the tool input")
        reason = reason_to_block(command)
    except Exception as error:  # any failure blocks the command
        print(f"Blocked: guard_secrets.py couldn't check this command ({error}).", file=sys.stderr)
        return 2
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
