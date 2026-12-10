#!/usr/bin/env python3
"""Claude Code PreToolUse hook (Bash): block `git commit` / `git push` on main.

main only gets changes through pull requests. The hook reads the tool call as
JSON on stdin. If the command runs `git commit` or `git push` and the repo it
targets is on `main`, the hook exits 2: Claude Code then blocks the call and
shows the stderr message to Claude. Everything else exits 0.
"""

import json
import os
import shlex
import subprocess
import sys

PROTECTED_BRANCH = "main"
BLOCKED_SUBCOMMANDS = {"commit", "push"}
SEPARATORS = {"&&", "||", ";", "|", "&", "\n", "(", ")", ";;", "|&"}
# git global options that take a separate value, e.g. `git -C path commit`.
OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}

MESSAGE = (
    "Blocked: `git {sub}` on `{branch}`. {branch} only gets changes through pull "
    "requests. Create a branch (`git switch -c <type>/<short-name>`) in a separate "
    "command, commit there, push it with `git push -u origin <branch>`, and open a "
    "PR with `gh pr create --base main`."
)


def tokenize(command: str) -> list[str]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"  # keep newlines: they separate commands
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def simple_commands(tokens: list[str]) -> list[list[str]]:
    commands, current = [], []
    for token in tokens:
        if token in SEPARATORS:
            if current:
                commands.append(current)
            current = []
        else:
            current.append(token)
    if current:
        commands.append(current)
    return commands


def git_call(words: list[str]) -> tuple[str, str | None] | None:
    """Return (subcommand, -C dir) if `words` runs git, else None."""
    i = 0
    while i < len(words) and "=" in words[i] and not words[i].startswith("-"):
        i += 1  # leading env assignments: FOO=1 git commit
    if i >= len(words) or os.path.basename(words[i]) != "git":
        return None
    i += 1
    directory = None
    while i < len(words) and words[i].startswith("-"):
        option = words[i]
        if option in OPTIONS_WITH_VALUE:
            if option == "-C" and i + 1 < len(words):
                directory = words[i + 1]
            i += 2
        else:
            i += 1  # --no-pager, --git-dir=..., -P, ...
    if i >= len(words):
        return None
    return words[i], directory


def current_branch(directory: str) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", directory, "branch", "--show-current"],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def main() -> int:
    try:
        event = json.load(sys.stdin)
        command = event["tool_input"]["command"]
        cwd = event.get("cwd") or os.getcwd()
        tokens = tokenize(command)
    except (ValueError, KeyError, TypeError):
        return 0  # not something we can judge; let Claude Code carry on

    for words in simple_commands(tokens):
        call = git_call(words)
        if call is None or call[0] not in BLOCKED_SUBCOMMANDS:
            continue
        subcommand, directory = call
        target = os.path.join(cwd, directory) if directory else cwd
        branch = current_branch(target)
        if branch == PROTECTED_BRANCH:
            print(MESSAGE.format(sub=subcommand, branch=branch), file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
