"""Tests for the cross-repo rev sync."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from git_a_grip import audit, sync, version

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

BAD_ARGS_CODE = 2

CONFIG = """\
# A comment that must survive the rewrite.
repos:
  - repo: https://github.com/dannybrown37/git-a-grip
    rev: v0.1.0  # pinned deliberately
    hooks:
      - id: commitizen-early
  - repo: https://github.com/gitleaks/gitleaks
    rev: v8.30.1
    hooks:
      - id: gitleaks
"""


def _make_repo(root: Path, name: str, config: str | None) -> Path:
    repo = root / name
    (repo / '.git').mkdir(parents=True)
    if config is not None:
        (repo / audit.CONFIG_NAME).write_text(config)
    return repo


def test_rewrite_touches_only_the_matched_source() -> None:
    updated, old = sync.rewrite(CONFIG, version.REPO_URL, 'v0.4.0')

    assert old == 'v0.1.0'
    assert 'rev: v0.4.0  # pinned deliberately' in updated
    assert 'rev: v8.30.1' in updated
    assert updated.startswith('# A comment that must survive the rewrite.')


def test_rewrite_is_a_no_op_when_already_pinned() -> None:
    updated, old = sync.rewrite(CONFIG, version.REPO_URL, 'v0.1.0')

    assert old == ''
    assert updated == CONFIG


def test_rewrite_ignores_an_absent_source() -> None:
    _, old = sync.rewrite(CONFIG, 'https://github.com/someone/else', 'v1.0.0')

    assert old == ''


def test_url_spellings_of_one_repo_match() -> None:
    assert sync.matches_source(
        'git@github.com:dannybrown37/git-a-grip.git',
        version.REPO_URL,
    )
    assert not sync.matches_source(
        'https://github.com/other/git-a-grip',
        version.REPO_URL,
    )


def test_plan_finds_stale_repos_without_writing(tmp_path: Path) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)
    _make_repo(root, 'beta', CONFIG.replace('v0.1.0', 'v0.4.0'))
    _make_repo(root, 'gamma', None)

    changes = sync.plan([root], version.REPO_URL, 'v0.4.0')

    assert [c.name for c in changes] == ['alpha']
    assert (root / 'alpha' / audit.CONFIG_NAME).read_text() == CONFIG


def test_plan_leaves_worktrees_alone(tmp_path: Path) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)
    worktree = root / 'alpha-worktrees' / 'feat'
    worktree.mkdir(parents=True)
    (worktree / '.git').write_text('gitdir: ../../alpha/.git/worktrees/feat\n')
    (worktree / audit.CONFIG_NAME).write_text(CONFIG)

    changes = sync.plan([root], version.REPO_URL, 'v0.4.0')

    assert [c.path.parent.name for c in changes] == ['alpha']


def test_apply_writes_the_planned_changes(tmp_path: Path) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)

    written = sync.apply(sync.plan([root], version.REPO_URL, 'v0.4.0'))

    assert len(written) == 1
    text = (root / 'alpha' / audit.CONFIG_NAME).read_text()
    assert 'rev: v0.4.0' in text
    assert 'v0.1.0' not in text


def test_main_dry_run_reports_and_leaves_files_alone(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)

    code = sync.main([str(root), '--to', 'v0.4.0'])

    out = capsys.readouterr().out
    assert code == 0
    assert 'Would pin' in out
    assert 'alpha' in out
    assert 'Re-run with --write' in out
    assert (root / 'alpha' / audit.CONFIG_NAME).read_text() == CONFIG


def test_main_write_applies(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)

    code = sync.main([str(root), '--to=0.4.0', '--write'])

    assert code == 0
    assert 'Pinned' in capsys.readouterr().out
    assert 'rev: v0.4.0' in (root / 'alpha' / audit.CONFIG_NAME).read_text()


def test_main_reports_nothing_to_do(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)

    sync.main([str(root), '--to', 'v0.1.0'])

    assert 'already at v0.1.0' in capsys.readouterr().out


def test_main_can_target_another_source(tmp_path: Path) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)

    sync.main(
        [
            str(root),
            '--repo',
            'https://github.com/gitleaks/gitleaks',
            '--to',
            'v8.31.0',
            '--write',
        ],
    )

    text = (root / 'alpha' / audit.CONFIG_NAME).read_text()
    assert 'rev: v8.31.0' in text
    assert 'rev: v0.1.0' in text


def test_missing_directory_refuses(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = sync.main([str(tmp_path / 'nope'), '--to', 'v1.0.0'])

    assert code == BAD_ARGS_CODE
    assert 'not a directory' in capsys.readouterr().err


def test_staleness_note_fires_when_the_install_is_behind(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sync, 'latest_tag', lambda _: 'v0.8.0')

    note = sync.staleness_note(version.REPO_URL, 'v0.7.0')

    assert 'v0.7.0' in note
    assert 'v0.8.0' in note
    assert '--latest' in note


def test_staleness_note_is_silent_when_current_or_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sync, 'latest_tag', lambda _: 'v0.8.0')
    assert sync.staleness_note(version.REPO_URL, 'v0.8.0') == ''
    assert sync.staleness_note(version.REPO_URL, 'v0.9.0') == ''

    monkeypatch.setattr(sync, 'latest_tag', lambda _: '')
    assert sync.staleness_note(version.REPO_URL, 'v0.7.0') == ''


def test_an_explicit_target_asks_the_remote_nothing() -> None:
    assert not sync.targets_installed(['--to', 'v0.4.0'])
    assert not sync.targets_installed(['--to=v0.4.0'])
    assert not sync.targets_installed(['--latest'])
    assert sync.targets_installed(['--write'])


def test_main_warns_but_still_reports_when_behind(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)
    monkeypatch.setattr(sync, 'latest_tag', lambda _: 'v99.0.0')

    code = sync.main([str(root)])

    captured = capsys.readouterr()
    assert code == 0
    assert 'v99.0.0 is the newest tag' in captured.err
    assert 'alpha' in captured.out


def test_help_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert sync.main(['--help']) == 0
    assert 'gag sync' in capsys.readouterr().out


def test_plan_skips_a_config_it_cannot_decode(tmp_path: Path) -> None:
    root = tmp_path / 'projects'
    _make_repo(root, 'alpha', CONFIG)
    broken = _make_repo(root, 'broken', None)
    (broken / audit.CONFIG_NAME).write_bytes(b'\xff\xfe' + CONFIG.encode())

    changes = sync.plan([root], version.REPO_URL, 'v0.4.0')

    assert [c.name for c in changes] == ['alpha']


def test_apply_leaves_a_config_that_moved_since_the_plan(
    tmp_path: Path,
) -> None:
    root = tmp_path / 'projects'
    config = _make_repo(root, 'alpha', CONFIG) / audit.CONFIG_NAME
    changes = sync.plan([root], version.REPO_URL, 'v0.4.0')
    already_synced = CONFIG.replace('v0.1.0', 'v0.4.0')
    config.write_text(already_synced)

    assert sync.apply(changes) == []
    assert config.read_text() == already_synced


@pytest.fixture
def source(tmp_path: Path, git: Callable[..., None]) -> Path:
    """A hook source with one commit and no tags yet."""
    repo = tmp_path / 'source'
    git('init', repo)
    git('-C', repo, 'commit', '--allow-empty', '-m', 'init')
    return repo


def test_latest_tag_orders_by_version_not_by_name(
    source: Path,
    git: Callable[..., None],
) -> None:
    # v0.9.0 sorts last as a string; the others are not releases.
    for tag in ('v0.9.0', 'v0.10.0', 'v0.2.0', 'v9.0.0-rc1', 'nightly'):
        git('-C', source, 'tag', tag)

    assert sync.latest_tag(str(source)) == 'v0.10.0'


def test_latest_tag_is_empty_when_the_source_cannot_say(
    source: Path,
    tmp_path: Path,
) -> None:
    assert sync.latest_tag(str(source)) == ''
    assert sync.latest_tag(str(tmp_path / 'nowhere')) == ''


def test_main_latest_pins_the_newest_tag(
    source: Path,
    tmp_path: Path,
    git: Callable[..., None],
) -> None:
    git('-C', source, 'tag', '0.5.0')
    root = tmp_path / 'projects'
    text = CONFIG.replace(version.REPO_URL, str(source))
    config = _make_repo(root, 'alpha', text) / audit.CONFIG_NAME

    code = sync.main(
        [str(root), f'--repo={source}', '--latest', '--write'],
    )

    assert code == 0
    assert 'rev: v0.5.0  # pinned deliberately' in config.read_text()


def test_main_latest_without_tags_changes_nothing(
    source: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / 'projects'
    text = CONFIG.replace(version.REPO_URL, str(source))
    config = _make_repo(root, 'alpha', text) / audit.CONFIG_NAME

    code = sync.main(
        [str(root), '--repo', str(source), '--latest', '--write'],
    )

    assert code == BAD_ARGS_CODE
    assert 'no version tags' in capsys.readouterr().err
    assert config.read_text() == text


def test_main_refuses_to_pin_a_version_it_does_not_have(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    config = _make_repo(tmp_path, 'alpha', CONFIG) / audit.CONFIG_NAME
    monkeypatch.setattr(version, 'installed_version', lambda: version.UNKNOWN)

    assert sync.main([str(tmp_path), '--write']) == BAD_ARGS_CODE
    assert '--to REV or --latest' in capsys.readouterr().err
    assert config.read_text() == CONFIG
