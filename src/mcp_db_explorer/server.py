import os
from typing import Any

from fastmcp import FastMCP, Client

from mcp_db_explorer.db import get_schema, execute_read_only
from mcp_db_explorer.guardrails import validate_read_only_sql, enforce_row_limit, format_rows_markdown


mcp = FastMCP(name="Read-Only DB Explorer")


@mcp.resource("db://schema")
async def db_schema_resource() -> str:
    """Resource that returns the database schema as JSON."""
    schema = await get_schema()
    import json
    return json.dumps(schema, indent=2)


@mcp.tool(name="list_tables")
async def list_tables() -> list[dict[str, Any]]:
    """List all tables in the database with their row counts."""
    schema = await get_schema()
    
    result = []
    for table_name in schema["tables"]:
        result.append({
            "table_name": table_name,
            "row_count": schema["row_counts"].get(table_name, 0)
        })
    
    return result


@mcp.tool(name="run_read_only_query")
async def run_read_only_query(
    sql: str,
    max_rows: int = 100
) -> str:
    """Execute a read-only SQL query and return results as Markdown table."""
    try:
        validated_sql = validate_read_only_sql(sql)
        limited_sql = enforce_row_limit(validated_sql, max_rows)
        column_names, rows = await execute_read_only(limited_sql, max_rows)
        markdown_table = format_rows_markdown(column_names, rows)
        
        return markdown_table
        
    except ValueError as e:
        return f"❌ Validation Error: {e}"
    except RuntimeError as e:
        return f"❌ Database Error: {e}"
    except Exception as e:
        return f"❌ Unexpected Error: {type(e).__name__}: {e}"


@mcp.prompt(name="analyze_table_trends")
async def analyze_table_trends(table_name: str) -> str:
    """Prompt to analyze trends and patterns in a specific table."""
    return f"""
    Analyze trends and patterns in the '{table_name}' table.
    
    Steps:
    1. First, inspect the db://schema resource to understand the table structure
       - Check column names, types, and primary keys
    
    2. Query summary metrics for this table:
       - Total row count
       - Sample of first 10 rows
       - Any aggregate calculations (COUNT, AVG, SUM, etc.)
    
    3. Look for anomalies or interesting patterns:
       - Outliers in numeric columns
       - Missing values in key fields
       - Temporal patterns if date columns exist
       - Distribution analysis
    
    4. Provide actionable insights:
       - What trends are visible?
       - Are there any data quality issues?
       - What recommendations would you make?
    
    Remember to keep your analysis focused and concise.
    """


def main() -> None:
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
