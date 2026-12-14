import asyncio
from pathlib import Path
import pytest
from fastmcp import Client
from mcp.types import TextContent, TextResourceContents

from mcp_db_explorer.seed_db import seed_database
from mcp_db_explorer.server import mcp


@pytest.fixture(scope="function")
async def temp_db(tmp_path: Path) -> str:
    """Create and seed a temporary database for testing."""
    db_path = tmp_path / "test.db"

    # Seed the database
    await seed_database(db_path)

    return str(db_path.resolve())


@pytest.fixture(scope="function")
async def configured_mcp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, temp_db: str) -> None:
    """Configure DB_URL environment variable for testing."""
    # Set environment variable - use absolute path from temp_db fixture
    monkeypatch.setenv("DB_URL", temp_db)


class TestServerResources:
    """Tests for MCP server resources."""

    @pytest.mark.asyncio
    async def test_db_schema_resource(self, configured_mcp: None) -> None:
        """Test that db://schema resource returns valid schema JSON."""
        async with Client(mcp) as client:
            # Read the schema resource
            result = await client.read_resource("db://schema")

            # Should return a list of content items, get the first one's text
            assert result is not None and len(result) > 0
            first_block = result[0]
            assert isinstance(first_block, TextResourceContents)

            for expected in ("customers", "orders"):
                assert expected in first_block.text


class TestServerTools:
    """Tests for MCP server tools."""

    @pytest.mark.asyncio
    async def test_list_tables(self, configured_mcp: None) -> None:
        """Test that list_tables returns table info."""
        async with Client(mcp) as client:
            result = await client.call_tool("list_tables")

            # Should return a list of content items, get the first one's text
            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            import json
            tables = json.loads(content_item.text)

            assert isinstance(tables, list)
            assert len(tables) >= 1
            assert "table_name" in tables[0]
            assert "row_count" in tables[0]

    @pytest.mark.asyncio
    async def test_run_read_only_query_valid(self, configured_mcp: None) -> None:
        """Test that valid SELECT query executes successfully."""
        async with Client(mcp) as client:
            result = await client.call_tool(
                "run_read_only_query",
                arguments={"sql": "SELECT * FROM customers LIMIT 5"}
            )

            # Should return Markdown table or message about no rows
            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            # Check if we got data or a message about no rows
            assert "No rows returned" in content_item.text or "| id | name | email |" in content_item.text

    @pytest.mark.asyncio
    async def test_run_read_only_query_with_cte(self, configured_mcp: None) -> None:
        """Test that WITH CTE query executes successfully."""
        async with Client(mcp) as client:
            sql = "WITH top_customers AS (SELECT * FROM customers LIMIT 3) SELECT * FROM top_customers"
            result = await client.call_tool(
                "run_read_only_query",
                arguments={"sql": sql}
            )

            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            # Check if we got data or a message about no rows
            assert "No rows returned" in content_item.text or "| id | name | email |" in content_item.text

    @pytest.mark.asyncio
    async def test_drop_table_rejected(self, configured_mcp: None) -> None:
        """Test that DROP TABLE is rejected without modifying data."""
        async with Client(mcp) as client:
            # First verify customers table exists
            result = await client.call_tool("list_tables")
            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            tables = __import__("json").loads(content_item.text)
            assert any(t["table_name"] == "customers" for t in tables)

            # Try to drop the table - should be rejected
            result = await client.call_tool(
                "run_read_only_query",
                arguments={"sql": "DROP TABLE customers"}
            )

            # Should return error message, not execute
            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            assert "Validation Error" in content_item.text or "Database Error" in content_item.text

            # Verify table still exists
            result = await client.call_tool("list_tables")
            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            tables = __import__("json").loads(content_item.text)
            assert any(t["table_name"] == "customers" for t in tables)

    @pytest.mark.asyncio
    async def test_delete_statement_rejected(self, configured_mcp: None) -> None:
        """Test that DELETE statement is rejected."""
        async with Client(mcp) as client:
            result = await client.call_tool(
                "run_read_only_query",
                arguments={"sql": "DELETE FROM orders WHERE id > 100"}
            )

            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            assert "Validation Error" in content_item.text or "Database Error" in content_item.text

    @pytest.mark.asyncio
    async def test_insert_statement_rejected(self, configured_mcp: None) -> None:
        """Test that INSERT statement is rejected."""
        async with Client(mcp) as client:
            result = await client.call_tool(
                "run_read_only_query",
                arguments={
                    "sql": "INSERT INTO customers (name, email) VALUES ('Test', 'test@test.com')"}
            )

            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            assert "Validation Error" in content_item.text or "Database Error" in content_item.text

    @pytest.mark.asyncio
    async def test_update_statement_rejected(self, configured_mcp: None) -> None:
        """Test that UPDATE statement is rejected."""
        async with Client(mcp) as client:
            result = await client.call_tool(
                "run_read_only_query",
                arguments={
                    "sql": "UPDATE customers SET email = 'new@test.com' WHERE id = 1"}
            )

            assert result is not None and len(result.content) > 0
            content_item = result.content[0]
            assert isinstance(content_item, TextContent)
            assert "Validation Error" in content_item.text or "Database Error" in content_item.text
