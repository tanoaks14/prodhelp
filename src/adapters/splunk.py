"""Splunk adapter for SPL query generation."""

import os
from typing import Any

import httpx

from .base import BaseAdapter, QueryResult


class SplunkAdapter(BaseAdapter):
    """Adapter for Splunk's REST API and SPL queries."""
    
    def __init__(
        self,
        host: str | None = None,
        port: int = 8089,
        username: str | None = None,
        password: str | None = None,
        token: str | None = None,
        verify_ssl: bool = True,
    ):
        self.host = host or os.environ.get("SPLUNK_HOST", "localhost")
        self.port = port
        self.username = username or os.environ.get("SPLUNK_USERNAME")
        self.password = password or os.environ.get("SPLUNK_PASSWORD")
        self.token = token or os.environ.get("SPLUNK_TOKEN")
        self.verify_ssl = verify_ssl
        
        self.base_url = f"https://{self.host}:{self.port}"
    
    @property
    def platform_name(self) -> str:
        return "splunk"
    
    def get_templates(self) -> dict[str, dict[str, Any]]:
        """Return SPL query templates."""
        return {
            "error_search": {
                "description": "Search for errors in logs",
                "keywords": ["error", "errors", "exception", "fail"],
                "spl": 'index={index} (level=ERROR OR level=error OR log_level=ERROR) earliest={time_range} | search "{search_term}" | stats count by host, source',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "search_term": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "top_errors": {
                "description": "Get top error messages",
                "keywords": ["top errors", "most common errors", "frequent errors"],
                "spl": "index={index} (level=ERROR OR level=error) earliest={time_range} | top {limit} message",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "limit": {"required": False, "default": "10"},
                },
            },
            "event_count": {
                "description": "Count events by field",
                "keywords": ["count", "events", "statistics", "stats"],
                "spl": "index={index} earliest={time_range} | stats count by {group_by}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "group_by": {"required": False, "default": "host"},
                },
            },
            "timechart": {
                "description": "Create time-based chart of events",
                "keywords": ["timechart", "over time", "trend", "timeline"],
                "spl": "index={index} earliest={time_range} | timechart span={span} count by {split_by}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "span": {"required": False, "default": "5m"},
                    "split_by": {"required": False, "default": "host"},
                },
            },
            "search_keyword": {
                "description": "Search for specific keywords",
                "keywords": ["search", "find", "look for", "contains"],
                "spl": 'index={index} earliest={time_range} "{keyword}" | head {limit}',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "keyword": {"required": True},
                    "limit": {"required": False, "default": "100"},
                },
            },
            "host_events": {
                "description": "Get events from specific host",
                "keywords": ["host", "server", "machine"],
                "spl": "index={index} host={host} earliest={time_range} | head {limit}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "host": {"required": True},
                    "time_range": {"required": False, "default": "-1h"},
                    "limit": {"required": False, "default": "100"},
                },
            },
            "rare_events": {
                "description": "Find rare/unusual events",
                "keywords": ["rare", "unusual", "anomaly", "outlier"],
                "spl": "index={index} earliest={time_range} | rare {field} limit={limit}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-24h"},
                    "field": {"required": False, "default": "message"},
                    "limit": {"required": False, "default": "10"},
                },
            },
            "response_time": {
                "description": "Analyze response times",
                "keywords": ["response time", "latency", "duration", "slow"],
                "spl": "index={index} earliest={time_range} | stats avg({duration_field}) as avg_duration, max({duration_field}) as max_duration, p95({duration_field}) as p95_duration by {group_by}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "duration_field": {"required": False, "default": "duration"},
                    "group_by": {"required": False, "default": "host"},
                },
            },
            "p1_root_cause": {
                "description": "P1 incident - Find root cause with errors, stack traces, and affected services",
                "keywords": ["p1", "root cause", "incident", "outage", "down"],
                "spl": 'index={index} earliest={time_range} (level=ERROR OR level=CRITICAL OR status>=500) | stats count as error_count by host, sourcetype, status | sort - error_count | head {limit}',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                    "limit": {"required": False, "default": "50"},
                },
            },
            "p1_error_timeline": {
                "description": "P1 incident - Error spike timeline and distribution",
                "keywords": ["error spike", "timeline", "anomaly detection", "spike"],
                "spl": "index={index} (level=ERROR OR level=CRITICAL) earliest={time_range} | timechart span={span} count as error_count, avg(duration) as avg_latency by {group_by} | eventstats avg(error_count) as baseline | eval spike=if(error_count > baseline*2, 'YES', 'NO')",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "span": {"required": False, "default": "1m"},
                    "group_by": {"required": False, "default": "service"},
                },
            },
            "p1_affected_services": {
                "description": "P1 incident - Find all affected services/hosts and their error rates",
                "keywords": ["affected services", "impact analysis", "service status"],
                "spl": "index={index} earliest={time_range} | stats count as total_events, sum(eval(if(level=ERROR OR level=CRITICAL, 1, 0))) as error_count by service, host | eval error_rate=round(error_count*100/total_events, 2) | where error_rate > {error_threshold} | sort - error_rate",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                    "error_threshold": {"required": False, "default": "5"},
                },
            },
            "p1_dependency_failures": {
                "description": "P1 incident - Find dependency/upstream service failures",
                "keywords": ["dependency", "upstream", "database", "connection failed"],
                "spl": 'index={index} earliest={time_range} (error_type=ConnectionFailed OR error_type=Timeout OR message="connection refused" OR message="timeout") | stats count as failure_count by dependency, error_type, host | sort - failure_count',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                },
            },
            "p1_resource_exhaustion": {
                "description": "P1 incident - Check for resource exhaustion (memory, disk, connections)",
                "keywords": ["resource", "memory", "disk", "connection pool", "exhausted"],
                "spl": "index={index} earliest={time_range} (message=*OOM* OR message=*memory* OR message=*disk* OR message=*pool* OR error_code=503) | stats count as event_count, values(message) by host, component | sort - event_count",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                },
            },
            "p1_correlation": {
                "description": "P1 incident - Correlate errors with external events (deployments, config changes)",
                "keywords": ["correlation", "deployment", "change", "correlation analysis"],
                "spl": "index={index} earliest={time_range} | stats count as error_count by _time, service, deployment_id | eval error_window=if(_time >= {event_time}-300 AND _time <= {event_time}+300, 'NEAR_EVENT', 'NORMAL') | stats count by error_window",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "event_time": {"required": False, "default": "now"},
                },
            },
            "p1_request_tracing": {
                "description": "P1 incident - Trace a specific request through all services",
                "keywords": ["trace request", "request flow", "trace id", "trace"],
                "spl": "index={index} earliest={time_range} trace_id={trace_id} | stats by host, service, duration, status, error | sort + _time",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "trace_id": {"required": True, "description": "Trace ID to follow through services"},
                },
            },
            "p1_database_issues": {
                "description": "P1 incident - Find database-related errors and slow queries",
                "keywords": ["database", "db", "query", "slow query", "connection pool"],
                "spl": "index={index} earliest={time_range} (sourcetype=database OR sourcetype=sql OR error_type=DatabaseError) | stats count as query_count, avg(duration) as avg_duration, max(duration) as max_duration by query, host | where max_duration > {slow_threshold} | sort - max_duration",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                    "slow_threshold": {"required": False, "default": "1000"},
                },
            },
            "p1_api_errors": {
                "description": "P1 incident - Find API errors and failed requests with status codes",
                "keywords": ["api", "http", "status code", "failed request", "5xx", "4xx"],
                "spl": "index={index} earliest={time_range} sourcetype=access (status>=400) | stats count as error_count, values(status) as status_codes by uri, host, http_method | sort - error_count | head {limit}",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-30m"},
                    "limit": {"required": False, "default": "50"},
                },
            },
            # === TIER 1: DEPLOYMENT & RELEASE ANALYSIS ===
            "prod_deployment_logs": {
                "description": "PROD - Deployment event logs and version changes",
                "keywords": ["deployment logs", "release logs", "deploy events", "version change"],
                "spl": 'index={index} earliest={time_range} (sourcetype=deployment OR message="*deploy*" OR message="*release*" OR event_type=deployment) | stats count by deployment_id, version, environment, user, status | sort - _time',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-4h"},
                },
            },
            "prod_version_error_logs": {
                "description": "PROD - Error logs grouped by application version",
                "keywords": ["version errors", "errors by version", "version logs"],
                "spl": "index={index} earliest={time_range} (level=ERROR OR level=error OR level=CRITICAL) | stats count as error_count, values(error_class) as error_types, latest(message) as sample_error by app_version, host | sort - error_count",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "prod_rollback_logs": {
                "description": "PROD - Rollback event logs and validation",
                "keywords": ["rollback logs", "rollback events", "rollback validation"],
                "spl": 'index={index} earliest={time_range} (message="*rollback*" OR event_type=rollback OR deployment_status=rolled_back) | stats count by deployment_id, version, environment, user, rollback_reason | sort - _time',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-2h"},
                },
            },
            # === TIER 1: CAPACITY & RESOURCE PLANNING ===
            "prod_memory_leak_logs": {
                "description": "PROD - Memory leak indicators in logs",
                "keywords": ["memory leak logs", "oom", "out of memory", "heap"],
                "spl": 'index={index} earliest={time_range} (message="*OutOfMemory*" OR message="*OOM*" OR message="*heap*" OR message="*memory leak*" OR error_class=OutOfMemoryError) | timechart span={span} count by host | eventstats avg(count) as baseline | eval anomaly=if(count > baseline*2, "YES", "NO")',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-2h"},
                    "span": {"required": False, "default": "10m"},
                },
            },
            "prod_connection_pool_logs": {
                "description": "PROD - Connection pool exhaustion logs",
                "keywords": ["connection pool logs", "pool exhausted", "connection timeout"],
                "spl": 'index={index} earliest={time_range} (message="*connection pool*" OR message="*pool exhausted*" OR message="*connection timeout*" OR error_class=PoolExhaustedException) | stats count as event_count, values(pool_name) as pools, latest(message) as sample_error by host, service | sort - event_count',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "prod_queue_backlog_logs": {
                "description": "PROD - Queue backlog and message processing issues",
                "keywords": ["queue backlog", "message queue", "queue depth", "backlog"],
                "spl": 'index={index} earliest={time_range} (message="*queue*" OR message="*backlog*" OR sourcetype=queue) | stats avg(queue_depth) as avg_depth, max(queue_depth) as max_depth, sum(messages_processed) as processed, sum(messages_failed) as failed by queue_name | eval backlog_ratio=max_depth/processed | sort - backlog_ratio',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "prod_rate_limit_logs": {
                "description": "PROD - Rate limiting and throttling events in logs",
                "keywords": ["rate limit logs", "throttling logs", "429 errors", "too many requests"],
                "spl": 'index={index} earliest={time_range} (status=429 OR message="*rate limit*" OR message="*throttl*" OR message="*too many requests*") | stats count as rate_limit_count, values(client_id) as clients, values(endpoint) as endpoints by host | sort - rate_limit_count',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            # === TIER 1: BUSINESS/REVENUE IMPACT ===
            "prod_checkout_errors": {
                "description": "PROD - Checkout and payment error logs",
                "keywords": ["checkout errors", "payment errors", "purchase failures", "transaction errors"],
                "spl": 'index={index} earliest={time_range} (sourcetype=payment OR sourcetype=checkout OR message="*checkout*" OR message="*payment*") (level=ERROR OR level=error) | stats count as error_count, values(error_class) as error_types, values(payment_gateway) as gateways by transaction_id, user_id | sort - error_count | head 100',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "prod_critical_transaction_logs": {
                "description": "PROD - Critical business transaction logs and failures",
                "keywords": ["critical transactions", "business transactions", "revenue logs"],
                "spl": 'index={index} earliest={time_range} (transaction_type=critical OR transaction_type=payment OR transaction_type=order) | stats count as total, sum(eval(if(status="failed" OR level="ERROR", 1, 0))) as failures, sum(eval(if(status="success", 1, 0))) as successes by transaction_type, service | eval failure_rate=round((failures/total)*100, 2) | sort - failure_rate',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "prod_sla_breach_logs": {
                "description": "PROD - SLA breach events and slow transactions",
                "keywords": ["sla breach", "sla violation", "slow transactions", "latency breach"],
                "spl": "index={index} earliest={time_range} (message=\"*SLA*\" OR message=\"*slow*\" OR duration>{sla_threshold}) | stats count as breach_count, avg(duration) as avg_duration, max(duration) as max_duration, values(transaction_name) as transactions by service, host | where breach_count > 0 | sort - breach_count",
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                    "sla_threshold": {"required": False, "default": "1000"},
                },
            },
            "prod_user_journey_logs": {
                "description": "PROD - User journey and funnel drop-off logs",
                "keywords": ["user journey", "funnel logs", "drop off", "user flow"],
                "spl": 'index={index} earliest={time_range} (sourcetype=pageview OR sourcetype=user_event) | stats dc(session_id) as sessions by page_name | eval step=case(page_name LIKE "%home%", 1, page_name LIKE "%product%", 2, page_name LIKE "%cart%", 3, page_name LIKE "%checkout%", 4, page_name LIKE "%confirmation%", 5) | sort step',
                "parameters": {
                    "index": {"required": False, "default": "*"},
                    "time_range": {"required": False, "default": "-1h"},
                },
            },
            "custom_spl": {
                "description": "Execute custom SPL query",
                "keywords": [],
                "spl": "{query}",
                "parameters": {
                    "query": {"required": True, "description": "Custom SPL query"},
                },
            },
        }
    
    def get_schema(self) -> dict[str, Any]:
        """Return schema information for SPL queries."""
        return {
            "common_commands": {
                "searching": ["search", "index", "sourcetype", "host", "source"],
                "filtering": ["where", "regex", "dedup", "head", "tail"],
                "transforming": ["stats", "chart", "timechart", "eventstats"],
                "sorting": ["sort", "reverse"],
                "reporting": ["top", "rare", "stats count"],
            },
            "stats_functions": [
                "count", "sum", "avg", "min", "max", "range",
                "stdev", "var", "p50", "p90", "p95", "p99",
                "distinct_count", "values", "list", "first", "last",
            ],
            "time_modifiers": {
                "relative": ["-1m", "-5m", "-15m", "-1h", "-4h", "-24h", "-7d", "-30d"],
                "snap": ["@d", "@h", "@m", "@w", "@mon"],
            },
            "common_fields": [
                "_time", "_raw", "host", "source", "sourcetype", "index",
                "message", "level", "log_level", "status", "duration",
            ],
            "operators": {
                "comparison": ["=", "!=", "<", ">", "<=", ">="],
                "logical": ["AND", "OR", "NOT"],
                "wildcard": ["*", "?"],
            },
            "p1_incident_fields": {
                "error_fields": [
                    "level", "error", "error_code", "error_type", "error_message",
                    "exception", "stack_trace", "message"
                ],
                "service_fields": [
                    "service", "app", "component", "module", "endpoint",
                    "method", "uri", "request_path"
                ],
                "performance_fields": [
                    "duration", "response_time", "latency", "processing_time",
                    "database_time", "cpu_time", "io_time", "memory_usage"
                ],
                "correlation_fields": [
                    "trace_id", "request_id", "correlation_id", "session_id",
                    "user_id", "transaction_id", "flow_id"
                ],
                "infrastructure_fields": [
                    "host", "instance", "container", "pod", "node",
                    "region", "zone", "datacenter", "environment"
                ],
                "dependency_fields": [
                    "dependency", "upstream_service", "database", "cache",
                    "queue", "external_api", "third_party_service"
                ],
            },
        }
    
    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        """Generate SPL query from natural language intent."""
        template_name, extracted_params = self.match_template(intent)
        
        if template_name:
            template = self.get_templates()[template_name]
            spl = template["spl"]
            
            # Merge extracted params with context (exclude metadata)
            metadata_keys = {"_fuzzy_match", "_confidence", "_suggestions"}
            params = {**{k: v for k, v in extracted_params.items() if k not in metadata_keys}, **context}
            
            # Apply defaults for missing parameters
            for param_name, param_def in template["parameters"].items():
                if param_name not in params and "default" in param_def:
                    params[param_name] = param_def["default"]
            
            # Validate parameters
            validation_errors = self.validate_parameters(template, params)
            if validation_errors:
                error_msg = "Parameter validation failed:\n  - " + "\n  - ".join(validation_errors)
                if extracted_params.get("_fuzzy_match"):
                    confidence = extracted_params.get("_confidence", 0)
                    error_msg += f"\n\nNote: Used fuzzy matching (confidence: {confidence:.0%}). Consider using exact keywords."
                return error_msg
            
            # Format the query
            try:
                query = spl.format(**params)
                # Add fuzzy match notice if applicable
                if extracted_params.get("_fuzzy_match"):
                    confidence = extracted_params.get("_confidence", 0)
                    query += f" ``` Fuzzy match: {template_name} (confidence: {confidence:.0%})"
                return query
            except KeyError as e:
                return f"Error: Missing required parameter {e}"
        
        # Check if we have suggestions from fuzzy matching
        if "_suggestions" in extracted_params:
            suggestions = extracted_params["_suggestions"]
            msg = f"Could not find exact match for intent: {intent}\n\nDid you mean one of these?\n"
            for i, sug in enumerate(suggestions[:3], 1):
                msg += f"  {i}. {sug['template']} (confidence: {sug['confidence']:.0%}) - {sug['description']}\n"
            msg += "\nTip: Use more specific keywords or try list_templates() to see all available templates."
            return msg
        
        return f"Could not generate query for intent: {intent}. Try using a template or provide a custom SPL query."
    
    async def execute_query(self, query: str) -> QueryResult:
        """Execute SPL query via Splunk REST API."""
        # Create search job
        search_url = f"{self.base_url}/services/search/jobs"
        
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        
        # Add authentication
        auth = None
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        elif self.username and self.password:
            auth = (self.username, self.password)
        else:
            return QueryResult(
                success=False,
                data=None,
                error="No authentication credentials provided",
                query=query,
                platform=self.platform_name,
            )
        
        try:
            async with httpx.AsyncClient(verify=self.verify_ssl) as client:
                # Create search job
                response = await client.post(
                    search_url,
                    data={
                        "search": f"search {query}",
                        "output_mode": "json",
                        "exec_mode": "oneshot",  # Synchronous execution
                    },
                    headers=headers,
                    auth=auth,
                    timeout=60.0,
                )
                response.raise_for_status()
                data = response.json()
                
                return QueryResult(
                    success=True,
                    data=data.get("results", []),
                    query=query,
                    platform=self.platform_name,
                )
        
        except Exception as e:
            return QueryResult(
                success=False,
                data=None,
                error=str(e),
                query=query,
                platform=self.platform_name,
            )
