# Module Design

**Read when:** creating a module, adding module-level code, caching a client or config, or
considering an inline import.

## No side effects at import time

Code at module level runs on import. Dagster imports your project's modules to load definitions,
so `dg dev`, `dg check`, the UI and every test run all pay for import-time work, and all of them
break if it fails (for example, a missing API key).

Import-time work also makes tests hard to control and causes circular-import problems.

```python
# WRONG: each of these runs on import
CONFIG = load_config()                                   # file I/O
client = anthropic.Anthropic()                           # client creation, reads env
DB = connect(os.environ["DATABASE_URL"])                 # network, and KeyError if unset
DATA_DIR = Path.cwd() / "data"                           # depends on where the process started
```

### Correct patterns

Defer the work to the first call and cache it:

```python
from functools import cache


@cache
def get_config() -> Config:
    return load_config()


@cache
def get_llm_client() -> anthropic.Anthropic:
    return anthropic.Anthropic()
```

In Dagster code, prefer passing clients into assets as **resources** instead of reaching for a
global. Read the `dagster-expert` skill for the current resource pattern before writing one.

### What's fine at module level

Pure, static values with no I/O, environment or working-directory dependence:

```python
MAX_RECOMMENDATIONS = 10
SUPPORTED_UNITS = frozenset({"g", "kg", "ml", "l", "each"})
PROMPTS_DIR_NAME = "prompts"
```

## Imports

**Default:** module-level, absolute imports.

Inline imports are acceptable only for:

1. **Breaking a circular import.** Restructuring is usually better; leave a comment if you can't.
2. **`TYPE_CHECKING`-only imports** used in annotations:
   ```python
   from typing import TYPE_CHECKING

   if TYPE_CHECKING:
       from salsa.models import Item
   ```
3. **Optional features** that most code paths never use.
4. **A measured heavy import.** Measure it first (for example `python -X importtime -c "import x"`)
   and note the cost in a comment. Don't defer speculatively.

## One canonical import path

Each symbol is imported from where it's defined. Don't re-export through `__init__.py` or add
`__all__` to create a second path. If an entry point really requires a re-export, use the
explicit form `from salsa.core.recs import recommend as recommend`.
