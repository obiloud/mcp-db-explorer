# Project Coding Conventions

## Tooling & Environment
- Manage all dependencies, scripts, and execution exclusively through `uv` (`uv run pytest`, `uv run ruff check`, `uv run ruff format`). Never suggest `pip`, `poetry`, or `python -m` directly.
- Target Python 3.12+ syntax: use built-in generics (`list[str]`, `dict[str, Any]`) and union operators (`str | None`) instead of `typing.List`, `typing.Dict`, or `typing.Optional`.
- Use `pathlib.Path` for all filesystem paths; never use `os.path`.

## Strict Typing & Data Modeling
- Add complete parameter and return type annotations on every function, method, and fixture.
- Avoid `Any` unless interfacing with untyped third-party libraries; narrow types explicitly before use.
- Model structured inputs, outputs, and configuration with `pydantic.BaseModel` or `dataclasses` (`frozen=True, slots=True` for immutable internal state).
- Raise specific domain exceptions rather than returning error tuples or silent `None` values on failure.

## MCP Server Architecture
- Keep MCP `@mcp.tool()` and `@mcp.resource()` handlers thin: validate inputs via typed parameters or Pydantic models, delegate business/database logic to pure service functions, and return structured, deterministic data.
- Write clear, concise docstrings and `Field(description=...)` annotations on every MCP tool and parameter—LLMs rely on these schemas to invoke tools accurately.
- Never write debug output or logs to `stdout` (which corrupts the MCP stdio JSON-RPC transport); log exclusively to `stderr` or Python's `logging` module configured for `stderr`.
- Enforce read-only safety guards on database queries where applicable, and parameterize all SQL queries—never interpolate user input into query strings.

## Ruff Formatting & Linting
- Follow Ruff defaults: 88-character line length, double quotes for strings, and sorted imports (`I` rules).
- Keep functions small, cohesive, and single-purpose; avoid deep nesting via early returns.
- Do not add redundant comments explaining obvious code; document only non-obvious invariants, protocol constraints, or edge cases.

## Testing (`pytest`)
- Write tests as standalone `test_*` functions using plain `assert` statements (no `unittest.TestCase` subclasses).
- Use `pytest` fixtures (`tmp_path`, `monkeypatch`) for test isolation and temporary SQLite/DB state.
- Cover both valid tool invocations and edge/error cases (invalid inputs, empty results, connection/query failures).

## Aider Edit Discipline
- Emit minimal `SEARCH/REPLACE` blocks with 2–3 lines of exact surrounding context.
- Never truncate existing functions or insert placeholder comments such as `# ... existing code ...`.