"""Tests for recovering a commit message out of `git commit` argv."""

from __future__ import annotations

from pathlib import Path

import pytest

from git_a_grip import commitizen_early
from git_a_grip.commitizen_early import (
    MAX_PARENT_DEPTH,
    find_git_commit_argv,
    message_from_argv,
)


@pytest.mark.parametrize(
    ('argv', 'expected'),
    [
        (['git', 'commit', '-m', 'feat: a'], 'feat: a'),
        (['git', 'commit', '--message', 'feat: a'], 'feat: a'),
        (['git', 'commit', '--message=feat: a'], 'feat: a'),
        (['git', 'commit', '-mfeat: a'], 'feat: a'),
        (['git', 'commit', '-am', 'feat: a'], 'feat: a'),
        # Multiple -m flags become paragraphs, the way git joins them.
        (
            ['git', 'commit', '-m', 'feat: a', '-m', 'body'],
            'feat: a\n\nbody',
        ),
        # Flags after `--` are pathspecs, not messages.
        (['git', 'commit', '-m', 'feat: a', '--', '-m'], 'feat: a'),
        # Nothing recoverable => defer to the real commit-msg hook.
        (['git', 'commit'], None),
        (['git', 'commit', '--amend'], None),
        (['git', 'commit', '-e', '-m', 'feat: a'], None),
        (['git', 'commit', '-F', '-'], None),
    ],
)
def test_message_from_argv(argv: list[str], expected: str | None) -> None:
    assert message_from_argv(argv) == expected


def test_message_from_file(tmp_path: Path) -> None:
    msg = tmp_path / 'msg.txt'
    msg.write_text('feat: from a file')
    argv = ['git', 'commit', '-F', str(msg)]
    assert message_from_argv(argv) == 'feat: from a file'


def test_message_from_file_long_form(tmp_path: Path) -> None:
    msg = tmp_path / 'msg.txt'
    msg.write_text('feat: from a file')
    argv = ['git', 'commit', f'--file={msg}']
    assert message_from_argv(argv) == 'feat: from a file'


def test_missing_file_defers(tmp_path: Path) -> None:
    argv = ['git', 'commit', '-F', str(tmp_path / 'nope.txt')]
    assert message_from_argv(argv) is None


@pytest.mark.parametrize('flag', ['-m', '--message', '-F'])
def test_dangling_flag_is_not_a_crash(flag: str) -> None:
    """A trailing flag with no value must not IndexError."""
    assert message_from_argv(['git', 'commit', flag]) is None


HOOK_PID = 100


@pytest.fixture
def proc(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty stand-in for /proc, with the hook's parent at HOOK_PID."""
    monkeypatch.setattr(
        commitizen_early,
        'Path',
        lambda raw: (
            tmp_path / raw.removeprefix('/')
            if raw.startswith('/proc/')
            else Path(raw)
        ),
    )
    monkeypatch.setattr(commitizen_early.os, 'getppid', lambda: HOOK_PID)
    return tmp_path / 'proc'


def _process(
    proc: Path,
    pid: int,
    ppid: int,
    argv: list[str],
    comm: str = 'x',
) -> None:
    entry = proc / str(pid)
    entry.mkdir(parents=True)
    entry.joinpath('cmdline').write_bytes(
        b''.join(arg.encode() + b'\0' for arg in argv),
    )
    entry.joinpath('stat').write_text(f'{pid} ({comm}) S {ppid} 1 1 0\n')


@pytest.mark.parametrize('comm', ['python', 'we ird) S 7 (x'])
def test_the_commit_is_found_above_the_hook_runner(
    proc: Path,
    comm: str,
) -> None:
    # A process may name itself anything, parens and spaces included, and
    # /proc/*/stat does not escape it.
    commit = ['/usr/bin/git', 'commit', '-m', 'feat: two words']
    _process(proc, HOOK_PID, 50, ['python', 'pre-commit'], comm=comm)
    _process(proc, 50, 1, commit)

    assert find_git_commit_argv() == commit


def test_a_git_that_is_not_committing_is_passed_over(proc: Path) -> None:
    commit = ['git', 'commit', '-m', 'feat: a']
    _process(proc, HOOK_PID, 50, ['git', 'hook', 'run', 'pre-commit'])
    _process(proc, 50, 40, ['notgit', 'commit'])
    _process(proc, 40, 1, commit)

    assert find_git_commit_argv() == commit


def test_reaching_init_without_a_commit_finds_nothing(proc: Path) -> None:
    _process(proc, HOOK_PID, 1, ['bash'])
    _process(proc, 1, 0, ['git', 'commit'])

    assert find_git_commit_argv() is None


@pytest.mark.parametrize('stat', [None, 'garbage', '100 (x)'])
def test_an_unreadable_parent_ends_the_search(
    proc: Path,
    stat: str | None,
) -> None:
    # macOS has no /proc at all, and a process can exit mid-walk.
    if stat is not None:
        proc.joinpath(str(HOOK_PID)).mkdir(parents=True)
        proc.joinpath(str(HOOK_PID), 'stat').write_text(stat)

    assert find_git_commit_argv() is None


def test_the_search_gives_up_rather_than_looping(proc: Path) -> None:
    for pid in range(HOOK_PID, HOOK_PID + MAX_PARENT_DEPTH):
        _process(proc, pid, pid + 1, ['bash'])
    _process(proc, HOOK_PID + MAX_PARENT_DEPTH, 1, ['git', 'commit'])

    assert find_git_commit_argv() is None


@pytest.mark.parametrize(
    ('message', 'expected'),
    [('feat: a real one', 0), ('not conventional', 1)],
)
def test_main_judges_the_message_with_commitizen(
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    message: str,
    expected: int,
) -> None:
    argv = ['git', 'commit', '-m', message]
    monkeypatch.setattr(
        commitizen_early,
        'find_git_commit_argv',
        lambda: argv,
    )

    assert commitizen_early.main() == expected

    err = capfd.readouterr().err
    assert ('Rejected before running' in err) == bool(expected)


@pytest.mark.parametrize('argv', [None, ['git', 'commit']])
def test_main_defers_when_there_is_no_message_to_judge(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str] | None,
) -> None:
    def explode(*_args: str) -> None:
        msg = 'commitizen should not be invoked'
        raise AssertionError(msg)

    monkeypatch.setattr(
        commitizen_early,
        'find_git_commit_argv',
        lambda: argv,
    )
    monkeypatch.setattr(commitizen_early.cz, 'run', explode)

    assert commitizen_early.main() == 0
