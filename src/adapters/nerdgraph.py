"""New Relic NerdGraph adapter for GraphQL/NRQL query generation."""

import os
from typing import Any

import httpx

from .base import BaseAdapter, QueryResult


class NerdGraphAdapter(BaseAdapter):
    """Adapter for New Relic's NerdGraph GraphQL API."""
    
    def __init__(
        self,
        api_key: str | None = None,
        account_id: str | None = None,
        endpoint: str = "https://api.newrelic.com/graphql"
    ):
        self.api_key = api_key or os.environ.get("NEW_RELIC_API_KEY")
        self.account_id = account_id or os.environ.get("NEW_RELIC_ACCOUNT_ID")
        self.endpoint = endpoint
    
    @property
    def platform_name(self) -> str:
        return "newrelic"
    
    def get_templates(self) -> dict[str, dict[str, Any]]:
        """Return NRQL query templates."""
        return {
            "error_rate": {
                "description": "Get error rate for an application",
                "keywords": ["error", "error rate", "errors", "failure rate"],
                "nrql": "SELECT percentage(count(*), WHERE error IS true) FROM Transaction WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True, "type": "str", "description": "Application name"},
                    "time_range": {"required": False, "default": "1 hour ago", "type": "str"},
                },
            },
            "response_time": {
                "description": "Get average response time",
                "keywords": ["response time", "latency", "duration", "slow"],
                "nrql": "SELECT average(duration) FROM Transaction WHERE appName = '{app_name}' FACET name SINCE {time_range} LIMIT {limit}",
                "parameters": {
                    "app_name": {"required": True, "type": "str", "description": "Application name"},
                    "time_range": {"required": False, "default": "1 hour ago", "type": "str"},
                    "limit": {"required": False, "default": "10", "type": "int", "min": 1, "max": 1000},
                },
            },
            "throughput": {
                "description": "Get request throughput",
                "keywords": ["throughput", "requests", "traffic", "volume", "rpm"],
                "nrql": "SELECT rate(count(*), 1 minute) FROM Transaction WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "top_errors": {
                "description": "Get top error messages",
                "keywords": ["top errors", "error messages", "exceptions"],
                "nrql": "SELECT count(*) FROM TransactionError WHERE appName = '{app_name}' FACET error.message SINCE {time_range} LIMIT {limit}",
                "parameters": {
                    "app_name": {"required": True, "type": "str", "description": "Application name"},
                    "time_range": {"required": False, "default": "1 day ago", "type": "str"},
                    "limit": {"required": False, "default": "10", "type": "int", "min": 1, "max": 100},
                },
            },
            "apdex_score": {
                "description": "Get Apdex score for application",
                "keywords": ["apdex", "user satisfaction", "performance score"],
                "nrql": "SELECT apdex(duration, t: 0.5) FROM Transaction WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "infrastructure_cpu": {
                "description": "Get CPU usage for hosts",
                "keywords": ["cpu", "processor", "compute"],
                "nrql": "SELECT average(cpuPercent) FROM SystemSample WHERE hostname LIKE '{host_pattern}' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "infrastructure_memory": {
                "description": "Get memory usage for hosts",
                "keywords": ["memory", "ram", "mem"],
                "nrql": "SELECT average(memoryUsedPercent) FROM SystemSample WHERE hostname LIKE '{host_pattern}' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "p1_critical_metrics": {
                "description": "P1 incident - Critical metrics dashboard (error rate, throughput, latency, apdex)",
                "keywords": ["p1", "critical", "dashboard", "health", "status"],
                "nrql": "SELECT percentage(count(*), WHERE error IS true) as error_rate, rate(count(*), 1 minute) as throughput, average(duration) as avg_latency, percentile(duration, 95) as p95_latency, apdex(duration, t: 0.5) as apdex_score FROM Transaction WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                },
            },
            "p1_error_spike_analysis": {
                "description": "P1 incident - Error spike analysis with trending and top error types",
                "keywords": ["error spike", "spike", "anomaly", "sudden increase"],
                "nrql": "SELECT count(*), percentage(count(*), WHERE error IS true) as error_rate FROM TransactionError WHERE appName = '{app_name}' FACET error.class, error.message SINCE {time_range} TIMESERIES 1 minute LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "p1_affected_endpoints": {
                "description": "P1 incident - Find all affected endpoints and their health",
                "keywords": ["affected endpoints", "endpoints", "transaction", "request paths"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_duration, max(duration) as max_duration FROM Transaction WHERE appName = '{app_name}' FACET name SINCE {time_range} WHERE error_rate > {error_threshold} LIMIT 100",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "error_threshold": {"required": False, "default": "5"},
                },
            },
            "p1_external_services": {
                "description": "P1 incident - Check external service dependencies and their impact",
                "keywords": ["external service", "dependency", "downstream", "third party"],
                "nrql": "SELECT count(*) as call_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_duration FROM ExternalCallSample WHERE appName = '{app_name}' FACET externalCallName SINCE {time_range} TIMESERIES WHERE error_rate > {error_threshold} LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "error_threshold": {"required": False, "default": "1"},
                },
            },
            "p1_database_performance": {
                "description": "P1 incident - Database performance metrics (queries, throughput, latency)",
                "keywords": ["database", "db", "query", "database performance", "slow query"],
                "nrql": "SELECT count(*) as query_count, average(duration) as avg_duration, percentile(duration, 95) as p95_duration, max(duration) as max_duration FROM DatastoreSample WHERE appName = '{app_name}' FACET db.statement, host SINCE {time_range} WHERE max_duration > {slow_threshold} TIMESERIES LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "slow_threshold": {"required": False, "default": "1000"},
                },
            },
            "p1_host_resources": {
                "description": "P1 incident - Host resource exhaustion (CPU, memory, disk, network)",
                "keywords": ["resource", "cpu", "memory", "disk", "network", "exhaustion"],
                "nrql": "SELECT average(cpuPercent) as avg_cpu, max(cpuPercent) as max_cpu, average(memoryUsedPercent) as avg_memory, max(memoryUsedPercent) as max_memory, average(diskUsedPercent) as avg_disk FROM SystemSample WHERE hostname LIKE '{host_pattern}' FACET hostname SINCE {time_range} TIMESERIES WHERE max_cpu > {cpu_threshold} OR max_memory > {memory_threshold}",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "cpu_threshold": {"required": False, "default": "80"},
                    "memory_threshold": {"required": False, "default": "85"},
                },
            },
            "p1_request_trace": {
                "description": "P1 incident - Get detailed distributed trace for a specific request",
                "keywords": ["trace", "request trace", "distributed trace", "trace id"],
                "nrql": "SELECT name, duration, timestamp, host, entityGuid FROM Span WHERE traceId = '{trace_id}' SINCE {time_range} ORDER BY timestamp ASC LIMIT 1000",
                "parameters": {
                    "trace_id": {"required": True, "description": "Trace ID to analyze"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "p1_service_map": {
                "description": "P1 incident - Service map showing inter-service communication and errors",
                "keywords": ["service map", "service dependency", "service communication", "map"],
                "nrql": "SELECT count(*) as interaction_count, percentage(count(*), WHERE error IS true) as error_rate FROM Span WHERE appName IN ({app_names}) FACET serviceName, clientServiceName SINCE {time_range} TIMESERIES WHERE error_rate > 0",
                "parameters": {
                    "app_names": {"required": True, "description": "Comma-separated app names"},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                },
            },
            "p1_deployment_correlation": {
                "description": "P1 incident - Correlate errors with recent deployments",
                "keywords": ["deployment", "change", "release", "correlation"],
                "nrql": "SELECT percentage(count(*), WHERE error IS true) as error_rate FROM Transaction WHERE appName = '{app_name}' FACET entity.guid SINCE {time_range} TIMESERIES 1 minute COMPARE WITH 1 day ago",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "p1_custom_events": {
                "description": "P1 incident - Query custom events and logs for context",
                "keywords": ["custom event", "event", "log", "custom metric"],
                "nrql": "SELECT * FROM {event_type} WHERE appName = '{app_name}' SINCE {time_range} LIMIT {limit}",
                "parameters": {
                    "event_type": {"required": True, "description": "Custom event type name"},
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "limit": {"required": False, "default": "1000"},
                },
            },
            "debug_current_failures": {
                "description": "DEBUG - Get current number of failures and failure rate",
                "keywords": ["current failures", "failure count", "failing now", "active failures"],
                "nrql": "SELECT count(*) as total_requests, sum(cases(where error IS true THEN 1)) as failure_count, percentage(count(*), WHERE error IS true) as failure_rate, percentile(duration, 50) as p50_latency, percentile(duration, 95) as p95_latency FROM Transaction WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "5 minutes ago"},
                },
            },
            "debug_error_types": {
                "description": "DEBUG - Error type segregation with counts and percentages",
                "keywords": ["error types", "error segregation", "error breakdown", "error classes"],
                "nrql": "SELECT count(*) as error_count, percentage(count(*), WHERE error IS true) as error_rate FROM TransactionError WHERE appName = '{app_name}' FACET error.class, error.message, error.expected SINCE {time_range} TIMESERIES {time_series} LIMIT 100",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "time_series": {"required": False, "default": "1 minute"},
                },
            },
            "debug_latency_metrics": {
                "description": "DEBUG - Comprehensive latency metrics (p50, p95, p99, max)",
                "keywords": ["latency", "response time", "duration", "performance"],
                "nrql": "SELECT percentile(duration, 50) as p50_latency, percentile(duration, 95) as p95_latency, percentile(duration, 99) as p99_latency, max(duration) as max_latency, average(duration) as avg_latency FROM Transaction WHERE appName = '{app_name}' FACET name SINCE {time_range} TIMESERIES {time_series} LIMIT 100",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "time_series": {"required": False, "default": "1 minute"},
                },
            },
            "debug_availability": {
                "description": "DEBUG - Availability metrics (uptime percentage, success rate)",
                "keywords": ["availability", "uptime", "success rate", "operational"],
                "nrql": "SELECT percentage(count(*), WHERE error IS false) as availability_percent, percentage(count(*), WHERE error IS true) as failure_percent, count(*) as total_transactions, sum(cases(where error IS false THEN 1)) as successful_transactions FROM Transaction WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES {time_series}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "time_series": {"required": False, "default": "5 minutes"},
                },
            },
            "debug_failed_endpoints": {
                "description": "DEBUG - Failed endpoints with error count, error rate, and status codes",
                "keywords": ["failed endpoints", "failing endpoints", "error endpoints", "broken endpoints"],
                "nrql": "SELECT count(*) as request_count, sum(cases(where error IS true THEN 1)) as error_count, percentage(count(*), WHERE error IS true) as error_rate, percentile(duration, 95) as p95_latency FROM Transaction WHERE appName = '{app_name}' FACET name, httpResponseCode SINCE {time_range} WHERE error_rate > {error_threshold} ORDER BY error_count DESC LIMIT 100",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "error_threshold": {"required": False, "default": "0.01"},
                },
            },
            "debug_error_reasons": {
                "description": "DEBUG - Error reasons with status codes, error classes, and detailed messages",
                "keywords": ["error reason", "error code", "status code", "error reason codes", "why failed"],
                "nrql": "SELECT count(*) as occurrence_count, percentage(count(*), WHERE error IS true) as error_percentage, latest(transactionName) as endpoint FROM TransactionError WHERE appName = '{app_name}' FACET httpResponseCode, error.class, error.message SINCE {time_range} ORDER BY occurrence_count DESC LIMIT 150",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "debug_endpoint_performance": {
                "description": "DEBUG - Endpoint performance breakdown (latency, errors, throughput)",
                "keywords": ["endpoint performance", "endpoint latency", "endpoint errors", "endpoint health"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency, max(duration) as max_latency FROM Transaction WHERE appName = '{app_name}' FACET name SINCE {time_range} TIMESERIES {time_series} LIMIT 100",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "time_series": {"required": False, "default": "5 minutes"},
                },
            },
            "debug_comprehensive": {
                "description": "DEBUG - Comprehensive debugging dashboard (all metrics in one query)",
                "keywords": ["comprehensive debug", "debug all", "full debug", "complete debug"],
                "nrql": "SELECT count(*) as total_requests, sum(cases(where error IS true THEN 1)) as failure_count, percentage(count(*), WHERE error IS true) as failure_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency, percentile(duration, 99) as p99_latency, max(duration) as max_latency, apdex(duration, t: 0.5) as apdex_score, rate(count(*), 1 minute) as throughput_rpm FROM Transaction WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                },
            },
            "debug_error_timeline": {
                "description": "DEBUG - Error timeline showing when errors occurred and spike patterns",
                "keywords": ["error timeline", "error pattern", "error when", "error spike timing"],
                "nrql": "SELECT count(*) as total_events, sum(cases(where error IS true THEN 1)) as error_count, percentage(count(*), WHERE error IS true) as error_rate FROM Transaction WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES {time_series}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "time_series": {"required": False, "default": "1 minute"},
                },
            },
            "debug_status_code_breakdown": {
                "description": "DEBUG - HTTP status code breakdown with counts and percentages",
                "keywords": ["status code", "http status", "response code", "status codes"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_percent FROM Transaction WHERE appName = '{app_name}' FACET httpResponseCode SINCE {time_range} ORDER BY request_count DESC",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "debug_service_calls": {
                "description": "DEBUG - External service calls performance and error rates",
                "keywords": ["service call", "external call", "downstream", "dependency call"],
                "nrql": "SELECT count(*) as call_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_duration, percentile(duration, 95) as p95_duration FROM ExternalCallSample WHERE appName = '{app_name}' FACET externalCallName SINCE {time_range} ORDER BY error_rate DESC LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                },
            },
            "debug_database_queries": {
                "description": "DEBUG - Database query performance and slow queries",
                "keywords": ["database", "db query", "slow query", "database performance"],
                "nrql": "SELECT count(*) as query_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_duration, percentile(duration, 95) as p95_duration, max(duration) as max_duration FROM DatastoreSample WHERE appName = '{app_name}' FACET db.statement SINCE {time_range} WHERE max_duration > {slow_threshold} ORDER BY max_duration DESC LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "slow_threshold": {"required": False, "default": "100"},
                },
            },
            "debug_user_impact": {
                "description": "DEBUG - User/session impact metrics (affected user count, session errors)",
                "keywords": ["user impact", "users affected", "sessions", "user errors"],
                "nrql": "SELECT count(uniques(request.headers.userAgent)) as unique_users, count(*) as total_requests, sum(cases(where error IS true THEN 1)) as error_count, percentage(count(*), WHERE error IS true) as error_rate FROM Transaction WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "debug_geographic_distribution": {
                "description": "DEBUG - Geographic distribution of errors and latency",
                "keywords": ["geographic", "region", "location", "geo"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency FROM Transaction WHERE appName = '{app_name}' FACET details.apmServer.region SINCE {time_range} LIMIT 20",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            # === TIER 1: DEPLOYMENT & RELEASE ANALYSIS ===
            "prod_deployment_comparison": {
                "description": "PROD - Compare metrics before and after deployment",
                "keywords": ["deployment comparison", "before after", "deploy compare", "release compare"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency, apdex(duration, t: 0.5) as apdex_score FROM Transaction WHERE appName = '{app_name}' FACET cases(WHERE timestamp < {deployment_time} AS 'Before Deployment', WHERE timestamp >= {deployment_time} AS 'After Deployment') SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "deployment_time": {"required": True, "description": "Deployment timestamp (epoch or ISO)"},
                    "time_range": {"required": False, "default": "2 hours ago"},
                },
            },
            "prod_version_errors": {
                "description": "PROD - Error rate breakdown by application version",
                "keywords": ["version errors", "release errors", "error by version", "version breakdown"],
                "nrql": "SELECT count(*) as request_count, sum(cases(where error IS true THEN 1)) as error_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency FROM Transaction WHERE appName = '{app_name}' FACET appVersion SINCE {time_range} ORDER BY error_rate DESC LIMIT 20",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_rollback_validation": {
                "description": "PROD - Validate rollback restored service health",
                "keywords": ["rollback validation", "rollback verify", "rollback check", "validate rollback"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency, apdex(duration, t: 0.5) as apdex_score FROM Transaction WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES {time_series} COMPARE WITH {compare_time}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                    "time_series": {"required": False, "default": "5 minutes"},
                    "compare_time": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_canary_health": {
                "description": "PROD - Canary deployment health vs production",
                "keywords": ["canary health", "canary deployment", "canary vs prod", "canary analysis"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency FROM Transaction WHERE appName = '{app_name}' FACET cases(WHERE tags.deployment = 'canary' AS 'Canary', WHERE tags.deployment = 'production' AS 'Production') SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "30 minutes ago"},
                },
            },
            "prod_recent_changes": {
                "description": "PROD - Recent changes correlated with error spikes",
                "keywords": ["recent changes", "change correlation", "deployment correlation", "what changed"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency FROM Transaction WHERE appName = '{app_name}' FACET appVersion, tags.deployment SINCE {time_range} TIMESERIES {time_series} LIMIT 10",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "2 hours ago"},
                    "time_series": {"required": False, "default": "5 minutes"},
                },
            },
            "prod_deployment_timeline": {
                "description": "PROD - Timeline of deployments vs error spikes",
                "keywords": ["deployment timeline", "release timeline", "deploy history", "deployment events"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS true) as error_rate, average(duration) as avg_latency FROM Transaction WHERE appName = '{app_name}' FACET appVersion SINCE {time_range} TIMESERIES {time_series}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "4 hours ago"},
                    "time_series": {"required": False, "default": "10 minutes"},
                },
            },
            # === TIER 1: CAPACITY & RESOURCE PLANNING ===
            "prod_memory_leak_detection": {
                "description": "PROD - Detect memory leaks with growing memory trend",
                "keywords": ["memory leak", "memory growth", "memory trend", "growing memory"],
                "nrql": "SELECT average(memoryUsedPercent) as avg_memory, max(memoryUsedPercent) as max_memory, derivative(average(memoryUsedPercent), 1 minute) as memory_growth_rate FROM SystemSample WHERE hostname LIKE '{host_pattern}' FACET hostname SINCE {time_range} TIMESERIES LIMIT 20",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "2 hours ago"},
                },
            },
            "prod_thread_pool_exhaustion": {
                "description": "PROD - Thread pool usage and saturation detection",
                "keywords": ["thread pool", "thread exhaustion", "thread saturation", "worker threads"],
                "nrql": "SELECT average(threadpool.activeThreads) as active_threads, average(threadpool.queuedTasks) as queued_tasks, max(threadpool.activeThreads) / max(threadpool.maxThreads) * 100 as thread_utilization FROM SystemSample WHERE hostname LIKE '{host_pattern}' FACET hostname SINCE {time_range} TIMESERIES WHERE thread_utilization > {threshold}",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "threshold": {"required": False, "default": "80"},
                },
            },
            "prod_connection_pool_status": {
                "description": "PROD - Database/cache connection pool health",
                "keywords": ["connection pool", "db pool", "connection saturation", "pool health"],
                "nrql": "SELECT average(provider.connectionPoolActiveConnections.Average) as active_connections, average(provider.connectionPoolIdleConnections.Average) as idle_connections, average(provider.connectionPoolMaxConnections.Average) as max_connections, (average(provider.connectionPoolActiveConnections.Average) / average(provider.connectionPoolMaxConnections.Average)) * 100 as pool_utilization FROM DatastoreSample WHERE appName = '{app_name}' FACET db.instance SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_queue_depth": {
                "description": "PROD - Queue backlog and depth analysis",
                "keywords": ["queue depth", "queue backlog", "message queue", "queue size"],
                "nrql": "SELECT average(queue.size) as avg_queue_depth, max(queue.size) as max_queue_depth, rate(sum(queue.messagesPublished), 1 minute) as publish_rate, rate(sum(queue.messagesConsumed), 1 minute) as consume_rate FROM QueueSample WHERE queueName LIKE '{queue_pattern}' FACET queueName SINCE {time_range} TIMESERIES LIMIT 20",
                "parameters": {
                    "queue_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_rate_limiting": {
                "description": "PROD - Rate limiting hits and throttling events",
                "keywords": ["rate limit", "throttling", "rate limited", "429 errors"],
                "nrql": "SELECT count(*) as total_requests, sum(cases(where httpResponseCode = '429' THEN 1)) as rate_limited_count, percentage(count(*), WHERE httpResponseCode = '429') as rate_limit_percentage FROM Transaction WHERE appName = '{app_name}' FACET request.uri SINCE {time_range} TIMESERIES WHERE rate_limited_count > 0 LIMIT 50",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_autoscale_triggers": {
                "description": "PROD - Autoscaling trigger events and patterns",
                "keywords": ["autoscale", "auto scaling", "scaling events", "scale triggers"],
                "nrql": "SELECT average(cpuPercent) as avg_cpu, average(memoryUsedPercent) as avg_memory, count(hostname) as instance_count FROM SystemSample WHERE hostname LIKE '{host_pattern}' FACET tags.AutoScalingGroup SINCE {time_range} TIMESERIES",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "2 hours ago"},
                },
            },
            "prod_capacity_forecast": {
                "description": "PROD - Capacity forecast for next N hours",
                "keywords": ["capacity forecast", "capacity prediction", "capacity planning", "future capacity"],
                "nrql": "SELECT rate(count(*), 1 minute) as current_throughput, derivative(rate(count(*), 1 minute), 1 hour) as throughput_trend, average(cpuPercent) as avg_cpu, average(memoryUsedPercent) as avg_memory FROM Transaction, SystemSample WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "4 hours ago"},
                },
            },
            "prod_resource_saturation": {
                "description": "PROD - Resources hitting saturation limits",
                "keywords": ["resource saturation", "resource limits", "capacity limits", "resource exhaustion"],
                "nrql": "SELECT max(cpuPercent) as max_cpu, max(memoryUsedPercent) as max_memory, max(diskUsedPercent) as max_disk, max(networkReceiveBytesPerSecond) as max_network_in FROM SystemSample WHERE hostname LIKE '{host_pattern}' FACET hostname SINCE {time_range} WHERE max_cpu > {cpu_threshold} OR max_memory > {memory_threshold} LIMIT 50",
                "parameters": {
                    "host_pattern": {"required": False, "default": "%"},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "cpu_threshold": {"required": False, "default": "80"},
                    "memory_threshold": {"required": False, "default": "85"},
                },
            },
            # === TIER 1: BUSINESS/REVENUE IMPACT ===
            "prod_checkout_funnel": {
                "description": "PROD - Checkout funnel step success rates",
                "keywords": ["checkout funnel", "purchase funnel", "checkout steps", "funnel analysis"],
                "nrql": "SELECT count(*) as total_requests, percentage(count(*), WHERE error IS false) as success_rate, percentage(count(*), WHERE error IS true) as failure_rate FROM Transaction WHERE appName = '{app_name}' AND (name LIKE '%checkout%' OR name LIKE '%cart%' OR name LIKE '%payment%') FACET name SINCE {time_range} LIMIT 20",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_revenue_impact": {
                "description": "PROD - Estimated revenue loss from errors",
                "keywords": ["revenue impact", "revenue loss", "business impact", "money lost"],
                "nrql": "SELECT count(*) as total_transactions, sum(cases(where error IS true THEN 1)) as failed_transactions, (sum(cases(where error IS true THEN 1)) * {avg_transaction_value}) as estimated_revenue_loss FROM Transaction WHERE appName = '{app_name}' AND (name LIKE '%checkout%' OR name LIKE '%payment%' OR name LIKE '%purchase%') SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "avg_transaction_value": {"required": False, "default": "100"},
                },
            },
            "prod_critical_transactions": {
                "description": "PROD - Success rate of critical revenue-generating transactions",
                "keywords": ["critical transactions", "revenue transactions", "business critical", "key transactions"],
                "nrql": "SELECT count(*) as request_count, percentage(count(*), WHERE error IS false) as success_rate, percentage(count(*), WHERE error IS true) as failure_rate, average(duration) as avg_latency, percentile(duration, 95) as p95_latency FROM Transaction WHERE appName = '{app_name}' AND (name LIKE '%payment%' OR name LIKE '%checkout%' OR name LIKE '%order%' OR name LIKE '%purchase%') FACET name SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_sla_compliance": {
                "description": "PROD - SLA breach detection and compliance tracking",
                "keywords": ["sla compliance", "sla breach", "sla violation", "service level"],
                "nrql": "SELECT percentage(count(*), WHERE duration < {sla_threshold}) as sla_compliance, percentage(count(*), WHERE duration >= {sla_threshold}) as sla_breach, count(*) as total_requests FROM Transaction WHERE appName = '{app_name}' FACET name SINCE {time_range} TIMESERIES WHERE sla_breach > {breach_threshold}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "sla_threshold": {"required": False, "default": "1000", "description": "SLA threshold in ms"},
                    "breach_threshold": {"required": False, "default": "5", "description": "SLA breach percentage threshold"},
                },
            },
            "prod_user_journey_breaks": {
                "description": "PROD - User journey break points and drop-offs",
                "keywords": ["user journey", "journey breaks", "drop off", "user flow"],
                "nrql": "SELECT count(*) as total_requests, percentage(count(*), WHERE error IS true) as error_rate, funnel(session, WHERE name LIKE '%home%' as 'Home', WHERE name LIKE '%product%' as 'Product', WHERE name LIKE '%cart%' as 'Cart', WHERE name LIKE '%checkout%' as 'Checkout', WHERE name LIKE '%confirmation%' as 'Confirmation') FROM PageView WHERE appName = '{app_name}' SINCE {time_range}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_cart_abandonment": {
                "description": "PROD - Shopping cart abandonment correlated with errors",
                "keywords": ["cart abandonment", "abandoned cart", "cart drop off", "shopping cart"],
                "nrql": "SELECT count(*) as cart_views, sum(cases(where name LIKE '%checkout%' THEN 1)) as checkouts, sum(cases(where name LIKE '%confirmation%' THEN 1)) as completed, ((count(*) - sum(cases(where name LIKE '%confirmation%' THEN 1))) / count(*)) * 100 as abandonment_rate, percentage(count(*), WHERE error IS true) as error_rate FROM PageView WHERE appName = '{app_name}' AND name LIKE '%cart%' SINCE {time_range} TIMESERIES",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                },
            },
            "prod_conversion_impact": {
                "description": "PROD - Conversion rate correlation with errors",
                "keywords": ["conversion rate", "conversion impact", "conversion funnel", "conversion analysis"],
                "nrql": "SELECT uniqueCount(session) as total_sessions, sum(cases(where name LIKE '%confirmation%' OR name LIKE '%thank%' THEN 1)) as conversions, (sum(cases(where name LIKE '%confirmation%' THEN 1)) / uniqueCount(session)) * 100 as conversion_rate, percentage(count(*), WHERE error IS true) as error_rate FROM PageView WHERE appName = '{app_name}' SINCE {time_range} TIMESERIES COMPARE WITH {compare_time}",
                "parameters": {
                    "app_name": {"required": True},
                    "time_range": {"required": False, "default": "1 hour ago"},
                    "compare_time": {"required": False, "default": "1 day ago"},
                },
            },
            "custom_nrql": {
                "description": "Execute custom NRQL query",
                "keywords": [],
                "nrql": "{query}",
                "parameters": {
                    "query": {"required": True, "description": "Custom NRQL query"},
                },
            },
        }
    
    def get_schema(self) -> dict[str, Any]:
        """Return schema information for NRQL queries."""
        return {
            "event_types": [
                "Transaction",
                "TransactionError",
                "SystemSample",
                "ProcessSample",
                "NetworkSample",
                "Log",
                "Span",
                "Metric",
                "ExternalCallSample",
                "DatastoreSample",
            ],
            "common_attributes": {
                "Transaction": [
                    "appName", "name", "duration", "error", "httpResponseCode",
                    "request.uri", "host", "timestamp", "agent.attributes.http.statusCode"
                ],
                "TransactionError": [
                    "appName", "error.message", "error.class", "transactionName",
                    "error.expected", "host", "timestamp", "httpResponseCode"
                ],
                "SystemSample": [
                    "hostname", "cpuPercent", "memoryUsedPercent", "diskUsedPercent",
                    "diskReadOps", "diskWriteOps", "networkReceiveBytes", "networkTransmitBytes"
                ],
                "Log": [
                    "message", "level", "hostname", "service.name", "span.id", "trace.id"
                ],
                "ExternalCallSample": [
                    "externalCallName", "duration", "error", "appName", "host", "httpResponseCode"
                ],
                "DatastoreSample": [
                    "db.statement", "duration", "host", "appName", "dbInstance", "error"
                ],
                "Span": [
                    "traceId", "spanId", "parentId", "serviceName", "duration",
                    "error", "name", "clientServiceName"
                ],
            },
            "debug_metrics": {
                "failure_metrics": [
                    "failure_count", "failure_rate", "error_rate", "error_count",
                    "total_requests", "successful_transactions", "failed_transactions"
                ],
                "latency_metrics": [
                    "p50_latency", "p95_latency", "p99_latency", "max_latency", "avg_latency",
                    "average(duration)", "percentile(duration, 50)", "percentile(duration, 95)",
                    "percentile(duration, 99)", "max(duration)"
                ],
                "availability_metrics": [
                    "availability_percent", "uptime_percent", "success_rate", "operational_percent"
                ],
                "endpoint_metrics": [
                    "request_count", "error_rate", "avg_duration", "max_duration",
                    "p95_latency", "endpoint_name", "transaction_name"
                ],
                "error_breakdown": [
                    "error.class", "error.message", "httpResponseCode", "error_count",
                    "error_percentage", "error_rate", "status_code"
                ],
                "throughput_metrics": [
                    "throughput_rpm", "requests_per_minute", "rate(count(*), 1 minute)",
                    "call_count", "query_count"
                ],
            },
            "debug_dimensions": {
                "by_endpoint": "FACET name (Transaction name/endpoint)",
                "by_error_type": "FACET error.class, error.message",
                "by_status_code": "FACET httpResponseCode",
                "by_service": "FACET externalCallName (for external services)",
                "by_database": "FACET db.statement (for database queries)",
                "by_host": "FACET host (for infrastructure)",
                "by_region": "FACET details.apmServer.region (for geographic)",
                "by_time": "TIMESERIES [time_interval] (for trends)",
            },
            "debug_query_patterns": {
                "current_state": "Get snapshot of current metrics (SINCE 5 minutes ago)",
                "trend_analysis": "Get metrics with TIMESERIES for pattern detection",
                "error_breakdown": "Use FACET error.class, error.message for error details",
                "endpoint_analysis": "Use FACET name for per-endpoint metrics",
                "comparison": "Use WHERE clause to filter specific conditions",
                "aggregation": "Use COUNT, SUM, AVERAGE, PERCENTILE, MAX for metrics",
            },
            "p1_incident_queries": {
                "critical_health": [
                    "error_rate", "response_time", "throughput", "apdex_score",
                    "p1_critical_metrics"
                ],
                "root_cause": [
                    "p1_error_spike_analysis", "p1_affected_endpoints",
                    "p1_external_services", "p1_database_performance"
                ],
                "infrastructure": [
                    "p1_host_resources", "infrastructure_cpu", "infrastructure_memory"
                ],
                "tracing": [
                    "p1_request_trace", "p1_service_map", "p1_deployment_correlation"
                ],
            },
            "debug_templates": {
                "failures": [
                    "debug_current_failures", "debug_failed_endpoints", "debug_error_types"
                ],
                "performance": [
                    "debug_latency_metrics", "debug_endpoint_performance", "debug_database_queries"
                ],
                "availability": [
                    "debug_availability", "debug_error_timeline", "debug_status_code_breakdown"
                ],
                "dependencies": [
                    "debug_service_calls", "debug_database_queries", "debug_error_reasons"
                ],
                "impact": [
                    "debug_user_impact", "debug_geographic_distribution", "debug_comprehensive"
                ],
            },
            "aggregation_functions": [
                "count", "sum", "average", "min", "max", "percentage",
                "percentile", "rate", "uniqueCount", "apdex", "uniques"
            ],
            "time_ranges": [
                "1 minute ago", "5 minutes ago", "15 minutes ago",
                "1 hour ago", "6 hours ago", "1 day ago", "1 week ago"
            ],
        }
    
    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        """Generate NRQL query from natural language intent."""
        template_name, extracted_params = self.match_template(intent)
        
        if template_name:
            template = self.get_templates()[template_name]
            nrql = template["nrql"]
            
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
                query = nrql.format(**params)
                # Add fuzzy match notice if applicable
                if extracted_params.get("_fuzzy_match"):
                    confidence = extracted_params.get("_confidence", 0)
                    query += f" /* Fuzzy match: {template_name} (confidence: {confidence:.0%}) */"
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
        
        # If no template matches, return a helpful message
        return f"Could not generate query for intent: {intent}. Try using a template or provide a custom NRQL query."
    
    async def execute_query(self, query: str) -> QueryResult:
        """Execute NRQL query via NerdGraph."""
        # Lazy-load credentials in case they were set after construction
        api_key = self.api_key or os.environ.get("NEW_RELIC_API_KEY")
        account_id = self.account_id or os.environ.get("NEW_RELIC_ACCOUNT_ID")

        # Cache resolved credentials for future calls
        self.api_key = api_key
        self.account_id = account_id

        if not api_key:
            return QueryResult(
                success=False,
                data=None,
                error="Missing NEW_RELIC_API_KEY",
                query=query,
                platform=self.platform_name,
            )

        if not account_id:
            return QueryResult(
                success=False,
                data=None,
                error="Missing NEW_RELIC_ACCOUNT_ID",
                query=query,
                platform=self.platform_name,
            )

        graphql_query = """
        {
            actor {
                account(id: %s) {
                    nrql(query: "%s") {
                        results
                    }
                }
            }
        }
        """ % (account_id, query.replace('"', '\\"'))
        
        headers = {
            "Content-Type": "application/json",
            "API-Key": api_key,
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.endpoint,
                    json={"query": graphql_query},
                    headers=headers,
                    timeout=30.0,
                )
                response.raise_for_status()
                data = response.json()
                
                if "errors" in data:
                    return QueryResult(
                        success=False,
                        data=None,
                        error=str(data["errors"]),
                        query=query,
                        platform=self.platform_name,
                    )
                
                results = data.get("data", {}).get("actor", {}).get("account", {}).get("nrql", {}).get("results", [])
                
                return QueryResult(
                    success=True,
                    data=results,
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
