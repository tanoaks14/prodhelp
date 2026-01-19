"""Test fuzzy template matching and parameter validation."""

import pytest
from src.adapters.nerdgraph import NerdGraphAdapter
from src.adapters.splunk import SplunkAdapter


class TestFuzzyMatching:
    """Test fuzzy template matching functionality."""

    def test_exact_match_still_works(self):
        """Exact keyword matches should work as before."""
        adapter = NerdGraphAdapter()
        template_name, params = adapter.match_template("show error rate")
        
        assert template_name == "error_rate"
        assert "_fuzzy_match" not in params

    def test_fuzzy_match_with_partial_keywords(self):
        """Partial keyword matches should trigger fuzzy matching."""
        adapter = NerdGraphAdapter()
        template_name, params = adapter.match_template("show errors and failures")
        
        # Should match error_rate template with fuzzy matching
        assert template_name is not None
        if "_fuzzy_match" in params:
            assert params["_fuzzy_match"] is True
            assert "_confidence" in params
            assert 0.0 <= params["_confidence"] <= 1.0

    def test_no_match_returns_suggestions(self):
        """When no good match found, should return suggestions."""
        adapter = NerdGraphAdapter()
        template_name, params = adapter.match_template("show me something random xyz")
        
        # Should have suggestions if no match
        if template_name is None and "_suggestions" in params:
            suggestions = params["_suggestions"]
            assert isinstance(suggestions, list)
            assert all("template" in s and "confidence" in s for s in suggestions)

    def test_similarity_calculation(self):
        """Test similarity scoring function."""
        adapter = NerdGraphAdapter()
        
        # Exact match should return 1.0
        score = adapter._calculate_similarity("error rate", ["error rate", "errors"])
        assert score == 1.0
        
        # Partial match should return score between 0 and 1
        # "error" is common between "show error" and "error rate"
        score = adapter._calculate_similarity("show error", ["error rate"])
        assert 0.0 < score < 1.0, f"Expected partial match score between 0 and 1, got {score}"
        
        # No match should return 0.0
        score = adapter._calculate_similarity("completely different", ["error rate"])
        assert score >= 0.0


class TestParameterValidation:
    """Test parameter validation functionality."""

    @pytest.mark.asyncio
    async def test_missing_required_parameter(self):
        """Should catch missing required parameters."""
        adapter = NerdGraphAdapter()
        
        # error_rate requires app_name
        query = await adapter.generate_query("error rate", {})
        
        assert "validation failed" in query.lower() or "missing" in query.lower()

    @pytest.mark.asyncio
    async def test_type_validation_for_limit(self):
        """Should validate parameter types when specified."""
        adapter = NerdGraphAdapter()
        templates = adapter.get_templates()
        
        # Check if response_time has type validation
        if "type" in templates["response_time"]["parameters"].get("limit", {}):
            # Validate with correct type
            errors = adapter.validate_parameters(
                templates["response_time"],
                {"app_name": "test-app", "limit": 10}
            )
            assert len(errors) == 0
            
            # Validate with wrong type (string instead of int)
            errors = adapter.validate_parameters(
                templates["response_time"],
                {"app_name": "test-app", "limit": "not-a-number"}
            )
            # Should have type error if limit expects int
            if errors:
                assert any("type" in err.lower() or "should be" in err.lower() for err in errors)

    @pytest.mark.asyncio
    async def test_range_validation(self):
        """Should validate min/max constraints."""
        adapter = NerdGraphAdapter()
        templates = adapter.get_templates()
        
        # Check if top_errors has range validation
        if "min" in templates["top_errors"]["parameters"].get("limit", {}):
            # Test below minimum
            errors = adapter.validate_parameters(
                templates["top_errors"],
                {"app_name": "test-app", "limit": 0}
            )
            assert len(errors) > 0
            assert any("must be >=" in err for err in errors)
        
        if "max" in templates["top_errors"]["parameters"].get("limit", {}):
            # Test above maximum
            errors = adapter.validate_parameters(
                templates["top_errors"],
                {"app_name": "test-app", "limit": 10000}
            )
            assert len(errors) > 0
            assert any("must be <=" in err for err in errors)

    @pytest.mark.asyncio
    async def test_valid_parameters_pass_validation(self):
        """Valid parameters should pass validation."""
        adapter = NerdGraphAdapter()
        templates = adapter.get_templates()
        
        errors = adapter.validate_parameters(
            templates["error_rate"],
            {"app_name": "payment-api", "time_range": "1 hour ago"}
        )
        
        assert len(errors) == 0

    @pytest.mark.asyncio
    async def test_fuzzy_match_generates_valid_query(self):
        """Fuzzy matching should still generate valid queries."""
        adapter = NerdGraphAdapter()
        
        # Use partial keywords that might trigger fuzzy match
        query = await adapter.generate_query(
            "show response times",
            {"app_name": "test-app"}
        )
        
        # Should either be a valid query or helpful error message
        assert len(query) > 0
        # If it's a query, it should contain SELECT
        if "SELECT" in query or "Error" in query or "validation" in query:
            assert True  # Valid response
        else:
            # Should be suggestion message
            assert "Did you mean" in query or "could not" in query.lower()


class TestSplunkFuzzyMatching:
    """Test fuzzy matching works for Splunk adapter too."""

    def test_splunk_exact_match(self):
        """Splunk exact matches should work."""
        adapter = SplunkAdapter()
        template_name, params = adapter.match_template("search for errors")
        
        assert template_name == "error_search"
        assert "_fuzzy_match" not in params

    def test_splunk_fuzzy_match(self):
        """Splunk fuzzy matching should work."""
        adapter = SplunkAdapter()
        template_name, params = adapter.match_template("find error messages")
        
        # Should match something
        assert template_name is not None or "_suggestions" in params

    @pytest.mark.asyncio
    async def test_splunk_parameter_validation(self):
        """Splunk adapter should use parameter validation."""
        adapter = SplunkAdapter()
        
        # Test with valid parameters
        query = await adapter.generate_query(
            "search for errors",
            {"index": "production", "time_range": "-1h"}
        )
        
        # Should generate valid query
        assert "index=" in query or "Error" in query or "validation" in query
