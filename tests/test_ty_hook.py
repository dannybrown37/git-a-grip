"""Tests for the ty type-checking hook."""

from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

import pytest

from git_a_grip import ty_hook

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT = ['uv', 'run', '--with', 'ty', 'ty', 'check']
# ty's own codes: 1 for diagnostics found, 2 for a usage or config error.
DIAGNOSTICS_EXIT = 1
USAGE_EXIT = 2


def _calls(
    monkeypatch: pytest.MonkeyPatch,
    code: int,
) -> list[dict[str, object]]:
    """Capture what the hook would run, and hand back a chosen exit code."""
    calls: list[dict[str, object]] = []

    def fake_run(cmd: Sequence[str], **kwargs: object) -> object:
        calls.append({'cmd': list(cmd), **kwargs})
        return subprocess.CompletedProcess(args=cmd, returncode=code)

    monkeypatch.setattr(ty_hook, 'repo_root', lambda: '/repo')
    monkeypatch.setattr(ty_hook.subprocess, 'run', fake_run)
    return calls


@pytest.mark.parametrize(
    ('argv', 'expected'),
    [
        # No targets of its own: `ty check` with no paths checks the project
        # root and honours `[tool.ty.src]`, so the hook and a person's own
        # `ty check` cannot disagree. A default `.` would override that.
        ([], DEFAULT),
        (
            ['--error-on-warning', 'src'],
            [*DEFAULT, '--error-on-warning', 'src'],
        ),
        # Not a prefix: naming the environment and the checker is one
        # decision, so a project pin or a dependency group can stand in.
        (
            ['--runner=uv run --group typing ty check'],
            ['uv', 'run', '--group', 'typing', 'ty', 'check'],
        ),
    ],
    ids=['default', 'args-reach-ty', 'runner-replaces'],
)
def test_the_command_it_runs(
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
    expected: list[str],
) -> None:
    calls = _calls(monkeypatch, 0)

    assert ty_hook.main(argv) == 0
    assert calls[0]['cmd'] == expected


@pytest.mark.parametrize('code', [0, DIAGNOSTICS_EXIT, USAGE_EXIT])
def test_runs_from_the_repo_root_and_returns_tys_exit_code(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: int,
) -> None:
    calls = _calls(monkeypatch, code)

    assert ty_hook.main([]) == code
    assert calls[0]['cwd'] == '/repo'
    # ty has already said what is wrong, on stdout, in its own words.
    assert capsys.readouterr().err == ''


def test_the_runner_gets_a_clean_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # pre-commit's VIRTUAL_ENV would point ty's environment discovery at
    # the hook env, which holds none of the project's dependencies.
    monkeypatch.setenv('VIRTUAL_ENV', '/pre-commit/env')
    calls = _calls(monkeypatch, 0)

    ty_hook.main([])

    env = calls[0]['env']
    assert isinstance(env, dict)
    assert 'VIRTUAL_ENV' not in env


def test_empty_runner_fails_rather_than_running_nothing() -> None:
    assert ty_hook.main(['--runner=']) == 1


def test_missing_runner_binary_reports_which_one(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def explode(*_args: object, **_kwargs: object) -> None:
        raise FileNotFoundError

    monkeypatch.setattr(ty_hook, 'repo_root', lambda: '/repo')
    monkeypatch.setattr(ty_hook.subprocess, 'run', explode)

    assert ty_hook.main([]) == 1
    assert "'uv'" in capsys.readouterr().err
