import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from itertools import islice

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

        conn = None
        try:
            conn = await aiosqlite.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
            await conn.execute("PRAGMA foreign_keys=OFF")

            tables = []
            columns = {}
            types = {}
            primary_keys = {}
            row_counts = {}
            foreign_keys = {}

            cursor = await conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            for (table_name,) in await cursor.fetchall():
                tables.append(table_name)

                cursor = await conn.execute(f"PRAGMA table_info({table_name})")
                col_info = []
                pk_info = []
                for row in await cursor.fetchall():
                    _cid, name, typ, _notnull, _dflt_val, pk = row
                    col_info.append(name)
                    if typ:
                        types[f"{table_name}.{name}"] = typ
                    if pk:
                        pk_info.append(name)

                columns[table_name] = col_info
                primary_keys[table_name] = pk_info

                cursor = await conn.execute(f"SELECT COUNT(*) FROM {table_name}")
                count_row = await cursor.fetchone()
                row_counts[table_name] = count_row[0] if count_row is not None else 0

                # Get foreign key information for this table
                fk_cursor = await conn.execute(f"PRAGMA foreign_key_list({table_name})")
                fk_rows = await fk_cursor.fetchall()
                foreign_keys[table_name] = []
                for fk_row in fk_rows:
                    # PRAGMA foreign_key_list returns: id, seq, table, from, to, on_update, on_delete, match
                    _fk_id, _seq, target_table, from_col, to_col, _on_update, _on_delete, _match = fk_row
                    foreign_keys[table_name].append({
                        "column": from_col,
                        "target_table": target_table,
                        "target_column": to_col
                    })

            return {
                "tables": tables,
                "columns": columns,
                "types": types,
                "primary_keys": primary_keys,
                "row_counts": row_counts,
                "foreign_keys": foreign_keys
            }
        except aiosqlite.Error as e:
            raise RuntimeError(f"Failed to get schema: {e}")
        finally:
            if conn is not None:
                await conn.close()

    async def execute_read_only(self, sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
        if aiosqlite is None:
            raise RuntimeError(
                "aiosqlite is not installed. Install with: pip install aiosqlite")

        conn = None
        try:
            conn = await aiosqlite.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
            await conn.execute("PRAGMA query_only=ON")

            cursor = await conn.execute(sql)
            column_names = [desc[0] for desc in cursor.description]
            rows = await cursor.fetchall()

            # Enforce max_rows limit consistently
            limit = max(0, max_rows)
            rows = [row for row in islice(rows, limit)]

            return column_names, [tuple(row) for row in rows]

        except aiosqlite.Error as e:
            raise RuntimeError(f"Query execution failed: {e}")
        finally:
            if conn is not None:
                await conn.close()


class PostgreSQLAdapter(DatabaseAdapter):
    """PostgreSQL read-only adapter using asyncpg."""

    def __init__(self, db_url: str) -> None:
        self.db_url = db_url

    async def get_schema(self) -> dict[str, Any]:
        if asyncpg is None:
            raise RuntimeError(
                "asyncpg is not installed. Install with: pip install asyncpg")

        conn = None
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
            foreign_keys = {}

            for table_name in tables:
                # Properly quote and escape table name for SQL identifier
                escaped_table_name = table_name.replace('"', '""')
                quoted_table_name = f'"{escaped_table_name}"'

                col_query = """
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_name = $1 AND table_schema = 'public'
                    ORDER BY ordinal_position
                """
                cursor = await conn.fetch(col_query, table_name)
                columns[table_name] = [row["column_name"] for row in cursor]

                for row in cursor:
                    type_key = f"{table_name}.{row['column_name']}"
                    types[type_key] = row["data_type"]

                pk_query = """
                    SELECT column_name 
                    FROM information_schema.key_column_usage
                    WHERE table_name = $1 AND table_schema = 'public'
                    AND constraint_name IN (
                        SELECT constraint_name 
                        FROM information_schema.table_constraints 
                        WHERE table_name = $2 AND constraint_type = 'PRIMARY KEY'
                    )
                """
                cursor = await conn.fetch(pk_query, table_name, table_name)
                primary_keys[table_name] = [row["column_name"]
                                            for row in cursor]

                count_query = f"SELECT COUNT(*) FROM {quoted_table_name}"
                cursor = await conn.fetch(count_query)
                row_counts[table_name] = cursor[0]["count"]

                # Get foreign key information using parameterized query
                fk_query = """
                    SELECT 
                        tc.table_name, 
                        kcu.column_name, 
                        ccu.table_name AS foreign_table_name,
                        ccu.column_name AS foreign_column_name 
                    FROM information_schema.table_constraints AS tc 
                    JOIN information_schema.key_column_usage AS kcu ON tc.constraint_name = kcu.constraint_name
                    JOIN information_schema.constraint_column_usage AS ccu ON ccu.constraint_name = tc.constraint_name
                    WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public' AND tc.table_name = $1
                    ORDER BY ordinal_position
                """
                cursor = await conn.fetch(fk_query, table_name)
                foreign_keys[table_name] = []
                for fk_row in cursor:
                    foreign_keys[table_name].append({
                        "column": fk_row["column_name"],
                        "target_table": fk_row["foreign_table_name"],
                        "target_column": fk_row["foreign_column_name"]
                    })

            return {
                "tables": tables,
                "columns": columns,
                "types": types,
                "primary_keys": primary_keys,
                "row_counts": row_counts,
                "foreign_keys": foreign_keys
            }
        except asyncpg.exceptions.PostgresError as e:
            raise RuntimeError(f"Failed to get schema: {e}")
        finally:
            if conn is not None:
                await conn.close()

    async def execute_read_only(self, sql: str, max_rows: int = 100) -> tuple[list[str], list[tuple[Any, ...]]]:
        if asyncpg is None:
            raise RuntimeError(
                "asyncpg is not installed. Install with: pip install asyncpg")

        conn = None
        try:
            conn = await asyncpg.connect(self.db_url)
            await conn.execute("SET TRANSACTION READ ONLY")

            rows = list(await conn.fetch(sql))

            # Extract column names from the first row's keys if rows exist, otherwise empty list
            if rows and len(rows) > 0:
                column_names = list(rows[0].keys())
            else:
                column_names = []

            # Enforce max_rows limit
            rows = rows[:max_rows]

        except asyncpg.exceptions.PostgresError as e:
            raise RuntimeError(f"Query execution failed: {e}")
        finally:
            if conn is not None:
                await conn.close()

        return column_names, [tuple(row) for row in rows]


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
