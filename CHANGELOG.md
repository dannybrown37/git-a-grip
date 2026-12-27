## v0.17.3 (2026-12-27)

### Fix

- bump the python-minor-and-patch group with 4 updates

## v0.17.2 (2026-12-20)

### Fix

- bump the python-minor-and-patch group with 3 updates

## v0.17.1 (2026-12-05)

### Fix

- bump the python-minor-and-patch group with 2 updates

## v0.17.0 (2026-12-04)

### Feat

- ty hook, dogfooded in place of mypy

## v0.16.6 (2026-12-04)

### Fix

- **pytest**: drop git's hook env so tests never touch the real clone

## v0.16.5 (2026-12-01)

### Fix

- bump the python-minor-and-patch group with 3 updates

## v0.16.4 (2026-11-27)

### Fix

- gag audit reads configs from origin, not stale checkouts (#12)

## v0.16.3 (2026-11-21)

### Fix

- bump the python-minor-and-patch group with 5 updates (#10)

## v0.16.2 (2026-11-21)

### Fix

- gag ignores git worktrees (#6)

## v0.16.1 (2026-09-29)

### Fix

- don't do a gha check on 3.11 (#5)

## v0.16.0 (2026-09-28)

### Feat

- add new hook to protect main branch, gag remote detects this as well now (#4)

## v0.15.1 (2026-09-28)

### Fix

- set up an ignore list for 'gag remote' (#3)

## v0.15.0 (2026-09-28)

### Feat

- shellcheck and shellformat (#2)

## v0.14.1 (2026-09-28)

### Fix

- make vitest run pre-push

## v0.14.0 (2026-09-28)

### Feat

- add 'gag remote' that shows remote repo status (only active in last 90 days by default)

## v0.13.0 (2026-09-18)

### Feat

- add hook for biome (rust-based replacement for eslint + prettier, which are still retained for flexibility/legacy)

## v0.12.1 (2026-08-29)

### Fix

- embed command taks a language arg so that markdown lint doens't complain about fenced-code-language

## v0.12.0 (2026-08-15)

### Feat

- add zizmor static type checking hook with dogfooding

## v0.11.1 (2026-08-15)

### Fix

- update mypy runner

## v0.11.0 (2026-08-13)

### Feat

- privacy-terms hook (about to rename, but good progress here)

### Fix

- rename to block-private-terms, it's more descriptive

## v0.10.0 (2026-08-11)

### Feat

- add a mypy hook with dogfooding

## v0.9.0 (2026-08-04)

### Feat

- add a hook for regenerating a full file

### Fix

- prefer checkout's own pyproject.toml over importlib.meta to keep local in sync
- deprecated CI

## v0.8.1 (2026-08-04)

### Fix

- make gag sync capture its own staleness

## v0.8.0 (2026-08-04)

### Feat

- add vitest runner hook

## v0.7.0 (2026-08-04)

### Feat

- add a pre-commit for eslint

## v0.6.0 (2026-08-03)

### Feat

- rename hook to embed-tree; bring over embed-command as well

### Fix

- debug ci and update claude
- remove git-release command I shan't be using
- pin version to readme

## v0.5.1 (2026-08-03)

### Fix

- don't install hooks when we pip install this package, they're distinct things

## v0.5.0 (2026-08-03)

### Feat

- add hook-sync script; eslint/tsc hooks; readme tree script+hook

## v0.4.0 (2026-08-02)

### Feat

- prepare as a package for pypi, license, et al
- add pre-commit-audit command to help keep local repos in line

### Fix

- have CI handle releases after successful checks, max automation

## v0.3.1 (2026-08-02)

### Fix

- refuse to release on unrecognised arguments

## v0.3.0 (2026-08-02)

### Feat

- remove bump-on-push in favour of the git-release command
- git-release command that bumps before pushing

## v0.2.0 (2026-08-02)

### Feat

- update wording, relase python hooks

### Fix

- skip hooks on the bump commit so pre-push cannot re-enter itself

## v0.1.0 (2026-08-01)

### Feat

- commitizen-early and bump-on-push pre-commit hooks
