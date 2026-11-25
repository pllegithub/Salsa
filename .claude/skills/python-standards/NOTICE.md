# Notice

This skill is adapted from the `dignified-python` skill, published under the Apache License 2.0
(see [LICENSE](./LICENSE)).

Original work: Copyright 2025 Dagster Labs, Inc.

- Source: https://github.com/dagster-io/skills
- Version used: commit `a0774616a075182cd84b4fafc63d788f35431bc1`, the last version before
  Dagster removed the skill from the public repository (commit `e37a985`, 2026-08-26).

## Changes from the original

- Renamed to `python-standards` and rewritten for this project, with examples for this repo's
  domain (grocery inventory, LLM recommendations).
- Removed the per-Python-version files, the CLI patterns, subprocess, interfaces (ABC vs
  Protocol), advanced typing and API design references, and the references README.
- Merged the core standards into SKILL.md and cut them down.
- Changed rules:
  - Defaults are allowed for configuration and tunables (the original discouraged most defaults).
  - Constant `Path(...)` values at module level are allowed; only I/O, environment or
    working-directory-dependent work is banned (the original banned any module-level `Path()`).
  - The LBYL guidance is reduced to "don't use exceptions for routine branching."
  - Dagster resources are named as the preferred way to supply clients to assets.
- Removed links to the `/dagster-best-practices` and `/dg` skills, which no longer exist.
