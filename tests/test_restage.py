"""Tests for narrowing a hook's `git add` to the files it actually rewrote."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from git_a_grip import restage

if TYPE_CHECKING:
    from collections.abc import Callable

    import pytest


def test_target_paths_keeps_existing_files_and_drops_flags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    Path('a.py').write_text('x = 1\n')
    args = ['--fix', '--config', 'missing.toml', 'a.py', 'gone.py']
    assert restage.target_paths(args) == ['a.py']


def test_target_paths_picks_up_flag_values_that_are_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Harmless: an unchanged config never reaches `changed()`.
    monkeypatch.chdir(tmp_path)
    Path('.ruff.toml').write_text('line-length = 79\n')
    assert restage.target_paths(['--config', '.ruff.toml']) == ['.ruff.toml']


def test_changed_reports_only_rewritten_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    Path('touched.py').write_text('x=1\n')
    Path('untouched.py').write_text('y = 2\n')
    paths = ['touched.py', 'untouched.py']

    before = restage.digests(paths)
    Path('touched.py').write_text('x = 1\n')

    assert restage.changed(before, restage.digests(paths)) == ['touched.py']


def test_digests_skips_unreadable_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert restage.digests(['nope.py']) == {}


def test_add_is_a_no_op_without_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*_args: object, **_kwargs: object) -> None:
        msg = 'git should not be invoked'
        raise AssertionError(msg)

    monkeypatch.setattr(restage.subprocess, 'run', explode)
    assert restage.add([]) == 0


def test_add_stages_the_named_files_and_no_others(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    git: Callable[..., None],
) -> None:
    git('init', tmp_path)
    monkeypatch.chdir(tmp_path)
    # A leading dash is a file here, not a flag to `git add`.
    for name in ('-A', 'fixed.py', 'held-back.py'):
        Path(name).touch()

    assert restage.add(['-A', 'fixed.py']) == 0

    staged = subprocess.run(
        ['git', 'diff', '--cached', '--name-only'],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    assert staged == ['-A', 'fixed.py']


def test_add_reports_that_git_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    git: Callable[..., None],
) -> None:
    git('init', tmp_path)
    monkeypatch.chdir(tmp_path)

    assert restage.add(['never-written.py']) != 0
