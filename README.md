# Read-Only SQLite/Postgres MCP Server

## Overview & Capabilities

- **MCP Primitives**:
  - `db://schema` resource: Returns database schema information
  - `list_tables` tool: Lists all available tables
  - `run_read_only_query` tool: Executes read-only SQL queries
  - `analyze_table_trends` prompt: Analyzes table data trends

- **Built-in Guardrails**:
  - SQL keyword/statement validation (blocks DDL/DML)
  - Row-limit clamping (max 100 rows default, configurable)
  - Read-only database connections enforced

## Quickstart (Local Setup & Sample Data)

1. **Install dependencies and sync environment:**
   ```bash
   uv sync
   ```

2. **Seed the local SQLite database:**
   ```bash
   uv run python -m mcp_db_explorer.seed_db
   ```
   
   Verify row counts were seeded:
   ```bash
   uv run python -c "import asyncio; from mcp_db_explorer.db import get_adapter, SQLiteAdapter; adapter = SQLiteAdapter('sample_store.db'); async def check(): schema = await adapter.get_schema(); print(schema); return schema; asyncio.run(check())"
   ```

3. **Run the test suite:**
   ```bash
   uv run pytest -v
   ```

4. **Launch MCP Inspector:**
   ```bash
   uv run fastmcp dev inspector src/mcp_db_explorer/server.py:mcp
   ```

   In the Inspector, you can:
   - View the `db://schema` resource for database schema information
   - Use `list_tables` tool to see all available tables
   - Run read-only queries with `run_read_only_query`
   - Analyze table trends with `analyze_table_trends` prompt

