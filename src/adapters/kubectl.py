"""Kubectl adapter for Kubernetes operations."""

import asyncio
import os
from typing import Any

from .base import BaseAdapter, QueryResult


class KubectlAdapter(BaseAdapter):
    """Adapter for kubectl commands and Kubernetes operations."""
    
    def __init__(
        self,
        kubeconfig: str | None = None,
        context: str | None = None,
        namespace: str = "default",
    ):
        self.kubeconfig = kubeconfig or os.environ.get("KUBECONFIG")
        self.context = context or os.environ.get("KUBE_CONTEXT")
        self.namespace = namespace or os.environ.get("KUBE_NAMESPACE", "default")
    
    @property
    def platform_name(self) -> str:
        return "kubectl"
    
    def get_templates(self) -> dict[str, dict[str, Any]]:
        """Return kubectl command templates."""
        return {
            "get_pods": {
                "description": "List pods in namespace",
                "keywords": ["pods", "list pods", "get pods", "show pods"],
                "command": "kubectl get pods -n {namespace} -o {output}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                    "output": {"required": False, "default": "wide"},
                },
            },
            "get_pods_status": {
                "description": "Get pods with specific status",
                "keywords": ["pod status", "failing pods", "pending pods", "running pods"],
                "command": "kubectl get pods -n {namespace} --field-selector=status.phase={status}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                    "status": {"required": False, "default": "Running"},
                },
            },
            "describe_pod": {
                "description": "Describe specific pod",
                "keywords": ["describe", "pod details", "pod info"],
                "command": "kubectl describe pod {pod_name} -n {namespace}",
                "parameters": {
                    "pod_name": {"required": True},
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_logs": {
                "description": "Get pod logs",
                "keywords": ["logs", "pod logs", "container logs"],
                "command": "kubectl logs {pod_name} -n {namespace} --tail={lines}{container_flag}",
                "parameters": {
                    "pod_name": {"required": True},
                    "namespace": {"required": False, "default": "default"},
                    "lines": {"required": False, "default": "100"},
                    "container": {"required": False},
                },
            },
            "get_deployments": {
                "description": "List deployments",
                "keywords": ["deployments", "list deployments", "get deployments"],
                "command": "kubectl get deployments -n {namespace} -o {output}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                    "output": {"required": False, "default": "wide"},
                },
            },
            "get_services": {
                "description": "List services",
                "keywords": ["services", "list services", "get services", "svc"],
                "command": "kubectl get services -n {namespace} -o {output}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                    "output": {"required": False, "default": "wide"},
                },
            },
            "get_events": {
                "description": "Get cluster events",
                "keywords": ["events", "cluster events", "warnings", "errors"],
                "command": "kubectl get events -n {namespace} --sort-by='.lastTimestamp'",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_nodes": {
                "description": "List cluster nodes",
                "keywords": ["nodes", "list nodes", "cluster nodes", "workers"],
                "command": "kubectl get nodes -o {output}",
                "parameters": {
                    "output": {"required": False, "default": "wide"},
                },
            },
            "top_pods": {
                "description": "Get pod resource usage",
                "keywords": ["pod cpu", "pod memory", "resource usage", "top pods"],
                "command": "kubectl top pods -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "top_nodes": {
                "description": "Get node resource usage",
                "keywords": ["node cpu", "node memory", "cluster resources", "top nodes"],
                "command": "kubectl top nodes",
                "parameters": {},
            },
            "get_configmaps": {
                "description": "List configmaps",
                "keywords": ["configmaps", "configs", "cm"],
                "command": "kubectl get configmaps -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_secrets": {
                "description": "List secrets",
                "keywords": ["secrets", "list secrets"],
                "command": "kubectl get secrets -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_ingress": {
                "description": "List ingress resources",
                "keywords": ["ingress", "ingresses", "routes"],
                "command": "kubectl get ingress -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_pvc": {
                "description": "List persistent volume claims",
                "keywords": ["pvc", "volumes", "persistent volumes", "storage"],
                "command": "kubectl get pvc -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "get_all": {
                "description": "Get all resources in namespace",
                "keywords": ["all resources", "everything", "all"],
                "command": "kubectl get all -n {namespace}",
                "parameters": {
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "rollout_status": {
                "description": "Check deployment rollout status",
                "keywords": ["rollout", "deployment status", "rollout status"],
                "command": "kubectl rollout status deployment/{deployment_name} -n {namespace}",
                "parameters": {
                    "deployment_name": {"required": True},
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "scale_deployment": {
                "description": "Scale deployment replicas",
                "keywords": ["scale", "replicas", "scale deployment"],
                "command": "kubectl scale deployment/{deployment_name} --replicas={replicas} -n {namespace}",
                "parameters": {
                    "deployment_name": {"required": True},
                    "replicas": {"required": True},
                    "namespace": {"required": False, "default": "default"},
                },
            },
            "custom_command": {
                "description": "Execute custom kubectl command",
                "keywords": [],
                "command": "kubectl {command}",
                "parameters": {
                    "command": {"required": True},
                },
            },
        }
    
    def get_schema(self) -> dict[str, Any]:
        """Return schema information for kubectl commands."""
        return {
            "resource_types": [
                "pods", "deployments", "services", "configmaps", "secrets",
                "nodes", "namespaces", "ingress", "persistentvolumeclaims",
                "replicasets", "daemonsets", "statefulsets", "jobs", "cronjobs",
            ],
            "common_operations": {
                "read": ["get", "describe", "logs", "top", "explain"],
                "modify": ["create", "apply", "edit", "patch", "delete"],
                "debug": ["exec", "port-forward", "cp", "attach"],
                "cluster": ["cluster-info", "api-resources", "api-versions"],
            },
            "output_formats": ["wide", "yaml", "json", "name", "custom-columns"],
            "field_selectors": {
                "pods": ["status.phase", "spec.nodeName", "spec.restartPolicy"],
                "common": ["metadata.name", "metadata.namespace"],
            },
            "label_selectors": {
                "description": "Use -l or --selector",
                "examples": ["app=nginx", "environment=prod", "version!=v1"],
            },
            "namespaces": {
                "system": ["kube-system", "kube-public", "kube-node-lease"],
                "default": "default",
            },
        }
    
    async def generate_query(self, intent: str, context: dict[str, Any]) -> str:
        """Generate kubectl command from natural language intent."""
        template_name, extracted_params = self.match_template(intent)
        
        # Use namespace from context or default
        if "namespace" not in context:
            context["namespace"] = self.namespace
        
        if template_name:
            template = self.get_templates()[template_name]
            command = template["command"]
            
            # Merge extracted params with context
            params = {**extracted_params, **context}
            
            # Apply defaults for missing parameters
            for param_name, param_def in template["parameters"].items():
                if param_name not in params:
                    if "default" in param_def:
                        params[param_name] = param_def["default"]
                    elif param_def.get("required", False):
                        return f"Error: Missing required parameter '{param_name}'"
            
            # Handle special case for container flag in logs
            if template_name == "get_logs":
                params["container_flag"] = f" -c {params['container']}" if params.get("container") else ""
            
            # Format the command
            try:
                return command.format(**params)
            except KeyError as e:
                return f"Error: Missing required parameter {e}"
        
        return f"Could not generate command for intent: {intent}. Try specifying the resource type (pods, deployments, services, etc.)"
    
    async def execute_query(self, query: str) -> QueryResult:
        """Execute kubectl command."""
        # Build base command with config options
        cmd = query
        
        if self.kubeconfig:
            cmd = cmd.replace("kubectl ", f"kubectl --kubeconfig={self.kubeconfig} ", 1)
        
        if self.context:
            cmd = cmd.replace("kubectl ", f"kubectl --context={self.context} ", 1)
        
        try:
            # Execute command
            process = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                return QueryResult(
                    success=False,
                    data=None,
                    error=stderr.decode() if stderr else "Command failed",
                    query=query,
                    platform=self.platform_name,
                )
            
            output = stdout.decode() if stdout else ""
            
            return QueryResult(
                success=True,
                data={"output": output, "lines": output.strip().split("\n") if output.strip() else []},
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
