"""Custom API adapter for loading APIs from JSON configuration."""

import base64
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

from .base import BaseAdapter, QueryResult


class CustomAPIAdapter(BaseAdapter):
    """Adapter for custom REST APIs defined in JSON configuration."""
    
    def __init__(self, config_path: str | None = None):
        self.config_path = config_path or os.environ.get(
            "CUSTOM_APIS_PATH", "apis/custom_apis.json"
        )
        self.apis: dict[str, dict] = {}
        self.endpoints: dict[str, dict] = {}  # endpoint_id -> endpoint config
        self._load_config()
    
    @property
    def platform_name(self) -> str:
        return "custom_api"
    
    def _resolve_env_vars(self, value: str) -> str:
        """Replace {ENV_VAR} placeholders with actual values."""
        pattern = r'\{([A-Z_][A-Z0-9_]*)\}'
        
        def replacer(match):
            env_var = match.group(1)
            return os.environ.get(env_var, match.group(0))
        
        return re.sub(pattern, value, value) if isinstance(value, str) else value
    
    def _load_config(self):
        """Load API configuration from JSON file."""
        config_file = Path(self.config_path)
        
        if not config_file.exists():
            # Try relative to package
            package_dir = Path(__file__).parent.parent.parent
            config_file = package_dir / self.config_path
        
        if not config_file.exists():
            return
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            for api in config.get('apis', []):
                if not api.get('enabled', True):
                    continue
                
                api_id = api['id']
                self.apis[api_id] = api
                
                # Index endpoints
                for endpoint in api.get('endpoints', []):
                    full_id = f"{api_id}_{endpoint['id']}"
                    self.endpoints[full_id] = {
                        'api': api,
                        'endpoint': endpoint,
                    }
        
        except Exception as e:
            print(f"Warning: Failed to load custom APIs config: {e}")
    
    def reload_config(self):
        """Reload configuration from file."""
        self.apis.clear()
        self.endpoints.clear()
        self._load_config()
    
    def get_templates(self) -> dict[str, dict[str, Any]]:
        """Return templates from loaded API endpoints."""
        templates = {}
        
        for full_id, config in self.endpoints.items():
            api = config['api']
            endpoint = config['endpoint']
            
            # Build parameters dict
            params = {}
            for param_type in ['path', 'query', 'body']:
                for name, param_def in endpoint.get('parameters', {}).get(param_type, {}).items():
                    params[name] = {
                        'required': param_def.get('required', False),
                        'type': param_def.get('type', 'string'),
                        'description': param_def.get('description', ''),
                    }
                    if 'default' in param_def:
                        params[name]['default'] = param_def['default']
                    if 'enum' in param_def:
                        params[name]['enum'] = param_def['enum']
            
            templates[full_id] = {
                'description': f"[{api['name']}] {endpoint.get('description', endpoint['name'])}",
                'keywords': [api['name'].lower(), endpoint['name'].lower()],
                'api_id': api['id'],
                'endpoint_id': endpoint['id'],
                'method': endpoint['method'],
                'path': endpoint['path'],
                'parameters': params,
                'sample_request': endpoint.get('sample_request', {}),
            }
        
        return templates
    
    def get_schema(self) -> dict[str, Any]:
        """Return schema information for custom APIs."""
        return {
            'loaded_apis': list(self.apis.keys()),
            'total_endpoints': len(self.endpoints),
            'apis': {
                api_id: {
                    'name': api['name'],
                    'description': api.get('description', ''),
                    'base_url': api['base_url'],
                    'endpoints': [e['id'] for e in api.get('endpoints', [])]
                }
                for api_id, api in self.apis.items()
            }
        }
    
    def list_apis(self) -> list[dict[str, Any]]:
        """List all loaded APIs and their endpoints."""
        result = []
        for api_id, api in self.apis.items():
            api_info = {
                'id': api_id,
                'name': api['name'],
                'description': api.get('description', ''),
                'endpoints': []
            }
            for endpoint in api.get('endpoints', []):
                api_info['endpoints'].append({
                    'id': endpoint['id'],
                    'name': endpoint['name'],
                    'method': endpoint['method'],
                    'path': endpoint['path'],
                    'description': endpoint.get('description', ''),
                })
            result.append(api_info)
        return result
    
    def get_endpoint_info(self, api_id: str, endpoint_id: str) -> dict[str, Any] | None:
        """Get detailed information about a specific endpoint."""
        full_id = f"{api_id}_{endpoint_id}"
        if full_id not in self.endpoints:
            return None
        
        config = self.endpoints[full_id]
        endpoint = config['endpoint']
        
        return {
            'api_id': api_id,
            'endpoint_id': endpoint_id,
            'name': endpoint['name'],
            'description': endpoint.get('description', ''),
            'method': endpoint['method'],
            'path': endpoint['path'],
            'parameters': endpoint.get('parameters', {}),
            'sample_request': endpoint.get('sample_request', {}),
            'sample_response': endpoint.get('sample_response', {}),
        }
    
    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        """Generate API call description from intent."""
        # If specific endpoint requested
        if 'api_id' in context and 'endpoint_id' in context:
            full_id = f"{context['api_id']}_{context['endpoint_id']}"
            if full_id in self.endpoints:
                config = self.endpoints[full_id]
                endpoint = config['endpoint']
                return f"{endpoint['method']} {endpoint['path']}"
        
        # Try to match template
        template_name, extracted_params = self.match_template(intent)
        if template_name:
            template = self.get_templates()[template_name]
            return f"{template['method']} {template['path']}"
        
        return f"No matching API endpoint for: {intent}"
    
    def _build_auth_headers(self, api: dict) -> dict[str, str]:
        """Build authentication headers based on API config."""
        headers = {}
        auth = api.get('auth', {})
        auth_type = auth.get('type', 'none')
        
        if auth_type == 'bearer':
            token = os.environ.get(auth.get('token_env', ''), '')
            if token:
                headers['Authorization'] = f'Bearer {token}'
        
        elif auth_type == 'basic':
            username = os.environ.get(auth.get('username_env', ''), '')
            password = os.environ.get(auth.get('password_env', ''), '')
            if username:
                credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
                headers['Authorization'] = f'Basic {credentials}'
        
        elif auth_type == 'header':
            header_name = auth.get('header_name', '')
            header_value = auth.get('header_value_template', '')
            if header_name and header_value:
                headers[header_name] = self._resolve_env_vars(header_value)
        
        elif auth_type == 'headers':
            for header_name, header_value in auth.get('headers', {}).items():
                headers[header_name] = self._resolve_env_vars(header_value)
        
        elif auth_type == 'api_key':
            # API key is added as query param in execute_query
            pass
        
        return headers
    
    async def execute_query(self, query: str, **kwargs) -> QueryResult:
        """Execute API call."""
        # Extract api_id and endpoint_id from kwargs
        api_id = kwargs.get('api_id')
        endpoint_id = kwargs.get('endpoint_id')
        params = kwargs.get('params', {})
        
        if not api_id or not endpoint_id:
            return QueryResult(
                success=False,
                data=None,
                error="api_id and endpoint_id are required",
                query=query,
                platform=self.platform_name,
            )
        
        full_id = f"{api_id}_{endpoint_id}"
        if full_id not in self.endpoints:
            return QueryResult(
                success=False,
                data=None,
                error=f"Endpoint not found: {full_id}",
                query=query,
                platform=self.platform_name,
            )
        
        config = self.endpoints[full_id]
        api = config['api']
        endpoint = config['endpoint']
        
        # Build URL
        base_url = self._resolve_env_vars(api['base_url'])
        path = endpoint['path']
        
        # Replace path parameters
        for param_name, param_def in endpoint.get('parameters', {}).get('path', {}).items():
            if param_name in params:
                path = path.replace(f'{{{param_name}}}', str(params[param_name]))
            elif param_def.get('required'):
                return QueryResult(
                    success=False,
                    data=None,
                    error=f"Missing required path parameter: {param_name}",
                    query=query,
                    platform=self.platform_name,
                )
        
        url = f"{base_url.rstrip('/')}/{path.lstrip('/')}" if path else base_url
        
        # Build query parameters
        query_params = {}
        for param_name, param_def in endpoint.get('parameters', {}).get('query', {}).items():
            if param_name in params:
                query_params[param_name] = params[param_name]
            elif 'default' in param_def:
                query_params[param_name] = param_def['default']
            elif param_def.get('required'):
                return QueryResult(
                    success=False,
                    data=None,
                    error=f"Missing required query parameter: {param_name}",
                    query=query,
                    platform=self.platform_name,
                )
        
        # Add API key if needed
        auth = api.get('auth', {})
        if auth.get('type') == 'api_key':
            api_key = os.environ.get(auth.get('api_key_env', ''), '')
            if api_key:
                query_params[auth.get('api_key_param', 'api_key')] = api_key
        
        # Build body
        body = None
        if endpoint['method'] in ['POST', 'PUT', 'PATCH']:
            body = {}
            for param_name, param_def in endpoint.get('parameters', {}).get('body', {}).items():
                if param_name in params:
                    body[param_name] = params[param_name]
                elif 'default' in param_def:
                    body[param_name] = param_def['default']
                elif param_def.get('required'):
                    return QueryResult(
                        success=False,
                        data=None,
                        error=f"Missing required body parameter: {param_name}",
                        query=query,
                        platform=self.platform_name,
                    )
        
        # Build headers
        headers = self._build_auth_headers(api)
        headers.update(endpoint.get('headers', {}))
        
        # Execute request
        try:
            async with httpx.AsyncClient() as client:
                response = await client.request(
                    method=endpoint['method'],
                    url=url,
                    params=query_params if query_params else None,
                    json=body if body else None,
                    headers=headers,
                    timeout=30.0,
                )
                
                # Try to parse JSON response
                try:
                    data = response.json()
                except:
                    data = response.text
                
                return QueryResult(
                    success=response.is_success,
                    data={
                        'status_code': response.status_code,
                        'body': data,
                    },
                    error=None if response.is_success else f"HTTP {response.status_code}",
                    query=f"{endpoint['method']} {url}",
                    platform=self.platform_name,
                )
        
        except Exception as e:
            return QueryResult(
                success=False,
                data=None,
                error=str(e),
                query=f"{endpoint['method']} {url}",
                platform=self.platform_name,
            )
    
    async def call_api(
        self,
        api_id: str,
        endpoint_id: str,
        **params
    ) -> QueryResult:
        """Convenience method to call an API endpoint."""
        return await self.execute_query(
            query=f"{api_id}/{endpoint_id}",
            api_id=api_id,
            endpoint_id=endpoint_id,
            params=params,
        )
