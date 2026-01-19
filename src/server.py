"""Main MCP server for multi-platform observability tools."""

import os
import json
import shutil
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from src.adapters import (
    CouchbaseAdapter,
    CustomAPIAdapter,
    ElasticsearchAdapter,
    KubectlAdapter,
    NerdGraphAdapter,
    PostgresAdapter,
    SplunkAdapter,
)
from src.router import IntentRouter, Platform

# Load environment variables from .env file
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)
else:
    load_dotenv()  # Try default locations

# Initialize FastMCP server
mcp = FastMCP(
    "prodhelp",
)

# Initialize adapters
nerdgraph_adapter = NerdGraphAdapter()
splunk_adapter = SplunkAdapter()
kubectl_adapter = KubectlAdapter()
custom_api_adapter = CustomAPIAdapter()
postgres_adapter = PostgresAdapter()
elastic_adapter = ElasticsearchAdapter()
couchbase_adapter = CouchbaseAdapter()

# Initialize intent router
router = IntentRouter()

# Platform adapter mapping
ADAPTERS = {
    Platform.NEWRELIC: nerdgraph_adapter,
    Platform.SPLUNK: splunk_adapter,
    Platform.KUBECTL: kubectl_adapter,
}

# Tool registry (for discovery responses)
TOOL_NAMES = [
    "query",
    "newrelic_query",
    "splunk_query",
    "kubectl_command",
    "postgres_query",
    "elasticsearch_query",
    "couchbase_query",
    "list_templates",
    "get_schema",
    "status",
    "tool_status",
    "system_query",
    "list_custom_apis",
    "get_api_endpoint_info",
    "call_custom_api",
    "reload_custom_apis",
]


@mcp.tool()
async def query(
    text: str,
    platform: str = "",
    execute: bool = False,
    context_json: str = "",
) -> dict[str, Any]:
    """
    Generate or execute a query from natural language.
    
    Args:
        text: Natural language description of what you want to query
        platform: Optional platform override (newrelic, splunk, kubectl). 
                  If not specified, auto-detects from the query.
        execute: If True, execute the query and return results. If False, just return the generated query.
        context: Optional context dictionary with additional parameters like app_name, namespace, etc.
    
    Returns:
        Dictionary with generated query and optionally execution results
    """
    # Parse optional context JSON
    try:
        context = json.loads(context_json) if context_json else {}
    except Exception:
        context = {}
    
    # Determine platform
    if platform:
        try:
            target_platform = Platform(platform.lower())
        except ValueError:
            return {
                "error": f"Unknown platform: {platform}. Supported: newrelic, splunk, kubectl",
                "success": False,
            }
    else:
        classification = router.classify(text)
        target_platform = classification.platform
        
        if target_platform == Platform.UNKNOWN:
            suggestions = router.suggest_platform(text)
            return {
                "error": "Could not determine target platform",
                "suggestions": suggestions,
                "hint": "Try specifying a platform or use platform-specific keywords",
                "success": False,
            }
        
        # Merge extracted params into context
        context = {**classification.extracted_params, **context}
    
    # Get adapter
    adapter = ADAPTERS.get(target_platform)
    if not adapter:
        return {
            "error": f"No adapter available for platform: {target_platform}",
            "success": False,
        }
    
    # Generate query
    generated_query = await adapter.generate_query(text, context)
    
    result = {
        "platform": target_platform.value,
        "query": generated_query,
        "success": True,
    }
    
    # Execute if requested
    if execute:
        execution_result = await adapter.execute_query(generated_query)
        result["execution"] = {
            "success": execution_result.success,
            "data": execution_result.data,
            "error": execution_result.error,
        }
    
    return result


@mcp.tool()
async def newrelic_query(
    intent: str,
    app_name: str = "",
    account_id: str = "",
    time_range: str = "1 hour ago",
    execute: bool = False,
) -> dict[str, Any]:
    """
    Generate or execute a New Relic NRQL query.
    
    Args:
        intent: Natural language description (e.g., "error rate", "response time", "throughput")
        app_name: Application name to query (uses default if not specified)
        account_id: New Relic account ID (uses env var if not specified)
        time_range: Time range for the query (e.g., "1 hour ago", "30 minutes ago")
        execute: If True, execute the query via NerdGraph API
    
    Returns:
        Dictionary with NRQL query and optionally execution results
    """
    context = {
        "time_range": time_range,
    }
    if app_name:
        context["app_name"] = app_name
    if account_id:
        nerdgraph_adapter.account_id = account_id
    
    nrql = await nerdgraph_adapter.generate_query(intent, context)
    
    result = {
        "platform": "newrelic",
        "nrql": nrql,
        "success": True,
    }
    
    if execute:
        execution_result = await nerdgraph_adapter.execute_query(nrql)
        result["execution"] = {
            "success": execution_result.success,
            "data": execution_result.data,
            "error": execution_result.error,
        }
    
    return result


@mcp.tool()
async def splunk_query(
    intent: str,
    index: str = "*",
    time_range: str = "-1h",
    execute: bool = False,
) -> dict[str, Any]:
    """
    Generate or execute a Splunk SPL query.
    
    Args:
        intent: Natural language description (e.g., "search errors", "count events", "top messages")
        index: Splunk index to search (default: all indexes)
        time_range: Time range (e.g., "-1h", "-24h", "-7d")
        execute: If True, execute the query via Splunk REST API
    
    Returns:
        Dictionary with SPL query and optionally execution results
    """
    context = {
        "index": index,
        "time_range": time_range,
    }
    
    spl = await splunk_adapter.generate_query(intent, context)
    
    result = {
        "platform": "splunk",
        "spl": spl,
        "success": True,
    }
    
    if execute:
        execution_result = await splunk_adapter.execute_query(spl)
        result["execution"] = {
            "success": execution_result.success,
            "data": execution_result.data,
            "error": execution_result.error,
        }
    
    return result


@mcp.tool()
async def kubectl_command(
    intent: str,
    namespace: str = "default",
    resource_name: str = "",
    execute: bool = False,
) -> dict[str, Any]:
    """
    Generate or execute a kubectl command.
    
    Args:
        intent: Natural language description (e.g., "list pods", "get logs", "show deployments")
        namespace: Kubernetes namespace (default: default)
        resource_name: Optional specific resource name (pod, deployment, etc.)
        execute: If True, execute the command
    
    Returns:
        Dictionary with kubectl command and optionally execution results
    """
    context = {
        "namespace": namespace,
    }
    if resource_name:
        context["pod_name"] = resource_name
        context["deployment_name"] = resource_name
    
    command = await kubectl_adapter.generate_query(intent, context)
    
    result = {
        "platform": "kubectl",
        "command": command,
        "success": True,
    }
    
    if execute:
        execution_result = await kubectl_adapter.execute_query(command)
        result["execution"] = {
            "success": execution_result.success,
            "data": execution_result.data,
            "error": execution_result.error,
        }
    
    return result


@mcp.tool()
async def list_templates(platform: str = "") -> dict[str, Any]:
    """
    List available query templates for all or specific platforms.
    
    Args:
        platform: Optional platform filter (newrelic, splunk, kubectl)
    
    Returns:
        Dictionary of available templates by platform
    """
    templates = {}
    
    if platform is None or platform.lower() == "newrelic":
        templates["newrelic"] = {
            name: {"description": t["description"], "parameters": t["parameters"]}
            for name, t in nerdgraph_adapter.get_templates().items()
        }
    
    if platform is None or platform.lower() == "splunk":
        templates["splunk"] = {
            name: {"description": t["description"], "parameters": t["parameters"]}
            for name, t in splunk_adapter.get_templates().items()
        }
    
    if platform is None or platform.lower() == "kubectl":
        templates["kubectl"] = {
            name: {"description": t["description"], "parameters": t["parameters"]}
            for name, t in kubectl_adapter.get_templates().items()
        }
    
    return {"templates": templates}


@mcp.tool()
async def get_schema(platform: str) -> dict[str, Any]:
    """
    Get schema/reference information for a platform's query language.
    
    Args:
        platform: Platform name (newrelic, splunk, kubectl)
    
    Returns:
        Schema information including common commands, fields, functions
    """
    platform_lower = platform.lower()
    
    if platform_lower == "newrelic":
        return {"platform": "newrelic", "schema": nerdgraph_adapter.get_schema()}
    elif platform_lower == "splunk":
        return {"platform": "splunk", "schema": splunk_adapter.get_schema()}
    elif platform_lower == "kubectl":
        return {"platform": "kubectl", "schema": kubectl_adapter.get_schema()}
    else:
        return {"error": f"Unknown platform: {platform}"}


def _collect_status() -> dict[str, Any]:
    """Gather readiness information for all adapters."""

    def check_newrelic():
        missing = []
        if not (nerdgraph_adapter.api_key or os.environ.get("NEW_RELIC_API_KEY")):
            missing.append("NEW_RELIC_API_KEY")
        if not (nerdgraph_adapter.account_id or os.environ.get("NEW_RELIC_ACCOUNT_ID")):
            missing.append("NEW_RELIC_ACCOUNT_ID")
        return {
            "name": "newrelic",
            "ready": len(missing) == 0,
            "missing": missing,
        }

    def check_splunk():
        missing = []
        host = splunk_adapter.host
        token = splunk_adapter.token or os.environ.get("SPLUNK_TOKEN")
        user = splunk_adapter.username or os.environ.get("SPLUNK_USERNAME")
        pwd = splunk_adapter.password or os.environ.get("SPLUNK_PASSWORD")
        if not host:
            missing.append("SPLUNK_HOST")
        if not token and not (user and pwd):
            missing.append("SPLUNK_TOKEN or SPLUNK_USERNAME/SPLUNK_PASSWORD")
        return {
            "name": "splunk",
            "ready": len(missing) == 0,
            "missing": missing,
        }

    def check_kubectl():
        missing = []
        kubeconfig = kubectl_adapter.kubeconfig or os.environ.get("KUBECONFIG")
        if kubeconfig:
            if not os.path.exists(os.path.expanduser(kubeconfig)):
                missing.append(f"KUBECONFIG path not found: {kubeconfig}")
        else:
            missing.append("KUBECONFIG (optional if in default location)")
        if not shutil.which("kubectl"):
            missing.append("kubectl binary not in PATH")
        return {
            "name": "kubectl",
            "ready": len(missing) == 0,
            "missing": missing,
        }

    def check_custom_api():
        missing = []
        if not custom_api_adapter.endpoints:
            missing.append("No custom API endpoints loaded (edit apis/custom_apis.json or set CUSTOM_APIS_PATH)")
        return {
            "name": "custom_api",
            "ready": len(missing) == 0,
            "missing": missing,
            "apis_loaded": len(custom_api_adapter.apis),
            "endpoints_loaded": len(custom_api_adapter.endpoints),
        }

    services = [
        check_newrelic(),
        check_splunk(),
        check_kubectl(),
        check_custom_api(),
        {
            "name": "postgres",
            "ready": bool(postgres_adapter.dsn),
            "missing": [] if postgres_adapter.dsn else ["POSTGRES_DSN"],
        },
        {
            "name": "elasticsearch",
            "ready": bool(elastic_adapter.url),
            "missing": [] if elastic_adapter.url else ["ELASTICSEARCH_URL"],
        },
        {
            "name": "couchbase",
            "ready": bool(couchbase_adapter.connstr and couchbase_adapter.username and couchbase_adapter.password),
            "missing": []
            if couchbase_adapter.connstr and couchbase_adapter.username and couchbase_adapter.password
            else ["COUCHBASE_CONNSTR", "COUCHBASE_USERNAME", "COUCHBASE_PASSWORD"],
        },
    ]

    return {
        "ready": all(item.get("ready", False) for item in services),
        "services": services,
        "hint": "Set missing environment variables or configuration values to enable each tool",
    }


@mcp.tool()
async def status() -> dict[str, Any]:
    """Return readiness status for all tools and adapters."""
    return _collect_status()


@mcp.tool()
async def tool_status() -> dict[str, Any]:
    """
    Alias for `status`. Natural-language hint:
    - "get status of all tools"
    - "show readiness"
    - "health check"
    """
    return _collect_status()


@mcp.tool()
async def system_query(text: str) -> dict[str, Any]:
    """
    Handle natural-language requests about server tools and readiness.

    Examples:
    - "get status of all tools"
    - "show readiness/health"
    - "list tools"
    - "list templates for kubectl"
    """
    norm = (text or "").strip().lower()

    # Status / health
    status_keywords = ["status", "health", "ready", "readiness", "diagnose", "check"]
    if any(k in norm for k in status_keywords):
        return {"action": "status", **_collect_status()}

    # List available tools
    if ("list tools" in norm) or ("what tools" in norm) or ("tools available" in norm):
        return {"action": "list_tools", "tools": TOOL_NAMES}

    # List templates, optionally for a platform
    if "list templates" in norm or "templates" in norm:
        # Try to detect platform keyword
        platform = None
        for candidate in ("newrelic", "splunk", "kubectl"):
            if candidate in norm:
                platform = candidate
                break
        templates = await list_templates(platform or "")
        return {"action": "list_templates", **templates}

    return {
        "action": "unknown",
        "message": "Unrecognized system query. Try: 'get status of all tools', 'list tools', or 'list templates for kubectl'",
        "tools": TOOL_NAMES,
    }


@mcp.resource("templates://{platform}")
async def get_platform_templates(platform: str) -> str:
    """Get templates for a specific platform as a resource."""
    templates = await list_templates(platform)
    if "templates" in templates and platform in templates["templates"]:
        import json
        return json.dumps(templates["templates"][platform], indent=2)
    return f"No templates found for platform: {platform}"


# =============================================================================
# Custom API Tools
# =============================================================================

@mcp.tool()
async def list_custom_apis() -> dict[str, Any]:
    """
    List all available custom APIs loaded from configuration.
    
    Returns:
        Dictionary with list of APIs and their endpoints
    """
    return {
        "apis": custom_api_adapter.list_apis(),
        "total_apis": len(custom_api_adapter.apis),
        "total_endpoints": len(custom_api_adapter.endpoints),
    }


@mcp.tool()
async def get_api_endpoint_info(
    api_id: str,
    endpoint_id: str,
) -> dict[str, Any]:
    """
    Get detailed information about a specific API endpoint.
    
    Args:
        api_id: The API identifier (e.g., "github_issues", "pagerduty")
        endpoint_id: The endpoint identifier (e.g., "list_issues", "list_incidents")
    
    Returns:
        Endpoint details including parameters, sample request/response
    """
    info = custom_api_adapter.get_endpoint_info(api_id, endpoint_id)
    if info:
        return {"success": True, **info}
    return {
        "success": False,
        "error": f"Endpoint not found: {api_id}/{endpoint_id}",
    }


@mcp.tool()
async def call_custom_api(
    api_id: str,
    endpoint_id: str,
    params_json: str = "{}",
) -> dict[str, Any]:
    """
    Call a custom API endpoint.
    
    Args:
        api_id: The API identifier (e.g., "github_issues", "pagerduty")
        endpoint_id: The endpoint identifier (e.g., "list_issues", "list_incidents")
        params: Parameters for the API call (path, query, and body params combined)
    
    Returns:
        API response with status code and body
    
    Examples:
        - call_custom_api("github_issues", "list_issues", {"owner": "microsoft", "repo": "vscode"})
        - call_custom_api("pagerduty", "list_incidents", {"limit": 10})
    """
    try:
        params = json.loads(params_json) if params_json else {}
    except Exception:
        params = {}
    result = await custom_api_adapter.call_api(api_id, endpoint_id, **params)
    
    return {
        "success": result.success,
        "data": result.data,
        "error": result.error,
        "request": result.query,
    }


@mcp.tool()
async def reload_custom_apis() -> dict[str, Any]:
    """
    Reload custom API configuration from JSON file.
    
    Use this after modifying the apis/custom_apis.json file.
    
    Returns:
        Status and count of loaded APIs/endpoints
    """
    custom_api_adapter.reload_config()
    return {
        "success": True,
        "message": "Configuration reloaded",
        "apis_loaded": len(custom_api_adapter.apis),
        "endpoints_loaded": len(custom_api_adapter.endpoints),
    }


# =============================================================================
# Database / Search Tools
# =============================================================================


@mcp.tool()
async def postgres_query(sql: str, execute: bool = True) -> dict[str, Any]:
    """
    Execute a PostgreSQL SQL statement.

    Requires: POSTGRES_DSN (e.g., postgresql://user:pass@host:5432/db)
    Install deps: pip install -e .[db]
    """
    if not execute:
        return {"sql": sql, "success": True}
    result = await postgres_adapter.execute_query(sql)
    return {
        "success": result.success,
        "data": result.data,
        "error": result.error,
        "request": result.query,
    }


@mcp.tool()
async def elasticsearch_query(index: str, query: str = "*", size: int = 10, execute: bool = True) -> dict[str, Any]:
    """
    Run a query_string search against an Elasticsearch index.

    Requires: ELASTICSEARCH_URL, optional ELASTICSEARCH_USERNAME/PASSWORD
    """
    if not execute:
        return {"index": index, "query": query, "size": size, "success": True}
    result = await elastic_adapter.execute_query(query, index=index, size=size)
    return {
        "success": result.success,
        "data": result.data,
        "error": result.error,
        "request": result.query,
    }


@mcp.tool()
async def couchbase_query(statement: str, execute: bool = True) -> dict[str, Any]:
    """
    Execute a N1QL query against Couchbase.

    Requires: COUCHBASE_CONNSTR, COUCHBASE_USERNAME, COUCHBASE_PASSWORD
    Install deps: pip install -e .[db]
    """
    if not execute:
        return {"statement": statement, "success": True}
    result = await couchbase_adapter.execute_query(statement)
    return {
        "success": result.success,
        "data": result.data,
        "error": result.error,
        "request": result.query,
    }


@mcp.prompt()
def observability_help() -> str:
    """Get help on using the observability tools."""
    return """
# Multi-Platform Observability MCP Server

This server provides unified access to multiple observability platforms:

## Supported Platforms

### New Relic (NerdGraph/NRQL)
- Query application performance metrics
- Get error rates, response times, throughput
- Access infrastructure metrics

### Splunk (SPL)
- Search logs and events
- Create time-based charts
- Analyze patterns and anomalies

### Kubernetes (kubectl)
- List and describe resources
- Get pod logs
- Check cluster status

## Example Queries

**Natural Language (auto-detect platform):**
- "What's the error rate for my-app?"
- "Search for errors in the last hour"
- "List pods in production namespace"

**Platform-Specific:**
- newrelic_query: "error rate" for app_name="my-service"
- splunk_query: "top errors" in index="production"
- kubectl_command: "get logs" for pod "my-pod"

## Available Tools
1. `query` - Auto-detect platform from natural language
2. `newrelic_query` - Generate/execute NRQL queries
3. `splunk_query` - Generate/execute SPL queries
4. `kubectl_command` - Generate/execute kubectl commands
5. `list_templates` - View available query templates
6. `get_schema` - Get query language reference
7. `status` / `tool_status` - Readiness for all adapters
8. `system_query` - Natural-language for status, listing tools/templates
"""


def main():
    """Run the MCP server."""
    status_info = _collect_status()

    print("=== prodhelp MCP server ===")
    print("Transport: stdio (no TCP port; started by MCP client)")
    print("Tools: " + ", ".join(TOOL_NAMES))
    print(
        "Custom APIs loaded:",
        status_info["services"][3].get("apis_loaded", 0),
        "apis /",
        status_info["services"][3].get("endpoints_loaded", 0),
        "endpoints",
    )
    print("Service readiness:")
    for svc in status_info["services"]:
        state = "OK" if svc["ready"] else "MISSING"
        missing = ", ".join(svc.get("missing", [])) if not svc["ready"] else ""
        print(f"  - {svc['name']}: {state}" + (f" ({missing})" if missing else ""))
    if not status_info["ready"]:
        print("Hint:", status_info.get("hint", ""))
    else:
        print("All services ready")
    print("================================")

    mcp.run()


if __name__ == "__main__":
    main()
