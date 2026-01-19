"""Base adapter interface for query generation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class QueryResult:
    """Result from query execution."""
    success: bool
    data: Any
    error: str | None = None
    query: str | None = None
    platform: str | None = None


class BaseAdapter(ABC):
    """Base class for all platform adapters."""
    
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Return the platform name (e.g., 'newrelic', 'splunk', 'kubernetes')."""
        pass
    
    @abstractmethod
    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        """
        Generate a query from natural language intent.
        
        Args:
            intent: Natural language description of what to query
            context: Additional context (time range, filters, etc.)
        
        Returns:
            Generated query string
        """
        pass
    
    @abstractmethod
    async def execute_query(self, query: str) -> QueryResult:
        """
        Execute a query and return results.
        
        Args:
            query: The query to execute
        
        Returns:
            QueryResult with data or error
        """
        pass
    
    @abstractmethod
    def get_schema(self) -> dict[str, Any]:
        """
        Return schema information for query assistance.
        
        Returns:
            Dictionary containing schema, metrics, available fields, etc.
        """
        pass
    
    @abstractmethod
    def get_templates(self) -> dict[str, dict[str, Any]]:
        """
        Return available query templates.
        
        Returns:
            Dictionary of template name -> template definition
        """
        pass
    
    def _calculate_similarity(self, intent: str, keywords: list[str]) -> float:
        """
        Calculate similarity score between intent and template keywords.
        
        Args:
            intent: Natural language intent (lowercase)
            keywords: List of template keywords
        
        Returns:
            Similarity score between 0.0 and 1.0
        """
        if not keywords:
            return 0.0
        
        # Exact keyword match
        if any(kw in intent for kw in keywords):
            return 1.0
        
        # Partial word matching
        intent_words = set(intent.split())
        max_score = 0.0
        
        for keyword in keywords:
            keyword_words = set(keyword.split())
            if not keyword_words:
                continue
            
            # Calculate Jaccard similarity
            intersection = len(intent_words & keyword_words)
            union = len(intent_words | keyword_words)
            
            if union > 0:
                score = intersection / union
                max_score = max(max_score, score)
        
        return max_score
    
    def match_template(self, intent: str) -> tuple[str | None, dict[str, Any]]:
        """
        Find a matching template for the given intent with fuzzy matching.
        
        Args:
            intent: Natural language intent
        
        Returns:
            Tuple of (template_name, extracted_parameters) or (None, {})
            If fuzzy match found, includes suggestions in extracted_parameters
        """
        templates = self.get_templates()
        intent_lower = intent.lower()
        
        # Try exact matching first
        for name, template in templates.items():
            keywords = template.get("keywords", [])
            if any(kw in intent_lower for kw in keywords):
                return name, {}
        
        # Fuzzy matching: find similar templates
        similarities = []
        for name, template in templates.items():
            keywords = template.get("keywords", [])
            score = self._calculate_similarity(intent_lower, keywords)
            if score > 0.0:
                similarities.append((name, score, template.get("description", "")))
        
        if similarities:
            # Sort by score descending
            similarities.sort(key=lambda x: x[1], reverse=True)
            
            # If best match is above threshold, use it
            best_name, best_score, best_desc = similarities[0]
            if best_score >= 0.3:  # 30% similarity threshold
                # Return best match with confidence indicator
                return best_name, {"_fuzzy_match": True, "_confidence": best_score}
            
            # Otherwise, provide suggestions
            suggestions = [
                {"template": name, "description": desc, "confidence": score}
                for name, score, desc in similarities[:5]  # Top 5 suggestions
            ]
            return None, {"_suggestions": suggestions}
        
        return None, {}
    
    def validate_parameters(self, template: dict[str, Any], params: dict[str, Any]) -> list[str]:
        """
        Validate parameters match template requirements.
        
        Args:
            template: Template definition with parameters spec
            params: Actual parameters provided
        
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        param_defs = template.get("parameters", {})
        
        for param_name, param_def in param_defs.items():
            # Check required parameters
            if param_def.get("required") and param_name not in params:
                errors.append(
                    f"Missing required parameter '{param_name}': {param_def.get('description', 'No description')}"
                )
            
            # Type validation if parameter is provided
            if param_name in params and "type" in param_def:
                expected_type = param_def["type"]
                actual_value = params[param_name]
                
                # Map type names to Python types
                type_map = {
                    "str": str,
                    "string": str,
                    "int": int,
                    "integer": int,
                    "float": float,
                    "bool": bool,
                    "boolean": bool,
                }
                
                if isinstance(expected_type, str) and expected_type in type_map:
                    expected_type = type_map[expected_type]
                
                if not isinstance(actual_value, expected_type):
                    errors.append(
                        f"Parameter '{param_name}' should be {expected_type.__name__}, got {type(actual_value).__name__}"
                    )
            
            # Range validation for numeric parameters
            if param_name in params:
                actual_value = params[param_name]
                
                if "min" in param_def and isinstance(actual_value, (int, float)):
                    if actual_value < param_def["min"]:
                        errors.append(
                            f"Parameter '{param_name}' must be >= {param_def['min']}, got {actual_value}"
                        )
                
                if "max" in param_def and isinstance(actual_value, (int, float)):
                    if actual_value > param_def["max"]:
                        errors.append(
                            f"Parameter '{param_name}' must be <= {param_def['max']}, got {actual_value}"
                        )
        
        return errors
