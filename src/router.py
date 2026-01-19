"""Intent router for classifying natural language queries to appropriate platforms."""

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Platform(Enum):
    """Supported platforms."""
    NEWRELIC = "newrelic"
    SPLUNK = "splunk"
    KUBECTL = "kubectl"
    UNKNOWN = "unknown"


@dataclass
class ClassifiedIntent:
    """Result of intent classification."""
    platform: Platform
    confidence: float
    intent: str
    extracted_params: dict[str, Any]


class IntentRouter:
    """Routes natural language queries to appropriate platform adapters."""
    
    # Platform-specific keyword patterns
    PLATFORM_PATTERNS: dict[Platform, list[str]] = {
        Platform.NEWRELIC: [
            r"\bnew\s*relic\b",
            r"\bnerdgraph\b",
            r"\bnrql\b",
            r"\bapm\b",
            r"\bapdex\b",
            r"\btransaction\b",
            r"\bthroughput\b",
            r"\berror\s*rate\b",
            r"\bresponse\s*time\b",
            r"\binfrastructure\s*metrics?\b",
            r"\berror\s*spike\b",
            r"\baffected\s*(endpoints?|services?)\b",
            r"\bdatabase\s*performance\b",
            r"\bhost\s*resources?\b",
            r"\bdistributed\s*trace\b",
            r"\bservice\s*map\b",
            r"\bdeployment\s*correlation\b",
            r"\bdebug\b",
            r"\bfailure.*count\b",
            r"\berror.*segregation\b",
            r"\blatency\b",
            r"\bavailability\b",
            r"\bfailed.*endpoints?\b",
            r"\breason.*code\b",
            r"\bstatus\s*code\b",
            r"\bendpoint.*performance\b",
            r"\bservice.*call\b",
            r"\bdb.*query\b",
            r"\buser.*impact\b",
            # Tier 1: Deployment & Release
            r"\bdeployment\s*compar",
            r"\bbefore\s*after\b",
            r"\bversion\s*errors?\b",
            r"\brollback\s*validat",
            r"\bcanary\s*(health|deployment)\b",
            r"\brecent\s*changes?\b",
            r"\bdeployment\s*timeline\b",
            r"\brelease\s*compar",
            # Tier 1: Capacity & Resource
            r"\bmemory\s*leak\b",
            r"\bthread\s*pool\b",
            r"\bconnection\s*pool\b",
            r"\bqueue\s*depth\b",
            r"\brate\s*limit",
            r"\bautoscal",
            r"\bcapacity\s*forecast\b",
            r"\bresource\s*saturation\b",
            r"\bcapacity\s*planning\b",
            # Tier 1: Business/Revenue
            r"\bcheckout\s*funnel\b",
            r"\brevenue\s*impact\b",
            r"\bcritical\s*transactions?\b",
            r"\bsla\s*(compliance|breach)\b",
            r"\buser\s*journey\b",
            r"\bcart\s*abandon",
            r"\bconversion\s*(rate|impact)\b",
            r"\bbusiness\s*impact\b",
        ],
        Platform.SPLUNK: [
            r"\bsplunk\b",
            r"\bspl\b",
            r"\bindex\s*=",
            r"\bsourcetype\b",
            r"\btimechart\b",
            r"\beventstats\b",
            r"\blogs?\b",
            r"\bevents?\b",
            r"\bsearch\s+logs?\b",
            r"\broot\s*cause\b",
            r"\berror\s*timeline\b",
            r"\baffected\s*services?\b",
            r"\bdependency\s*failures?\b",
            r"\bresource\s*exhaustion\b",
            r"\brequest\s*tracing\b",
            r"\bdatabase\s*issues?\b",
            r"\bapi\s*errors?\b",
            # Tier 1: Deployment logs
            r"\bdeployment\s*logs?\b",
            r"\bversion\s*(error\s*)?logs?\b",
            r"\brollback\s*logs?\b",
            # Tier 1: Capacity logs
            r"\bmemory\s*leak\s*logs?\b",
            r"\bconnection\s*pool\s*logs?\b",
            r"\bqueue\s*backlog\b",
            r"\brate\s*limit\s*logs?\b",
            # Tier 1: Business logs
            r"\bcheckout\s*errors?\b",
            r"\bpayment\s*errors?\b",
            r"\bcritical\s*transaction\s*logs?\b",
            r"\bsla\s*breach\s*logs?\b",
            r"\buser\s*journey\s*logs?\b",
        ],
        Platform.KUBECTL: [
            r"\bkubectl\b",
            r"\bkubernetes\b",
            r"\bk8s\b",
            r"\bpods?\b",
            r"\bdeployments?\b",
            r"\bservices?\b",
            r"\bnamespaces?\b",
            r"\bnodes?\b",
            r"\bconfigmaps?\b",
            r"\bsecrets?\b",
            r"\bingress\b",
            r"\brollout\b",
            r"\bscale\b",
            r"\bcluster\b",
            r"\breplicas?\b",
        ],
    }
    
    # Intent patterns with parameter extraction
    INTENT_PATTERNS: dict[str, dict[str, Any]] = {
        # P1 Incident patterns
        "p1_critical_metrics": {
            "patterns": [r"p1.*critical|critical.*metrics|incident.*dashboard|health.*check"],
            "platform": Platform.NEWRELIC,
            "extract": [
                (r"(for|in|of)\s+(\w[\w-]*)", "app_name", 2),
            ],
        },
        "p1_error_spike": {
            "patterns": [r"p1.*error.*spike|error.*spike|anomaly.*detection|spike.*analysis"],
            "platform": Platform.NEWRELIC,
            "extract": [
                (r"(for|in|of)\s+(\w[\w-]*)", "app_name", 2),
            ],
        },
        "p1_root_cause": {
            "patterns": [r"p1.*root.*cause|root.*cause.*analysis|incident.*diagnosis|p1.*outage"],
            "platform": Platform.SPLUNK,
            "extract": [
                (r"index\s*[=:]\s*(\w+)", "index", 1),
            ],
        },
        
        # New Relic patterns
        "error_rate": {
            "patterns": [r"error\s*rate", r"errors?\s*(for|in|of)", r"how\s*many\s*errors"],
            "platform": Platform.NEWRELIC,
            "extract": [
                (r"(for|in|of)\s+(\w[\w-]*)", "app_name", 2),
                (r"last\s+(\d+)\s*(minute|hour|day)s?", "time_range", 0),
            ],
        },
        "response_time": {
            "patterns": [r"response\s*time", r"latency", r"how\s*slow", r"performance"],
            "platform": Platform.NEWRELIC,
            "extract": [
                (r"(for|in|of)\s+(\w[\w-]*)", "app_name", 2),
            ],
        },
        "throughput": {
            "patterns": [r"throughput", r"requests?\s*per", r"traffic"],
            "platform": Platform.NEWRELIC,
            "extract": [],
        },
        
        # Splunk patterns
        "search_errors": {
            "patterns": [r"search\s*(for)?\s*errors?", r"find\s*errors?", r"error\s*logs?"],
            "platform": Platform.SPLUNK,
            "extract": [
                (r"index\s*[=:]\s*(\w+)", "index", 1),
                (r"last\s+(\d+)\s*(minute|hour|day)s?", "time_range", 0),
            ],
        },
        "search_keyword": {
            "patterns": [r"search\s+for\s+['\"]?(\w+)['\"]?", r"find\s+['\"]?(\w+)['\"]?"],
            "platform": Platform.SPLUNK,
            "extract": [
                (r"search\s+for\s+['\"]?(\w+)['\"]?", "keyword", 1),
                (r"find\s+['\"]?(\w+)['\"]?", "keyword", 1),
            ],
        },
        
        # Kubectl patterns
        "get_pods": {
            "patterns": [r"(list|get|show)\s*pods?", r"pods?\s*(status|state)"],
            "platform": Platform.KUBECTL,
            "extract": [
                (r"(in|namespace)\s+(\w+)", "namespace", 2),
            ],
        },
        "get_logs": {
            "patterns": [r"(get|show|view)\s*logs?", r"logs?\s*(for|from)"],
            "platform": Platform.KUBECTL,
            "extract": [
                (r"(for|from)\s+(\w[\w-]+)", "pod_name", 2),
                (r"(in|namespace)\s+(\w+)", "namespace", 2),
            ],
        },
        "get_deployments": {
            "patterns": [r"(list|get|show)\s*deployments?"],
            "platform": Platform.KUBECTL,
            "extract": [
                (r"(in|namespace)\s+(\w+)", "namespace", 2),
            ],
        },
        "scale_deployment": {
            "patterns": [r"scale\s+(up|down)?", r"replicas?\s*to\s*(\d+)"],
            "platform": Platform.KUBECTL,
            "extract": [
                (r"deployment\s+(\w[\w-]+)", "deployment_name", 1),
                (r"to\s+(\d+)", "replicas", 1),
            ],
        },
    }
    
    def classify(self, query: str) -> ClassifiedIntent:
        """Classify a natural language query to determine platform and intent."""
        query_lower = query.lower()
        
        # First, try to match specific intent patterns
        for intent_name, intent_config in self.INTENT_PATTERNS.items():
            for pattern in intent_config["patterns"]:
                if re.search(pattern, query_lower):
                    # Extract parameters
                    params = {}
                    for extract_pattern, param_name, group in intent_config.get("extract", []):
                        match = re.search(extract_pattern, query_lower)
                        if match:
                            params[param_name] = match.group(group)
                    
                    return ClassifiedIntent(
                        platform=intent_config["platform"],
                        confidence=0.9,
                        intent=intent_name,
                        extracted_params=params,
                    )
        
        # Fall back to platform keyword matching
        platform_scores: dict[Platform, float] = {p: 0.0 for p in Platform}
        
        for platform, patterns in self.PLATFORM_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    platform_scores[platform] += 1.0
        
        # Get the highest scoring platform
        max_platform = max(platform_scores, key=lambda p: platform_scores[p])
        max_score = platform_scores[max_platform]
        
        if max_score > 0:
            return ClassifiedIntent(
                platform=max_platform,
                confidence=min(max_score / 3.0, 0.8),  # Cap at 0.8 for keyword-only match
                intent="general",
                extracted_params={},
            )
        
        return ClassifiedIntent(
            platform=Platform.UNKNOWN,
            confidence=0.0,
            intent="unknown",
            extracted_params={},
        )
    
    def suggest_platform(self, query: str) -> list[tuple[Platform, str]]:
        """Suggest which platforms might be able to handle a query."""
        suggestions = []
        query_lower = query.lower()
        
        for platform, patterns in self.PLATFORM_PATTERNS.items():
            matched_keywords = []
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    matched_keywords.append(pattern.replace(r"\b", "").replace("\\s*", " "))
            
            if matched_keywords:
                suggestions.append((
                    platform,
                    f"Matched keywords: {', '.join(matched_keywords[:3])}"
                ))
        
        return suggestions
