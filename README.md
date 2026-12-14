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

