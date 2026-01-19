"""Tests for the adapters."""

import pytest

from src.adapters import NerdGraphAdapter, SplunkAdapter, KubectlAdapter


class TestNerdGraphAdapter:
    """Tests for NerdGraph adapter."""
    
    @pytest.fixture
    def adapter(self):
        return NerdGraphAdapter(api_key="test-key", account_id="12345")
    
    @pytest.mark.asyncio
    async def test_generate_error_rate_query(self, adapter):
        """Test error rate query generation."""
        query = await adapter.generate_query(
            "error rate",
            {"app_name": "my-app", "time_range": "1 hour ago"}
        )
        assert "error" in query.lower()
        assert "my-app" in query
        assert "SINCE" in query
    
    @pytest.mark.asyncio
    async def test_generate_response_time_query(self, adapter):
        """Test response time query generation."""
        query = await adapter.generate_query(
            "response time",
            {"app_name": "my-app"}
        )
        assert "duration" in query.lower() or "average" in query.lower()
    
    @pytest.mark.asyncio
    async def test_generate_throughput_query(self, adapter):
        """Test throughput query generation."""
        query = await adapter.generate_query("throughput", {})
        assert "count" in query.lower() or "rate" in query.lower()
    
    def test_get_templates(self, adapter):
        """Test getting templates."""
        templates = adapter.get_templates()
        assert "error_rate" in templates
        assert "response_time" in templates
        assert "throughput" in templates
    
    def test_get_schema(self, adapter):
        """Test getting schema."""
        schema = adapter.get_schema()
        assert "functions" in schema
        assert "clauses" in schema


class TestSplunkAdapter:
    """Tests for Splunk adapter."""
    
    @pytest.fixture
    def adapter(self):
        return SplunkAdapter(host="localhost", token="test-token")
    
    @pytest.mark.asyncio
    async def test_generate_error_search(self, adapter):
        """Test error search query generation."""
        query = await adapter.generate_query(
            "search for errors",
            {"index": "production", "time_range": "-1h"}
        )
        assert "index=" in query.lower()
        assert "error" in query.lower()
    
    @pytest.mark.asyncio
    async def test_generate_timechart(self, adapter):
        """Test timechart query generation."""
        query = await adapter.generate_query(
            "events over time",
            {"index": "main"}
        )
        assert "timechart" in query.lower() or "stats" in query.lower()
    
    def test_get_templates(self, adapter):
        """Test getting templates."""
        templates = adapter.get_templates()
        assert "error_search" in templates
        assert "timechart" in templates
    
    def test_get_schema(self, adapter):
        """Test getting schema."""
        schema = adapter.get_schema()
        assert "common_commands" in schema
        assert "stats_functions" in schema


class TestKubectlAdapter:
    """Tests for kubectl adapter."""
    
    @pytest.fixture
    def adapter(self):
        return KubectlAdapter(namespace="default")
    
    @pytest.mark.asyncio
    async def test_generate_get_pods(self, adapter):
        """Test get pods command generation."""
        command = await adapter.generate_query(
            "list pods",
            {"namespace": "production"}
        )
        assert "kubectl" in command
        assert "get pods" in command or "get pod" in command
        assert "-n production" in command
    
    @pytest.mark.asyncio
    async def test_generate_get_logs(self, adapter):
        """Test get logs command generation."""
        command = await adapter.generate_query(
            "get logs",
            {"pod_name": "my-pod", "namespace": "default"}
        )
        assert "kubectl" in command
        assert "logs" in command
        assert "my-pod" in command
    
    @pytest.mark.asyncio
    async def test_generate_describe_pod(self, adapter):
        """Test describe pod command generation."""
        command = await adapter.generate_query(
            "describe pod details",
            {"pod_name": "my-pod"}
        )
        assert "kubectl" in command
        assert "describe" in command.lower() or "get" in command.lower()
    
    def test_get_templates(self, adapter):
        """Test getting templates."""
        templates = adapter.get_templates()
        assert "get_pods" in templates
        assert "get_logs" in templates
        assert "get_deployments" in templates
    
    def test_get_schema(self, adapter):
        """Test getting schema."""
        schema = adapter.get_schema()
        assert "resource_types" in schema
        assert "common_operations" in schema
