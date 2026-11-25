---
name: python-standards
description:
  Python coding standards for this repo. Use when writing, reviewing, or refactoring any Python
  here: exception handling, module-level code and imports, pathlib and file I/O, function
  signatures, or a final review before committing. General Python only; for Dagster APIs and
  patterns use the dagster-expert skill.
---

# Python Standards

Rules for writing Python in this repo. They target the mistakes coding agents make most often:
hiding failures, doing work at import time, and keeping code nobody asked for.

Adapted from Dagster's `dignified-python` skill. See [NOTICE.md](./NOTICE.md).

## Core rules (always apply)

### Failures must be visible

- **Let exceptions bubble up by default.** Catch only at an error boundary (CLI entry point, API
  handler, the top of a job), to add context before re-raising, or when the call itself is the
  only reliable test (parsing, a third-party API with no pre-check).
- **Never swallow an exception silently.** No bare `except: pass`. If you catch at a boundary,
  log it.
- **Never fall back silently.** If the LLM call, the inventory lookup or a parse fails, raise.
  Don't return a generic or empty result that looks like success.
- **Chain re-raises**: `raise NewError(...) from e`, or `from None` when the original is truly
  irrelevant.
- **Catch specific exception types**, not `Exception`, except at a logged error boundary.
- **Don't use exceptions for routine branching.** Use `key in mapping` or `mapping.get(key, default)`
  rather than catching `KeyError`.

### No work at import time

Module-level code runs on import, and Dagster imports your modules to load definitions. Every
`dg dev`, `dg check` and test run pays for (or breaks on) import-time work.

- No network clients, database connections, config or file loading, or env-var reads at module
  level.
- Create clients and resources inside functions, or in a `@functools.cache` function, or (for
  Dagster) as a resource. Check `dagster-expert` for the resource pattern.
- Static constants are fine: `MAX_ITEMS = 50`, `SUPPORTED_UNITS = frozenset({"kg", "lb"})`.

### Imports

- Imports at module level, absolute (`from salsa.inventory import load_items`), no relative imports.
- Inline imports only to break a circular import, under `TYPE_CHECKING`, or for a measured heavy
  import (note the measured cost in a comment).
- One canonical import path per symbol. Don't re-export through `__init__.py`.

### Files and paths

- `pathlib.Path`, never `os.path`.
- Always pass `encoding="utf-8"` to `read_text`, `write_text` and `open`. Windows does not
  default to UTF-8.
- `subprocess.run(...)` always sets `check=` explicitly (`check=True` unless you inspect
  `returncode` yourself).

### Functions and classes

- Type-annotate signatures with modern syntax: `X | None`, `list[str]`, `dict[str, int]`. Target
  the version in `pyproject.toml`'s `requires-python`.
- Functions with 5+ parameters: make everything after the first keyword-only (`def f(ctx, *, a, b, ...)`).
- Defaults are fine for configuration and tunables (`dg.Config` fields, Pydantic models, retry
  counts, temperature). Avoid a default when forgetting to pass the value would silently do the
  wrong thing; make the caller choose.
- `@property` and magic methods (`__len__`, `__eq__`, ...) must be cheap. No I/O, no LLM or
  database calls. Use a named method like `fetch_prices()` instead.
- Keep nesting to 4 levels or fewer; extract a helper function instead.

### Scope discipline

- **No backward-compatibility shims.** Change the function and update its callers. Keep an old
  path only if asked to.
- **No speculative code**: no parameters, flags or tests for features that don't exist yet.

## References (read when relevant)

- [Exception handling](./references/exception-handling.md): writing any `try/except`, wrapping a
  third-party or LLM API, choosing `from e` vs `from None`, parsing user or model output.
- [Module design](./references/module-design.md): creating a module, adding module-level code,
  caching a client or config, considering an inline import.
- [Review checklist](./references/checklists.md): final pass before committing Python changes.
