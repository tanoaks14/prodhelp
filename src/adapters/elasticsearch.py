"""Elasticsearch adapter for basic search queries."""

import os
from typing import Any, Optional

import httpx

from .base import BaseAdapter, QueryResult


class ElasticsearchAdapter(BaseAdapter):
    """Adapter that uses Elasticsearch HTTP API for _search."""

    def __init__(
        self,
        url: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.url = url or os.environ.get("ELASTICSEARCH_URL")
        self.username = username or os.environ.get("ELASTICSEARCH_USERNAME")
        self.password = password or os.environ.get("ELASTICSEARCH_PASSWORD")

    @property
    def platform_name(self) -> str:
        return "elasticsearch"

    def get_templates(self) -> dict[str, dict[str, Any]]:
        return {
            "query_string": {
                "description": "Query string search",
                "keywords": ["search", "query", "match"],
                "body": {"query": {"query_string": {"query": "error"}}},
                "parameters": {
                    "index": {"required": True},
                    "query": {"required": False, "default": "*"},
                    "size": {"required": False, "default": 10},
                },
            }
        }

    def get_schema(self) -> dict[str, Any]:
        return {
            "env": "ELASTICSEARCH_URL=https://host:9200",
            "auth": ["ELASTICSEARCH_USERNAME", "ELASTICSEARCH_PASSWORD"],
            "notes": "Uses _search endpoint via HTTP",
        }

    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        if context.get("query"):
            return context["query"]

        text = intent.lower()
        if any(k in text for k in ["error", "exception", "fail"]):
            return "level:ERROR OR status:[500 TO 599]"
        if "latency" in text or "duration" in text:
            return "duration_ms:[1000 TO *]"
        if "slow" in text:
            return "duration_ms:[2000 TO *]"
        if "status" in text and any(code in text for code in ["500", "404", "401", "403"]):
            return "status:(500 OR 404 OR 401 OR 403)"

        # Fallback to raw intent or wildcard
        return intent or "*"

    async def execute_query(self, query: str, index: Optional[str] = None, size: int = 10) -> QueryResult:
        if not self.url:
            return QueryResult(
                success=False,
                data=None,
                error="ELASTICSEARCH_URL not set",
                query=query,
                platform=self.platform_name,
            )
        if not index:
            return QueryResult(
                success=False,
                data=None,
                error="index is required",
                query=query,
                platform=self.platform_name,
            )

        payload = {
            "query": {"query_string": {"query": query or "*"}},
            "size": size,
        }

        auth = None
        if self.username:
            auth = (self.username, self.password or "")

        url = f"{self.url.rstrip('/')}/{index}/_search"

        try:
            async with httpx.AsyncClient(verify=True) as client:
                resp = await client.post(url, json=payload, auth=auth, timeout=30.0)
                data = resp.json()
                return QueryResult(
                    success=resp.is_success,
                    data=data,
                    error=None if resp.is_success else f"HTTP {resp.status_code}",
                    query=f"POST {url}",
                    platform=self.platform_name,
                )
        except Exception as e:  # pragma: no cover - runtime
            return QueryResult(
                success=False,
                data=None,
                error=str(e),
                query=f"POST {url}",
                platform=self.platform_name,
            )
