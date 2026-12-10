"""Tests for the PreToolUse hook that blocks `git commit` / `git push` on main.

Each test runs the hook script the way Claude Code does (JSON on stdin) against
throwaway repos in tmp_path. Nothing is ever committed or pushed.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "block_main_commits.py"


def make_repo(path: Path, branch: str) -> Path:
    path.mkdir()
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    return path


@pytest.fixture
def main_repo(tmp_path):
    return make_repo(tmp_path / "on-main", "main")


@pytest.fixture
def feature_repo(tmp_path):
    return make_repo(tmp_path / "on-feature", "feature/x")


def run_hook(command, cwd, stdin=None):
    if stdin is None:
        stdin = json.dumps({
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": str(cwd),
        })
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, timeout=10
    )


BLOCKED = [
    "git commit -m x",
    "git push",
    "git push -u origin main",
    "git add . && git commit -m x",
    "git --no-pager push",
    "git -c user.name=x commit -m x",
    "FOO=1 git commit -m x",
    "git status; git push",
    "git status\ngit commit -m x",
    "git switch -c x && git commit -m x",  # the switch hasn't happened yet
    "(git commit -m x)",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_blocks_commit_and_push_on_main(main_repo, command):
    result = run_hook(command, main_repo)

    assert result.returncode == 2
    assert "Blocked" in result.stderr
    assert "gh pr create" in result.stderr


def test_blocks_dash_c_pointing_at_main_repo(tmp_path, main_repo):
    result = run_hook(f"git -C {main_repo} commit -m x", tmp_path)

    assert result.returncode == 2


@pytest.mark.parametrize("command", BLOCKED)
def test_allows_commit_and_push_on_other_branches(feature_repo, command):
    assert run_hook(command, feature_repo).returncode == 0


def test_allows_dash_c_pointing_at_feature_repo(main_repo, feature_repo):
    assert run_hook(f"git -C {feature_repo} commit -m x", main_repo).returncode == 0


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git log --oneline -3",
        "git pull",
        "git switch -c feature/y",
        "git commit-tree HEAD^{tree}",
        "git log --grep commit",
        'echo "git commit"',
        "grep -r 'git push' .",
        "ls",
    ],
)
def test_allows_other_commands_on_main(main_repo, command):
    assert run_hook(command, main_repo).returncode == 0


def test_allows_outside_a_git_repo(tmp_path):
    assert run_hook("git commit -m x", tmp_path).returncode == 0


@pytest.mark.parametrize("stdin", ["", "not json", "{}", '{"tool_input": {}}'])
def test_ignores_malformed_input(tmp_path, stdin):
    assert run_hook(None, tmp_path, stdin=stdin).returncode == 0
