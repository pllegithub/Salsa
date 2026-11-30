# Review Checklist

**Read when:** doing a final pass on Python changes before committing.

## Failures

- [ ] No `except: pass`, and no `except Exception` without logging at a real boundary.
- [ ] No silent fallback: a failed LLM call, lookup or parse raises (or returns a result that is
      clearly marked as a fallback and logged).
- [ ] Every `raise` inside an `except` uses `from e` or `from None`.
- [ ] Caught exceptions are specific types.
- [ ] Routine branching uses checks (`in`, `.get()`), not exceptions.

## Import time

- [ ] No clients, connections, file or config loading, or env-var reads at module level.
- [ ] Shared clients are created lazily (`@cache` function or a Dagster resource).
- [ ] Imports are module-level and absolute; any inline import has a stated reason.
- [ ] No new re-exports or `__all__` creating a second import path.

## Files and processes

- [ ] `pathlib.Path` throughout, no `os.path`.
- [ ] Every text read or write passes `encoding="utf-8"`.
- [ ] Every `subprocess.run` sets `check=` explicitly.

## Signatures and classes

- [ ] Public functions are type-annotated with modern syntax (`X | None`, `list[str]`).
- [ ] Functions with 5+ parameters make everything after the first keyword-only.
- [ ] No default that silently picks behavior the caller should decide. Config and tunable
      defaults are fine.
- [ ] Properties and magic methods do no I/O and no expensive work.
- [ ] Nesting is 4 levels or fewer.

## Scope

- [ ] No backward-compatibility shims or legacy flags unless requested.
- [ ] No parameters, options or tests for features that don't exist yet.
