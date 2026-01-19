"""CLI to print MCP tool readiness status.

Usage:
  python -m src.status_cli            # pretty table
  python -m src.status_cli --json     # raw JSON
"""

import argparse
import json
from typing import Any

# Import the server module to reuse its status collection
from src import server


def format_table(status: dict[str, Any]) -> str:
    lines = []
    lines.append("=== prodhelp MCP tool status ===")
    lines.append("Services:")
    for svc in status.get("services", []):
        name = svc.get("name", "?")
        ready = svc.get("ready", False)
        state = "OK" if ready else "MISSING"
        missing_list = svc.get("missing", []) or []
        extra = []
        if name == "custom_api":
            extra.append(f"apis={svc.get('apis_loaded', 0)}")
            extra.append(f"endpoints={svc.get('endpoints_loaded', 0)}")
        suffix = ""
        if missing_list:
            suffix = f" (missing: {', '.join(missing_list)})"
        if extra:
            suffix = (suffix + " " if suffix else " ") + f"[{', '.join(extra)}]"
        lines.append(f"  - {name}: {state}{suffix}")
    overall = "All services ready" if status.get("ready") else "Some services missing configuration"
    lines.append(overall)
    hint = status.get("hint")
    if hint and not status.get("ready"):
        lines.append(f"Hint: {hint}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Print MCP tool readiness status")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    args = parser.parse_args()

    status = server._collect_status()

    if args.json:
        print(json.dumps(status, indent=2))
    else:
        print(format_table(status))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
