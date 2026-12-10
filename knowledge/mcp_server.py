"""Minimal MCP stdio server exposing the shared Knowledge use cases.

The line-oriented JSON-RPC transport keeps installation self-contained; tools
are compatible with MCP stdio clients and intentionally never publish.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from .service import KnowledgeService
from .store import Store, default_home

TOOLS = [
    {
        "name": "search_knowledge",
        "description": "Recherche lexicale dans les sources indexées avec références.",
        "inputSchema": {"type": "object", "properties": {
            "query": {"type": "string"}, "limit": {"type": "integer", "default": 10}},
            "required": ["query"]},
    },
    {
        "name": "get_context",
        "description": "Retourne des extraits sourcés pour une tâche; contexte versionné.",
        "inputSchema": {"type": "object", "properties": {
            "task": {"type": "string"}, "limit": {"type": "integer", "default": 6}},
            "required": ["task"]},
    },
    {
        "name": "get_knowledge",
        "description": "Lit une connaissance publiée par son identifiant OKF.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}},
                        "required": ["id"]},
    },
    {
        "name": "get_related_knowledge",
        "description": "Explore les liens Markdown entre concepts publiés.",
        "inputSchema": {"type": "object", "properties": {
            "id": {"type": "string"}, "depth": {"type": "integer", "default": 1}},
            "required": ["id"]},
    },
    {
        "name": "propose_knowledge_update",
        "description": "Crée une proposition en attente de revue humaine; ne publie jamais.",
        "inputSchema": {"type": "object", "properties": {
            "title": {"type": "string"}, "body": {"type": "string"},
            "type": {"type": "string", "default": "Concept"},
            "metadata": {"type": "object"}, "concept_path": {"type": "string"}},
            "required": ["title", "body"]},
    },
    {
        "name": "analyze_knowledge_impact",
        "description": "Recherche les documents lexicalement liés à un changement.",
        "inputSchema": {"type": "object", "properties": {"change": {"type": "string"}},
                        "required": ["change"]},
    },
    {
        "name": "validate_knowledge",
        "description": "Vérifie une proposition sans l'approuver ni la publier.",
        "inputSchema": {"type": "object", "properties": {"proposal_id": {"type": "string"}},
                        "required": ["proposal_id"]},
    },
]


def dispatch(service: KnowledgeService, name: str, args: dict[str, Any]) -> Any:
    if name == "search_knowledge":
        return service.search(args["query"], args.get("limit", 10))
    if name == "get_context":
        results = service.search(args["task"], args.get("limit", 6))
        return {"snapshot": service.store.current_commit(), "evidence": results}
    if name == "get_knowledge":
        item = service.get_knowledge(args["id"])
        if item is None:
            raise ValueError("Connaissance introuvable.")
        return item
    if name == "get_related_knowledge":
        return service.related(args["id"], args.get("depth", 1))
    if name == "propose_knowledge_update":
        return service.propose(args)
    if name == "analyze_knowledge_impact":
        return service.impact(args["change"])
    if name == "validate_knowledge":
        return service.validate_proposal(args["proposal_id"])
    raise ValueError(f"Outil inconnu : {name}")


def main() -> None:
    service = KnowledgeService(Store(default_home()))
    for line in sys.stdin:
        try:
            message = json.loads(line)
            method = message.get("method")
            request_id = message.get("id")
            if method == "notifications/initialized":
                continue
            if method == "initialize":
                result = {
                    "protocolVersion": message.get("params", {}).get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "knowledge-local", "version": "0.1.0"},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                params = message.get("params", {})
                try:
                    value = dispatch(service, params["name"], params.get("arguments", {}))
                    result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}],
                              "structuredContent": value if isinstance(value, dict) else {"result": value}}
                except Exception as exc:
                    result = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
            else:
                if request_id is None:
                    continue
                print(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": {
                    "code": -32601, "message": f"Method not found: {method}"}}, ensure_ascii=False), flush=True)
                continue
            if request_id is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result},
                                 ensure_ascii=False), flush=True)
        except Exception as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {
                "code": -32603, "message": str(exc)}}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
