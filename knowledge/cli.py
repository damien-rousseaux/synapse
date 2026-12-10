"""Command-line entry point for local use."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


def main() -> None:
    parser = argparse.ArgumentParser(prog="knowledge")
    sub = parser.add_subparsers(dest="command", required=True)
    start = sub.add_parser("start", help="Démarrer la console Knowledge en local.")
    start.add_argument("--source", default=None, help="Répertoire local à enregistrer (ex. ../).")
    start.add_argument("--ingest", action="store_true", help="Indexer immédiatement la source.")
    start.add_argument("--host", default="127.0.0.1", help="Adresse d’écoute (défaut : loopback).")
    start.add_argument("--port", type=int, default=8765)
    start.add_argument("--no-browser", action="store_true")
    sub.add_parser("mcp", help="Démarrer le serveur MCP stdio.")
    args = parser.parse_args()

    if args.command == "mcp":
        from .mcp_server import main as mcp_main
        mcp_main()
        return

    from .service import KnowledgeService
    from .store import Store, default_home

    service = KnowledgeService(Store(default_home()))
    if args.source:
        source = service.add_source(args.source)
        print(f"Source locale : {source['name']} ({source['id']})")
        if args.ingest:
            result = service.ingest(source["id"])
            print(f"Ingestion terminée : {result['files_seen']} fichiers, "
                  f"{result['files_changed']} nouveaux/modifiés.")

    import uvicorn
    import webbrowser
    url = f"http://{args.host}:{args.port}"
    print(f"Knowledge Console : {url}")
    if not args.no_browser and args.host in {"127.0.0.1", "localhost"}:
        webbrowser.open(url)
    uvicorn.run("knowledge.api:app", host=args.host, port=args.port, log_level="info")
