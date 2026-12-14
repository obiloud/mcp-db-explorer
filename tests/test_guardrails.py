import pytest
from mcp_db_explorer.guardrails import (
    validate_read_only_sql,
    enforce_row_limit,
    format_rows_markdown
)


class TestValidateReadOnlySQL:
    """Tests for validate_read_only_sql function."""

    def test_valid_select_query(self) -> None:
        """Valid SELECT query should pass through unchanged."""
        sql = "SELECT * FROM customers"
        result = validate_read_only_sql(sql)
        assert result == "SELECT * FROM customers"

    def test_valid_with_cte(self) -> None:
        """WITH CTE queries should be allowed."""
        sql = "WITH top_customers AS (SELECT * FROM customers LIMIT 5) SELECT * FROM top_customers"
        result = validate_read_only_sql(sql)
        assert result == sql

    def test_trailing_semicolon_stripped(self) -> None:
        """Trailing semicolons should be stripped."""
        sql = "SELECT * FROM customers;"
        result = validate_read_only_sql(sql)
        assert result == "SELECT * FROM customers"

    def test_empty_string_rejected(self) -> None:
        """Empty string should raise ValueError."""
        with pytest.raises(ValueError, match="SQL query cannot be empty"):
            validate_read_only_sql("")

    def test_whitespace_only_rejected(self) -> None:
        """Whitespace-only string should raise ValueError."""
        with pytest.raises(ValueError, match="SQL query cannot be empty"):
            validate_read_only_sql("   \n\t  ")

    def test_drop_statement_rejected(self) -> None:
        """DROP statements should be rejected."""
        sql = "DROP TABLE customers"
        with pytest.raises(ValueError, match="Query must start"):
            validate_read_only_sql(sql)

    def test_delete_statement_rejected(self) -> None:
        """DELETE statements should be rejected."""
        sql = "DELETE FROM orders WHERE id > 100"
        with pytest.raises(ValueError, match="Query must start"):
            validate_read_only_sql(sql)

    def test_insert_statement_rejected(self) -> None:
        """INSERT statements should be rejected."""
        sql = "INSERT INTO products (name) VALUES ('test')"
        with pytest.raises(ValueError, match="Query must start"):
            validate_read_only_sql(sql)

    def test_update_statement_rejected(self) -> None:
        """UPDATE statements should be rejected."""
        sql = "UPDATE customers SET email = 'new@test.com' WHERE id = 1"
        with pytest.raises(ValueError, match="Query must start"):
            validate_read_only_sql(sql)

    def test_pragma_statement_rejected(self) -> None:
        """PRAGMA statements should be rejected."""
        sql = "PRAGMA foreign_keys=ON"
        with pytest.raises(ValueError, match="Query must start"):
            validate_read_only_sql(sql)

    def test_stacked_statements_rejected(self) -> None:
        """Stacked statements (multiple with ;) should be rejected."""
        sql = "SELECT * FROM customers; SELECT * FROM products"
        with pytest.raises(ValueError, match="Stacked statements detected"):
            validate_read_only_sql(sql)


class TestEnforceRowLimit:
    """Tests for enforce_row_limit function."""

    def test_default_max_rows(self) -> None:
        """Default max_rows should be 100."""
        sql = "SELECT * FROM customers"
        result = enforce_row_limit(sql)
        assert "LIMIT 100" in result

    def test_explicit_max_rows(self) -> None:
        """Explicit max_rows should be used."""
        sql = "SELECT * FROM products"
        result = enforce_row_limit(sql, max_rows=50)
        assert "LIMIT 50" in result

    def test_max_rows_below_one_clamped(self) -> None:
        """Values below 1 should be clamped to 1."""
        sql = "SELECT * FROM orders"
        result = enforce_row_limit(sql, max_rows=0)
        assert "LIMIT 1" in result

    def test_max_rows_above_500_clamped(self) -> None:
        """Values above 500 should be clamped to 500."""
        sql = "SELECT * FROM customers"
        result = enforce_row_limit(sql, max_rows=1000)
        assert "LIMIT 500" in result


class TestFormatRowsMarkdown:
    """Tests for format_rows_markdown function."""

    def test_empty_rows_returns_message(self) -> None:
        """Empty rows should return 'No rows returned.'"""
        columns = ["id", "name"]
        rows = []
        result = format_rows_markdown(columns, rows)
        assert "No rows returned" in result

    def test_single_row_formatting(self) -> None:
        """Single row should be formatted correctly."""
        columns = ["id", "name", "email"]
        rows = [(1, "Alice", "alice@example.com")]
        result = format_rows_markdown(columns, rows)

        assert "| id | name | email |" in result
        assert "---" in result
        assert '| 1 | "Alice" | "alice@example.com" |' in result

    def test_multiple_rows_formatting(self) -> None:
        """Multiple rows should be formatted correctly."""
        columns = ["id", "name"]
        rows = [
            (1, "Alice"),
            (2, "Bob"),
            (3, "Carol")
        ]
        result = format_rows_markdown(columns, rows)

        assert "| id | name |" in result
        assert '| 1 | "Alice" |' in result
        assert '| 2 | "Bob" |' in result
        assert '| 3 | "Carol" |' in result

    def test_null_values_formatted(self) -> None:
        """NULL values should be formatted as 'NULL'."""
        columns = ["id", "name"]
        rows = [(1, None), (2, "Bob")]
        result = format_rows_markdown(columns, rows)

        assert '| 1 | NULL |' in result

    def test_string_with_special_chars_escaped(self) -> None:
        """Strings with pipes and quotes should be escaped."""
        columns = ["name"]
        rows = [("Alice's \"quote\" | pipe",)]
        result = format_rows_markdown(columns, rows)

        assert '"' in result  # Escaped quotes
        assert "\\|" in result  # Escaped pipe
