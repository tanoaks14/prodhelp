"""Tests for the intent router."""

import pytest

from src.router import IntentRouter, Platform


class TestIntentRouter:
    """Tests for intent router."""
    
    @pytest.fixture
    def router(self):
        return IntentRouter()
    
    def test_classify_newrelic_query(self, router):
        """Test classification of New Relic queries."""
        result = router.classify("What's the error rate for my application?")
        assert result.platform == Platform.NEWRELIC
        assert result.confidence > 0.5
    
    def test_classify_splunk_query(self, router):
        """Test classification of Splunk queries."""
        result = router.classify("Search for error logs in Splunk")
        assert result.platform == Platform.SPLUNK
        assert result.confidence > 0.5
    
    def test_classify_kubectl_query(self, router):
        """Test classification of kubectl queries."""
        result = router.classify("List all pods in the production namespace")
        assert result.platform == Platform.KUBECTL
        assert result.confidence > 0.5
    
    def test_classify_ambiguous_query(self, router):
        """Test classification of ambiguous queries."""
        result = router.classify("Show me some data")
        # Should return unknown or low confidence
        assert result.confidence < 0.5 or result.platform == Platform.UNKNOWN
    
    def test_parameter_extraction_newrelic(self, router):
        """Test parameter extraction for New Relic queries."""
        result = router.classify("error rate for my-service")
        assert "app_name" in result.extracted_params or result.intent == "error_rate"
    
    def test_parameter_extraction_kubectl(self, router):
        """Test parameter extraction for kubectl queries."""
        result = router.classify("list pods in production namespace")
        if result.extracted_params:
            assert "namespace" in result.extracted_params
    
    def test_suggest_platform(self, router):
        """Test platform suggestions."""
        suggestions = router.suggest_platform("pods deployment kubernetes")
        platforms = [s[0] for s in suggestions]
        assert Platform.KUBECTL in platforms
    
    def test_specific_platform_keywords(self, router):
        """Test specific platform keyword detection."""
        # NerdGraph specific
        result = router.classify("query nerdgraph for metrics")
        assert result.platform == Platform.NEWRELIC
        
        # SPL specific
        result = router.classify("write an SPL query")
        assert result.platform == Platform.SPLUNK
        
        # K8s specific
        result = router.classify("kubectl get deployments")
        assert result.platform == Platform.KUBECTL
