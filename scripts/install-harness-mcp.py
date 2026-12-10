#!/usr/bin/env python3
"""Opt-in project-scoped MCP registration in the parent harness."""

from __future__ import annotations

import json
from pathlib import Path
import sys


def main() -> int:
    project = Path(__file__).resolve().parents[1]
    harness = project.parent
    config_dir = harness / ".warp"
    config_path = config_dir / ".mcp.json"
    config_dir.mkdir(parents=True, exist_ok=True)
    if config_path.exists():
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            print(f"Configuration existante illisible; aucune modification : {exc}", file=sys.stderr)
            return 1
    else:
        config = {}
    servers = config.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        print("La clé mcpServers existante n’est pas un objet JSON.", file=sys.stderr)
        return 1
    if "knowledge-local" in servers:
        print("Le serveur knowledge-local existe déjà; aucune modification effectuée.")
        return 0
    command = project / ".knowledge-venv" / "bin" / "knowledge-mcp"
    if not command.exists():
        print("Installez d’abord le projet avec ./start-local.sh.", file=sys.stderr)
        return 1
    servers["knowledge-local"] = {
        "command": str(command),
        "args": [],
        "env": {"KNOWLEDGE_HOME": str(project / "data")},
        "working_directory": str(project),
    }
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Serveur MCP ajouté à {config_path}")
    print("Warp demandera l’approbation du serveur de portée projet avant son démarrage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
