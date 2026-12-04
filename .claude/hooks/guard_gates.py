#!/usr/bin/env python3
"""PreToolUse hook for Bash: keep Claude from skipping the git pre-commit hooks.

The pre-commit hooks are the commit gate: lint, format, and the fast tests. This hook
blocks (exit 2, reason on stderr) a Bash command that:

- runs `git commit` with `--no-verify` or `-n` (including combined flags like `-an`)
- overrides `core.hooksPath` with `git -c` (key is case-insensitive), on any subcommand

Only commands whose first word is `git` are checked. Commands are split on `&&`, `||`,
`;`, `|`, `&` and newlines. Heredoc bodies are dropped, and the values of `-m`, `-F`,
`--message` and `--file` are skipped, so a commit message can mention the flags.

Scope: this catches what Claude would actually type, not a deliberate disguise. Known
limits, not handled: abbreviated long options (`--no-veri`), `--config-env`, `sh -c`
scripts, `eval`, git aliases, `GIT_CONFIG_*` variables, a git path or prefix command
(`/usr/bin/git`, `env X=1 git`), line continuations, long options other than
`--message` and `--file` whose value contains `-n`, a `<<` that isn't a heredoc (inside
quotes or `$((1<<2))`: read as one, so the lines after it go unchecked, or the command is
blocked), a message made only of operator characters (`-m ";"` reads as a separator),
and a flag after a redirect (`git commit -m x 2>&1 -n`). If the hook can't parse the command
(for example, an unbalanced quote), it blocks (fails closed).
"""

import json
import re
import shlex
import sys

FIX = "Fix the failing check. If the check itself is wrong, stop and tell the user."
NO_VERIFY = f"Blocked: this commit skips the git pre-commit hooks (--no-verify or -n). {FIX}"
HOOKS_PATH = f"Blocked: this git command overrides core.hooksPath, which turns off the hooks. {FIX}"

HEREDOC = re.compile(r"(?<!<)<<(?!<)(-?)\s*(['\"]?)(\w+)\2")  # not a `<<<` here-string
GLOBAL_WITH_VALUE = ("-c", "-C", "--git-dir", "--work-tree", "--namespace")
MESSAGE_SHORT = "mF"  # short options whose value is a message or message file
MESSAGE_LONG = ("--message", "--file")


def drop_heredoc_bodies(command: str) -> str:
    """Keep the line that opens each heredoc, drop the body through its terminator."""
    kept, terminator, indented = [], None, False
    for line in command.split("\n"):
        if terminator is not None:
            if (line.strip() if indented else line) == terminator:
                terminator = None
            continue
        kept.append(line)
        match = HEREDOC.search(line)
        if match:
            indented, terminator = bool(match.group(1)), match.group(3)
    return "\n".join(kept)


def split_commands(command: str) -> list[list[str]]:
    """Split into word lists at the shell operators. Raises ValueError on a bad quote."""
    lexer = shlex.shlex(drop_heredoc_bodies(command), posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"  # a newline separates commands, so it isn't whitespace
    lexer.whitespace_split = True
    lexer.commenters = ""  # shlex starts a comment at `#` mid-word; bash doesn't
    commands: list[list[str]] = [[]]
    for token in lexer:
        if set(token) <= set("();<>|&\n"):
            commands.append([])
        else:
            commands[-1].append(token)
    return [words for words in commands if words]


def skips_hooks(args: list[str]) -> bool:
    """True if these `git commit` arguments include --no-verify or -n."""
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
        elif arg == "--no-verify":
            return True
        elif arg in MESSAGE_LONG:
            skip_next = True
        elif arg.startswith("-") and not arg.startswith("--"):
            for position, letter in enumerate(arg[1:], start=1):
                if letter == "n":
                    return True
                if letter in MESSAGE_SHORT:
                    skip_next = position == len(arg) - 1  # value is the next word
                    break
    return False


def check_git(words: list[str]) -> str | None:
    """Check one `git ...` command: global options first, then the subcommand."""
    index = 1
    while index < len(words) and words[index].startswith("-"):
        if words[index] == "-c" and index + 1 < len(words):
            if words[index + 1].lower().startswith("core.hookspath="):
                return HOOKS_PATH
        if words[index] in GLOBAL_WITH_VALUE:
            index += 1  # the value is the next word
        index += 1
    if words[index : index + 1] == ["commit"] and skips_hooks(words[index + 1 :]):
        return NO_VERIFY
    return None


def reason_to_block(command: str) -> str | None:
    for words in split_commands(command):
        if words[0] == "git":
            reason = check_git(words)
            if reason:
                return reason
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
        print(f"Blocked: guard_gates.py couldn't check this command ({error}).", file=sys.stderr)
        return 2
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
