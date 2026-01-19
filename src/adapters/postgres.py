"""PostgreSQL adapter for simple SQL execution."""

import asyncio
import os
from typing import Any, Callable, Optional

from .base import BaseAdapter, QueryResult

try:
    import psycopg  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    psycopg = None


class PostgresAdapter(BaseAdapter):
    """Minimal PostgreSQL adapter using psycopg (sync) wrapped in threads."""

    def __init__(self, dsn: Optional[str] = None):
        self.dsn = dsn or os.environ.get("POSTGRES_DSN")

    @property
    def platform_name(self) -> str:
        return "postgres"

    def get_templates(self) -> dict[str, dict[str, Any]]:
        return {
            "select": {
                "description": "Run a SELECT statement",
                "keywords": ["select", "query", "fetch"],
                "sql": "SELECT 1",
                "parameters": {},
            }
        }

    def get_schema(self) -> dict[str, Any]:
        return {
            "env": "POSTGRES_DSN=postgresql://user:pass@host:5432/db",
            "notes": "Requires psycopg; install with pip install -e .[db]",
        }

    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        # If explicit SQL provided, honor it
        if "sql" in context:
            return context["sql"]

        text = intent.lower()
        table = context.get("table", "public.table")

        if "list tables" in text or "show tables" in text:
            return "SELECT table_schema, table_name FROM information_schema.tables WHERE table_type='BASE TABLE' ORDER BY table_schema, table_name;"

        if "count" in text and " from " not in text:
            return f"SELECT COUNT(*) AS count FROM {table};"

        if ("top" in text or "limit" in text) and " from " not in text:
            limit = context.get("limit", 10)
            return f"SELECT * FROM {table} LIMIT {limit};"

        if "columns" in text or "schema" in text:
            return (
                "SELECT column_name, data_type, is_nullable "
                "FROM information_schema.columns "
                f"WHERE table_name = '{table.split('.')[-1]}' "
                f"AND table_schema = '{table.split('.')[0]}' "
                "ORDER BY ordinal_position;"
            )

        # Fallback: treat the intent as raw SQL
        return intent

    async def execute_query(self, query: str) -> QueryResult:
        if psycopg is None:
            return QueryResult(
                success=False,
                data=None,
                error="psycopg not installed. Install with: pip install -e .[db]",
                query=query,
                platform=self.platform_name,
            )
        if not self.dsn:
            return QueryResult(
                success=False,
                data=None,
                error="POSTGRES_DSN not set",
                query=query,
                platform=self.platform_name,
            )

        def _run_sql(sql: str):
            with psycopg.connect(self.dsn) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    if cur.description:
                        cols = [c[0] for c in cur.description]
                        rows = cur.fetchall()
                        return {"columns": cols, "rows": rows}
                    conn.commit()
                    return {"rows_affected": cur.rowcount}

        try:
            data = await asyncio.to_thread(_run_sql, query)
            return QueryResult(success=True, data=data, query=query, platform=self.platform_name)
        except Exception as e:  # pragma: no cover - runtime errors
            return QueryResult(
                success=False,
                data=None,
                error=str(e),
                query=query,
                platform=self.platform_name,
            )
