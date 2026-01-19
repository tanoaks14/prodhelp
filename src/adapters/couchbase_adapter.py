"""Couchbase adapter for N1QL queries (optional dependency)."""

import asyncio
import os
from typing import Any, Optional

from .base import BaseAdapter, QueryResult

try:
    from couchbase.auth import PasswordAuthenticator  # type: ignore
    from couchbase.cluster import Cluster  # type: ignore
    from couchbase.options import ClusterOptions  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    Cluster = None


class CouchbaseAdapter(BaseAdapter):
    """Minimal Couchbase query adapter using N1QL."""

    def __init__(
        self,
        connstr: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.connstr = connstr or os.environ.get("COUCHBASE_CONNSTR")
        self.username = username or os.environ.get("COUCHBASE_USERNAME")
        self.password = password or os.environ.get("COUCHBASE_PASSWORD")

    @property
    def platform_name(self) -> str:
        return "couchbase"

    def get_templates(self) -> dict[str, dict[str, Any]]:
        return {
            "n1ql": {
                "description": "Run a N1QL query",
                "keywords": ["select", "n1ql", "query"],
                "sql": "SELECT 1",
                "parameters": {},
            }
        }

    def get_schema(self) -> dict[str, Any]:
        return {
            "env": "COUCHBASE_CONNSTR=couchbase://host; COUCHBASE_USERNAME; COUCHBASE_PASSWORD",
            "notes": "Requires couchbase Python SDK; install with pip install -e .[db]",
        }

    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        if "statement" in context:
            return context["statement"]

        bucket = context.get("bucket", "default")
        text = intent.lower()

        if "count" in text and " from " not in text:
            return f"SELECT COUNT(*) AS count FROM `{bucket}`;"

        if any(k in text for k in ["all", "list", "sample", "preview"]):
            limit = context.get("limit", 10)
            return f"SELECT * FROM `{bucket}` LIMIT {limit};"

        if "where" in text and " from " not in text and "=" in intent:
            # crude parsing of `field=value`
            parts = intent.split("=")
            if len(parts) == 2:
                field = parts[0].strip().split()[-1]
                value = parts[1].strip()
                return f"SELECT * FROM `{bucket}` WHERE {field} = {value};"

        return intent

    async def execute_query(self, query: str) -> QueryResult:
        if Cluster is None:
            return QueryResult(
                success=False,
                data=None,
                error="couchbase SDK not installed. Install with: pip install -e .[db]",
                query=query,
                platform=self.platform_name,
            )
        if not (self.connstr and self.username and self.password):
            return QueryResult(
                success=False,
                data=None,
                error="COUCHBASE_CONNSTR/USERNAME/PASSWORD not set",
                query=query,
                platform=self.platform_name,
            )

        def _run():
            cluster = Cluster(self.connstr, ClusterOptions(PasswordAuthenticator(self.username, self.password)))
            res = cluster.query(query)
            rows = [row for row in res]
            return {"rows": rows}

        try:
            data = await asyncio.to_thread(_run)
            return QueryResult(success=True, data=data, query=query, platform=self.platform_name)
        except Exception as e:  # pragma: no cover - runtime
            return QueryResult(
                success=False,
                data=None,
                error=str(e),
                query=query,
                platform=self.platform_name,
            )
