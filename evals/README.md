# evals

Evaluations for the LLM summaries: a hand-picked golden set, code-based checks (faithfulness to the
fact sheet, action consistency, no invented stockouts, length), an LLM judge, and a comparison
against the template fallback. Results go in `results.md`.

Like tests, evals run against the `salsa` package rather than ship with it, so they live outside
`src/`.

Status: **planned**.
