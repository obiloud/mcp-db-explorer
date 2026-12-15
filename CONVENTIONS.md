# Coding Conventions

## General
- Write strict, explicit type annotations on all function signatures and return values.
- Prefer small, pure functions and immutable data structures over mutating state in place.
- Do not add explanatory comments for obvious code; only comment non-obvious invariants or edge cases.

## Python (uv / pytest)
- Target Python 3.12+ syntax (`X | None` instead of `Optional[X]`, built-in `list`/`dict` generics).
- Use `pathlib.Path` instead of `os.path`.
- Write `pytest` tests as plain functions using `assert` (no `unittest.TestCase` classes).

## Editing & Output Rules
- Keep SEARCH/REPLACE blocks minimal with 2–3 lines of exact surrounding context.
- Never truncate existing functions or insert placeholder comments like `# ... existing code ...`.