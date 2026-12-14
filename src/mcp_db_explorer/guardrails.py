from typing import Any
import re


def validate_read_only_sql(sql: str) -> str:
    """Validate that SQL is a read-only SELECT query."""
    if not sql or not sql.strip():
        raise ValueError("SQL query cannot be empty")

    # Strip trailing semicolons and whitespace
    sql = sql.strip().rstrip(';').strip()

    if not sql:
        raise ValueError("SQL query cannot be empty")

    # Check for stacked statements (multiple with ;)
    if sql.count(';') > 0:
        raise ValueError(
            "Stacked statements detected. Only single SELECT/WITH queries allowed.")

    # Reject non-SELECT statements
    upper_sql = sql.upper()
    if not (upper_sql.startswith('SELECT') or upper_sql.startswith('WITH')):
        raise ValueError(
            f"Query must start with SELECT or WITH, but got: {sql[:50]}...")

    # Check for dangerous patterns
    dangerous_patterns = [
        r'\bINSERT\b',
        r'\bUPDATE\b',
        r'\bDELETE\b',
        r'\bDROP\b',
        r'\bALTER\b',
        r'\bTRUNCATE\b',
        r'\bCREATE\b',
        r'\bREPLACE\b',
        r'\bATTACH\b',
        r'\bPRAGMA\b',
        r'\bGRANT\b',
        r'\bREVOKE\b',
    ]

    for pattern in dangerous_patterns:
        if re.search(pattern, upper_sql):
            raise ValueError(
                f"Write/DDL operation detected and blocked: {pattern}")

    return sql


def enforce_row_limit(sql: str, max_rows: int = 100) -> str:
    """Enforce row limit on read-only queries."""
    if max_rows < 1:
        max_rows = 1
    elif max_rows > 500:
        max_rows = 500

    # Check if LIMIT already exists in the query
    upper_sql = sql.upper()
    if 'LIMIT' in upper_sql:
        return sql

    # Add LIMIT clause
    sql = sql.strip()
    if not sql.endswith(';'):
        sql += f" LIMIT {max_rows}"
    else:
        sql = sql.rstrip(';') + f" LIMIT {max_rows}"

    return sql


def format_rows_markdown(columns: list[str], rows: list[tuple[Any, ...]]) -> str:
    """Format query results as a clean Markdown table."""
    if not rows:
        return "No rows returned."

    header = "| " + " | ".join(columns) + " |"
    separator = "| " + " | ".join(["---"] * len(columns)) + " |"

    data_rows = []
    for row in rows:
        formatted_values = []
        for value in row:
            if value is None:
                formatted_values.append("NULL")
            elif isinstance(value, str):
                escaped = value.replace("\\", "\\\\").replace(
                    "|", "\\|").replace('"', '\\"')
                formatted_values.append(f'"{escaped}"')
            else:
                formatted_values.append(str(value))
        data_rows.append("| " + " | ".join(formatted_values) + " |")

    return "\n".join([header, separator] + data_rows)
