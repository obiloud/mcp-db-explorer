import asyncio
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


try:
    import aiosqlite
except ImportError:
    aiosqlite = None


try:
    import asyncpg
except ImportError:
    asyncpg = None


class DatabaseAdapter(ABC):
    """Async protocol for read-only database operations."""

    @abstractmethod
    async def get_schema(self) -> dict[str, Any]:
        pass

    @abstractmethod
    async def execute_read_only(self, sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
        pass


class SQLiteAdapter(DatabaseAdapter):
    """SQLite read-only adapter using aiosqlite."""

    def __init__(self, db_url: str) -> None:
        # Strip sqlite:/// or sqlite:// prefix
        raw_path = db_url.replace("sqlite:///", "").replace("sqlite://", "")
        
        # Resolve the filesystem path
        db_path = Path(raw_path).expanduser().resolve()
        
        # Check if database file exists
        if not db_path.exists():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")
        
        self.db_path = db_path

    async def get_schema(self) -> dict[str, Any]:
        if aiosqlite is None:
            raise RuntimeError(
                "aiosqlite is not installed. Install with: pip install aiosqlite")

        try:
            conn = await aiosqlite.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
            await conn.execute("PRAGMA foreign_keys=OFF")

            tables = []
            columns = {}
            types = {}
            primary_keys = {}
            row_counts = {}

            cursor = await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            for (table_name,) in await cursor.fetchall():
                tables.append(table_name)

                cursor = await conn.execute(f"PRAGMA table_info({table_name})")
                col_info = []
                pk_info = []
                for row in await cursor.fetchall():
                    cid, name, typ, notnull, dflt_val, pk = row
                    col_info.append(name)
                    if typ:
                        types[f"{table_name}.{name}"] = typ
                    if pk:
                        pk_info.append(name)

                columns[table_name] = col_info
                primary_keys[table_name] = pk_info

                cursor = await conn.execute(f"SELECT COUNT(*) FROM {table_name}")
                row_counts[table_name] = await cursor.fetchone()

            await conn.close()

            return {
                "tables": tables,
                "columns": columns,
                "types": types,
                "primary_keys": primary_keys,
                "row_counts": row_counts
            }
        except Exception as e:
            raise RuntimeError(f"Failed to get schema: {e}")

    async def execute_read_only(self, sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
        if aiosqlite is None:
            raise RuntimeError(
                "aiosqlite is not installed. Install with: pip install aiosqlite")

        try:
            conn = await aiosqlite.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
            await conn.execute("PRAGMA query_only=ON")

            cursor = await conn.execute(sql)
            column_names = [desc[0] for desc in cursor.description]
            rows = await cursor.fetchall()

            rows = [tuple(row) for row in rows]

            await conn.close()

            return column_names, rows

        except Exception as e:
            raise RuntimeError(f"Query execution failed: {e}")


class PostgreSQLAdapter(DatabaseAdapter):
    """PostgreSQL read-only adapter using asyncpg."""

    def __init__(self, db_url: str) -> None:
        self.db_url = db_url

    async def get_schema(self) -> dict[str, Any]:
        if asyncpg is None:
            raise RuntimeError(
                "asyncpg is not installed. Install with: pip install asyncpg")

        try:
            conn = await asyncpg.connect(self.db_url)

            tables_query = """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name
            """
            cursor = await conn.fetch(tables_query)
            tables = [row["table_name"] for row in cursor]

            columns = {}
            types = {}
            primary_keys = {}
            row_counts = {}

            for table_name in tables:
                col_query = f"""
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_name = '{table_name}' AND table_schema = 'public'
                    ORDER BY ordinal_position
                """
                cursor = await conn.fetch(col_query)
                columns[table_name] = [row["column_name"] for row in cursor]

                for row in cursor:
                    type_key = f"{table_name}.{row['column_name']}"
                    types[type_key] = row["data_type"]

                pk_query = f"""
                    SELECT column_name 
                    FROM information_schema.key_column_usage
                    WHERE table_name = '{table_name}' AND table_schema = 'public'
                    AND constraint_name IN (
                        SELECT constraint_name 
                        FROM information_schema.table_constraints 
                        WHERE table_name = '{table_name}' AND constraint_type = 'PRIMARY KEY'
                    )
                """
                cursor = await conn.fetch(pk_query)
                primary_keys[table_name] = [row["column_name"]
                                            for row in cursor]

                count_query = f"SELECT COUNT(*) FROM {table_name}"
                cursor = await conn.fetch(count_query)
                row_counts[table_name] = cursor[0]["count"]

            await conn.close()

            return {
                "tables": tables,
                "columns": columns,
                "types": types,
                "primary_keys": primary_keys,
                "row_counts": row_counts
            }
        except Exception as e:
            raise RuntimeError(f"Failed to get schema: {e}")

    async def execute_read_only(self, sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
        if asyncpg is None:
            raise RuntimeError(
                "asyncpg is not installed. Install with: pip install asyncpg")

        try:
            conn = await asyncpg.connect(self.db_url)
            await conn.execute("SET TRANSACTION READ ONLY")

            cursor = await conn.fetch(sql)
            column_names = [desc[0] for desc in cursor.description]
            rows = cursor

            rows = [tuple(row) for row in rows]

            await conn.close()

            return column_names, rows

        except Exception as e:
            raise RuntimeError(f"Query execution failed: {e}")


def get_adapter(db_url: str) -> DatabaseAdapter:
    """Factory function to create appropriate adapter based on DB_URL."""
    backend = os.getenv("DB_BACKEND", "sqlite")

    if backend == "postgres":
        return PostgreSQLAdapter(db_url)
    else:
        return SQLiteAdapter(db_url)


_adapter: DatabaseAdapter | None = None


async def get_schema() -> dict[str, Any]:
    """Get database schema using the configured adapter."""
    global _adapter
    if _adapter is None:
        db_url = os.getenv("DB_URL", "sqlite:///./sample_store.db")
        _adapter = get_adapter(db_url)
    return await _adapter.get_schema()


async def execute_read_only(sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute a validated read-only SQL query using the configured adapter."""
    global _adapter
    if _adapter is None:
        db_url = os.getenv("DB_URL", "sqlite:///./sample_store.db")
        _adapter = get_adapter(db_url)
    return await _adapter.execute_read_only(sql, max_rows)
