"""Reaching the *consuming* project's environment, not pre-commit's.

Most hooks here run inside the isolated env pre-commit builds for this
package, which is the right place for a tool that only reads source. It is
the wrong place for a tool that has to resolve the project's own imports:
pytest imports the code under test, and mypy and ty type-check against the
same dependencies. Neither exists in this package's env, and pre-commit's
answer for that -- `additional_dependencies` -- is a second copy of the
project's requirements, maintained by hand, drifting from the first.

So those hooks shell out through a runner that resolves the project's
environment (`uv run ...` by default), from the repo root rather than
wherever git was invoked.

Dropping pre-commit's venv pointers is the part that is easy to miss and
hard to debug once missed: pre-commit exports VIRTUAL_ENV for the hook env
it built, and a runner that honours it goes looking for the project's
dependencies in an environment holding none of them.
"""

from __future__ import annotations

import os
import subprocess

RUNNER_FLAG = '--runner='
# pre-commit exports these for the isolated env it built for *this* package.
# Leaking them into the runner would shadow the project's own environment.
_INHERITED_ENV_VARS = ('VIRTUAL_ENV', 'PYTHONHOME', 'PYTHONPATH')
# git exports these to every hook (`git rev-parse --local-env-vars`). A test
# suite that inherits them runs its tmp-repo git commands against the real
# clone: commits on its branches, a rewritten .git/config.
_GIT_REPO_ENV_VARS = (
    'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_CONFIG',
    'GIT_CONFIG_PARAMETERS',
    'GIT_CONFIG_COUNT',
    'GIT_OBJECT_DIRECTORY',
    'GIT_DIR',
    'GIT_WORK_TREE',
    'GIT_IMPLICIT_WORK_TREE',
    'GIT_GRAFT_FILE',
    'GIT_INDEX_FILE',
    'GIT_NO_REPLACE_OBJECTS',
    'GIT_REPLACE_REF_BASE',
    'GIT_PREFIX',
    'GIT_INTERNAL_SUPER_PREFIX',
    'GIT_SHALLOW_FILE',
    'GIT_COMMON_DIR',
)


def split_runner(argv: list[str], default: str) -> tuple[list[str], list[str]]:
    """Split argv into the runner command and the arguments for the tool.

    The runner is the whole command, not a prefix: `--runner=uv run --group
    typing mypy` names an environment *and* the tool it runs, because the
    two are one decision.
    """
    runner = default
    rest: list[str] = []
    for arg in argv:
        if arg.startswith(RUNNER_FLAG):
            runner = arg[len(RUNNER_FLAG) :]
        else:
            rest.append(arg)
    return runner.split(), rest


def repo_root() -> str:
    """Return the top level of the working tree, or '' if git cannot say."""
    return subprocess.run(
        ['git', 'rev-parse', '--show-toplevel'],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()


def clean_env() -> dict[str, str]:
    """Return the environment minus pre-commit's venv and git's repo vars."""
    env = dict(os.environ)
    for name in (*_INHERITED_ENV_VARS, *_GIT_REPO_ENV_VARS):
        env.pop(name, None)
    return env
