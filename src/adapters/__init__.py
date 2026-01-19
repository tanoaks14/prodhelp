"""Adapter package for multi-platform observability tools."""

from .base import BaseAdapter, QueryResult
from .custom_api import CustomAPIAdapter
from .couchbase_adapter import CouchbaseAdapter
from .elasticsearch import ElasticsearchAdapter
from .kubectl import KubectlAdapter
from .nerdgraph import NerdGraphAdapter
from .postgres import PostgresAdapter
from .splunk import SplunkAdapter

__all__ = [
    "BaseAdapter",
    "QueryResult",
    "NerdGraphAdapter",
    "SplunkAdapter",
    "KubectlAdapter",
    "CustomAPIAdapter",
    "PostgresAdapter",
    "ElasticsearchAdapter",
    "CouchbaseAdapter",
]
