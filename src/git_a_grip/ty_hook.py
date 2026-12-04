"""Type-check the project with ty, from the project's own environment.

The argument is the `mypy` hook's, and it holds unchanged: a type checker
that cannot import the project's dependencies reports on the imports rather
than on the code, so it runs through a runner that resolves the project's
environment, from the repo root, with pre-commit's venv pointers dropped --
ty discovers its Python environment from `VIRTUAL_ENV` before `.venv`, and
the one pre-commit exports holds none of the project's dependencies.

What differs is that ty needs no help deciding what to check. `ty check`
with no paths checks the project root and honours `[tool.ty.src]` (or
`ty.toml`), so the hook passes no targets of its own and has no "nothing
was named" failure to explain: it checks exactly what `ty check` checks by
hand. Name paths in `args` if you prefer, and accept that the two can then
disagree.

    - id: ty

    - id: ty
      args: ['--runner=uv run --group typing ty check']

The default runner adds ty with `uv run --with ty`, unpinned, so `- id: ty`
is the whole configuration. A project that declares its own ty wins: uv
resolves the two requirements together and the project's pin decides.

Exit codes pass through untouched. ty's 1 means diagnostics, already printed
in its own words; its 2 means a usage or config error, which the runner
shares (`uv run --group` against an undeclared group also exits 2), so any
hint here would be a guess at which of the two spoke.
"""

from __future__ import annotations

import subprocess
import sys

from git_a_grip.project_env import clean_env, repo_root, split_runner

DEFAULT_RUNNER = 'uv run --with ty ty check'


def main(argv: list[str]) -> int:
    """Type-check the project, returning ty's own exit code."""
    runner, args = split_runner(argv, DEFAULT_RUNNER)
    if not runner:
        sys.stderr.write('ty: --runner is empty, nothing to run.\n')
        return 1
    try:
        return subprocess.run(  # noqa: S603
            [*runner, *args],
            cwd=repo_root() or None,
            env=clean_env(),
            check=False,
        ).returncode
    except FileNotFoundError:
        sys.stderr.write(
            f'ty: cannot run {runner[0]!r} -- it is not on PATH. '
            f'Install it, or set args: ["--runner=<command>", ...].\n',
        )
        return 1
