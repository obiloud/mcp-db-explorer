# mcp-db-explorer

A read-only Model Context Protocol (MCP) server built with Python and FastMCP that lets AI assistants inspect database schemas and execute safe, read-only SQL queries over `stdio`.

> **Scope & Security Note:** This repository is a local-first `stdio` reference implementation intended for local development and single-user desktop clients (such as Claude Desktop and Claude Code). It runs as a local child process without OAuth or API keys—database access is controlled entirely via your local environment variables and database user permissions.

---

## Key Features

- **Schema-First Inspection (`db://schema`):** Exposes table definitions, column names, types, primary keys, and foreign-key relationships so the model inspects the real schema instead of guessing column names.
- **Strict Read-Only Enforcement:** Blocks mutating or DDL statements (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `CREATE`, `ATTACH`) at the server layer.
- **Multi-Backend Support via Environment Variables:** Switch between the bundled demo SQLite database, any existing SQLite file with a custom schema, local PostgreSQL, or Dockerized PostgreSQL simply by changing `DB_BACKEND` and `DB_URL`.
- **Clean `stdio` Transport:** Designed for zero-port local integration with Claude Desktop, Claude Code, and MCP Inspector.

---

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** (recommended for isolated dependency and environment execution)
- **Optional:** Docker (if running PostgreSQL in a container) or a local PostgreSQL 15+ instance

---

## Quick Start (Seeded Demo SQLite Database)

1. **Clone and install dependencies:**
    ```bash
    git clone [https://github.com/](https://github.com/)<your-username>/mcp-db-explorer.git
    cd mcp-db-explorer
    uv sync
    ```

2. **Seed the demo store database (optional if `sample_store.db` already exists):**
    ```bash
    uv run python -m mcp_db_explorer.seed
    ```

This creates `sample_store.db` with three related tables (`customers`, `products`, and `orders`) suitable for testing multi-table joins and aggregations.

3. **Test interactively with MCP Inspector:**
  ```bash
  DB_BACKEND=sqlite \
  DB_URL="sqlite:///$(pwd)/sample_store.db" \
  uv run python -m mcp_db_explorer.server
  ```

---

## Configuration Reference

The server reads its database target from two environment variables:

| Variable | Required | Supported Values | Description |
| --- | --- | --- | --- |
| `DB_BACKEND` | Yes | `sqlite`, `postgres` | Selects the database dialect and connection adapter. |
| `DB_URL` | Yes | SQLAlchemy / DB connection URI | Connection string for SQLite file path or PostgreSQL host. |

> **macOS GUI Path Note:** Desktop applications like Claude Desktop do not inherit shell `PATH` exports from `.zshrc` or `.bashrc`. Always use the full path to `uv` (check with `which uv`, e.g., `/opt/homebrew/bin/uv` or `~/.local/bin/uv`) in `claude_desktop_config.json`.

---

## Database Connection Examples

### 1. Demo SQLite Database (`sample_store.db`)

Use this configuration to explore the built-in `customers`, `products`, and `orders` schema:

```json
{
  "mcpServers": {
    "mcp-db-explorer": {
      "command": "/opt/homebrew/bin/uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-db-explorer",
        "python",
        "-m",
        "mcp_db_explorer.server"
      ],
      "env": {
        "DB_BACKEND": "sqlite",
        "DB_URL": "sqlite:////ABSOLUTE/PATH/TO/mcp-db-explorer/sample_store.db"
      }
    }
  }
}

```

*(Note the four slashes `sqlite:////...` for an absolute Unix/macOS file path.)*

---

### 2. Custom / Existing SQLite Database (Any Schema)

You do **not** need to use the demo seed script. Point `DB_URL` at any existing `.db` or `.sqlite` file—`db://schema` dynamically reflects whatever tables, columns, and foreign keys exist in that database:

```json
{
  "mcpServers": {
    "mcp-db-explorer-custom": {
      "command": "/opt/homebrew/bin/uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-db-explorer",
        "python",
        "-m",
        "mcp_db_explorer.server"
      ],
      "env": {
        "DB_BACKEND": "sqlite",
        "DB_URL": "sqlite:////Users/yourname/data/analytics_warehouse.db"
      }
    }
  }
}

```

---

### 3. Local PostgreSQL Instance (With Read-Only Role)

For defense-in-depth, create a dedicated read-only PostgreSQL role so the database itself enforces `SELECT`-only access alongside the MCP server's query validator:

```sql
CREATE ROLE mcp_readonly WITH LOGIN PASSWORD 'change-me-strong-password';
GRANT CONNECT ON DATABASE app_db TO mcp_readonly;
GRANT USAGE ON SCHEMA public TO mcp_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO mcp_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO mcp_readonly;

```

Then point `mcp-db-explorer` at your local PostgreSQL instance:

```json
{
  "mcpServers": {
    "mcp-db-explorer-pg": {
      "command": "/opt/homebrew/bin/uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-db-explorer",
        "python",
        "-m",
        "mcp_db_explorer.server"
      ],
      "env": {
        "DB_BACKEND": "postgres",
        "DB_URL": "postgresql://mcp_readonly:change-me-strong-password@localhost:5432/app_db"
      }
    }
  }
}

```

---

### 4. PostgreSQL Running in Docker

If your database runs inside a local Docker container with port `5432` (or a custom host port like `5433`) published to `localhost`:

1. **Start a local PostgreSQL container (example):**
```bash
docker run -d \
  --name local-pg-demo \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=app_db \
  -p 5433:5432 \
  postgres:16-alpine

```


*(Optional: create the `mcp_readonly` role inside the container via `docker exec -it local-pg-demo psql -U postgres -d app_db`.)*
2. **Connect `mcp-db-explorer` to the mapped host port (`5433`):**
```json
{
  "mcpServers": {
    "mcp-db-explorer-docker-pg": {
      "command": "/opt/homebrew/bin/uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-db-explorer",
        "python",
        "-m",
        "mcp_db_explorer.server"
      ],
      "env": {
        "DB_BACKEND": "postgres",
        "DB_URL": "postgresql://mcp_readonly:change-me-strong-password@127.0.0.1:5433/app_db"
      }
    }
  }
}

```


*(Using `127.0.0.1` instead of `localhost` avoids IPv6 resolution delays on some macOS Docker setups.)*

---

## Client Setup

### Claude Desktop (macOS)

1. Open `~/Library/Application Support/Claude/claude_desktop_config.json` (preserve any existing top-level keys such as `preferences`).
2. Merge one of the `mcpServers` configurations above into the JSON file.
3. Completely quit Claude Desktop (`Cmd + Q`) and reopen it.
4. Open a new chat, click **+ → Connectors**, and verify `mcp-db-explorer` is active.

### Claude Code (Project Scope)

Add a `.mcp.json` file at the root of your project repository (or register via `claude mcp add`):

```json
{
  "mcpServers": {
    "mcp-db-explorer": {
      "type": "stdio",
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/ABSOLUTE/PATH/TO/mcp-db-explorer",
        "python",
        "-m",
        "mcp_db_explorer.server"
      ],
      "env": {
        "DB_BACKEND": "sqlite",
        "DB_URL": "sqlite:////ABSOLUTE/PATH/TO/mcp-db-explorer/sample_store.db"
      }
    }
  }
}

```

Start `claude` in that directory, approve the project MCP server when prompted, and run `/mcp` to confirm `✔ Connected`.

---

## Verification Prompts

Once connected, test both normal schema-first querying and write protection:

* **Schema-first join & aggregation:**
> *"Using mcp-db-explorer, inspect the database schema first, find the top 10 customers by total spend (including order count), and present the result as a clean Markdown table alongside the exact SQL query you ran."*


* **Read-only guardrail check:**
> *"Delete any customers who have zero orders."*
> *(Expected result: the server rejects the `DELETE` statement with a read-only guardrail error without modifying data.)*



---

## Troubleshooting

* **`spawn uv ENOENT` in Claude Desktop:** Replace `"uv"` with the full binary path returned by `which uv` in Terminal.
* **JSON parse / `Unexpected token` errors:** Ensure no application code prints to `stdout`—all diagnostic logging must go to `stderr` so `stdio` JSON-RPC framing stays intact.
* **Inspecting Claude Desktop MCP logs (macOS):**
```bash
tail -n 30 -F ~/Library/Logs/Claude/mcp*.log

```
