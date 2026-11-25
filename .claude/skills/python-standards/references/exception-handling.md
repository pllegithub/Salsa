# Exception Handling

**Read when:** writing any `try/except`, wrapping a third-party or LLM API, choosing `from e` vs
`from None`, or parsing user or model output.

## Default: let it bubble

Most code should not catch anything. An exception that reaches an error boundary carries its full
traceback; one caught and hidden halfway up does not.

## When catching is right

### 1. Error boundaries

The outermost layer, such as a CLI command, an API handler or the top of a job, turns an exception
into a clean error for the user. Log it or report it there; don't hide it.

```python
@click.command("recommend")
def recommend(store_id: str) -> None:
    try:
        run_recommendations(store_id)
    except InventoryUnavailableError as e:
        click.echo(f"Error: inventory for {store_id} is unavailable: {e}", err=True)
        raise SystemExit(1) from e
```

### 2. The call itself is the only reliable test

Some failures can only be found by trying: parsing, and APIs with no cheap pre-check. Keep the
`try` block small and catch the specific exception.

Use the real parser rather than a hand-rolled pre-check. `str.isdigit()` and homemade date
checks reject valid input and accept invalid input.

```python
from collections.abc import Callable


def try_parse[T](parse: Callable[[str], T], value: str, default: T) -> T:
    """Parse value with parse, returning default on ValueError."""
    try:
        return parse(value)
    except ValueError:
        return default


quantity = try_parse(int, raw_quantity, 0)
```

(`def f[T](...)` needs Python 3.12+. On older versions use `T = TypeVar("T")`.)

Only return a default when a missing value is a normal case. If bad input means something is
broken upstream, raise instead.

### 3. Adding context before re-raising

```python
try:
    recipe = RecipeSchema.model_validate_json(llm_output)
except ValidationError as e:
    raise ValueError(f"Model returned a recipe that doesn't match the schema: {e}") from e
```

## Chaining: `from e` vs `from None`

Inside an `except` block, always chain explicitly (ruff rule B904).

- `raise X(...) from e` keeps the original traceback. Use this almost always.
- `raise X(...) from None` drops it, only when the original exception is truly noise to the
  caller (for example, you've turned a `KeyError` into a clearer `ValueError` that says everything).

```python
# WRONG: original traceback lost, and B904 flags it
try:
    load_inventory(path)
except OSError:
    raise InventoryUnavailableError(path)

# CORRECT
try:
    load_inventory(path)
except OSError as e:
    raise InventoryUnavailableError(path) from e
```

## Anti-patterns

### Silent swallowing

```python
# WRONG
try:
    enrich_with_nutrition(items)
except Exception:
    pass

# CORRECT: let it fail, or at a real boundary log it
try:
    enrich_with_nutrition(items)
except NutritionApiError as e:
    logger.warning("Nutrition enrichment skipped: %s", e)
```

The second form is acceptable only when skipping enrichment is a real, intended product
behavior. Otherwise let it raise.

### Silent fallback

This matters most in an LLM app, because a fallback produces output that looks valid.

```python
# WRONG: the user gets generic picks and nobody knows the model call failed
def recommend(items: list[Item]) -> list[Recommendation]:
    try:
        return llm_recommend(items)
    except Exception:
        return top_sellers(items)


# CORRECT: failure is visible; if a fallback is a product decision, make it explicit and logged
def recommend(items: list[Item]) -> list[Recommendation]:
    return llm_recommend(items)
```

If the product really should fall back, catch the specific error, log it, and mark the result
(for example `source="fallback"`) so it can be told apart from a real recommendation.
