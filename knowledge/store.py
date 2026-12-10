"""SQLite operational store and local Git-backed canonical bundle store."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from typing import Any, Iterator
import uuid


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, home: Path):
        self.home = home.resolve()
        self.home.mkdir(parents=True, exist_ok=True)
        self.db_path = self.home / "knowledge.sqlite3"
        self.bundle_path = self.home / "bundles"
        self.bundle_path.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.db_path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self) -> None:
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    path TEXT NOT NULL UNIQUE,
                    kind TEXT NOT NULL DEFAULT 'directory',
                    status TEXT NOT NULL DEFAULT 'new',
                    last_ingested_at TEXT,
                    last_hash TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(source_id, relative_path)
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS document_search USING fts5(
                    document_id UNINDEXED, title, path UNINDEXED, content
                );
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    files_seen INTEGER NOT NULL DEFAULT 0,
                    files_changed INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    id TEXT PRIMARY KEY,
                    source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
                    run_id TEXT REFERENCES runs(id) ON DELETE SET NULL,
                    concept_path TEXT NOT NULL,
                    operation TEXT NOT NULL DEFAULT 'create',
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT,
                    decision_reason TEXT,
                    published_commit TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS extraction_runs (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    review_required INTEGER NOT NULL DEFAULT 1,
                    files_selected INTEGER NOT NULL DEFAULT 0,
                    files_processed INTEGER NOT NULL DEFAULT 0,
                    proposals_created INTEGER NOT NULL DEFAULT 0,
                    proposals_published INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );
                CREATE TABLE IF NOT EXISTS extraction_run_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES extraction_runs(id) ON DELETE CASCADE,
                    document_id TEXT NOT NULL,
                    relative_path TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued',
                    proposals_created INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    UNIQUE(run_id, document_id)
                );
                CREATE TABLE IF NOT EXISTS extraction_state (
                    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
                    relative_path TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    status TEXT NOT NULL,
                    extraction_run_id TEXT REFERENCES extraction_runs(id) ON DELETE SET NULL,
                    processed_at TEXT NOT NULL,
                    PRIMARY KEY(source_id, relative_path)
                );
                """
            )
            db.executemany(
                "INSERT OR IGNORE INTO settings(key,value) VALUES (?,?)",
                [("llm_provider", "openai"), ("llm_model", "gpt-6-luna")],
            )
            db.execute(
                "INSERT OR IGNORE INTO settings(key,value) VALUES ('semantic_review_required','true')"
            )
            extraction_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(extraction_runs)")
            }
            if "review_required" not in extraction_columns:
                db.execute(
                    "ALTER TABLE extraction_runs ADD COLUMN review_required INTEGER NOT NULL DEFAULT 1"
                )
            if "proposals_published" not in extraction_columns:
                db.execute(
                    "ALTER TABLE extraction_runs ADD COLUMN proposals_published INTEGER NOT NULL DEFAULT 0"
                )
            proposal_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(proposals)")
            }
            if "operation" not in proposal_columns:
                db.execute(
                    "ALTER TABLE proposals ADD COLUMN operation TEXT NOT NULL DEFAULT 'create'"
                )

    def event(self, kind: str, payload: dict[str, Any]) -> None:
        with self.connection() as db:
            db.execute(
                "INSERT INTO events VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), kind, json.dumps(payload), utcnow()),
            )

    def ensure_git(self) -> None:
        if not (self.bundle_path / ".git").exists():
            subprocess.run(["git", "init", "-q", str(self.bundle_path)], check=True)
            subprocess.run(
                ["git", "-C", str(self.bundle_path), "config", "user.name", "Knowledge Local"],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(self.bundle_path), "config", "user.email", "knowledge@localhost"],
                check=True,
            )
            (self.bundle_path / "index.md").write_text(
                "---\ntitle: Knowledge local\nokf_version: \"0.3\"\n---\n\n# Knowledge local\n",
                encoding="utf-8",
            )
            subprocess.run(
                ["git", "-C", str(self.bundle_path), "add", "index.md"], check=True
            )
            subprocess.run(
                ["git", "-C", str(self.bundle_path), "commit", "-qm", "Initialize knowledge bundle"],
                check=True,
            )

    def commit_bundle(self, message: str) -> str:
        self.ensure_git()
        subprocess.run(["git", "-C", str(self.bundle_path), "add", "-A"], check=True)
        changed = subprocess.run(
            ["git", "-C", str(self.bundle_path), "diff", "--cached", "--quiet"],
            check=False,
        )
        if changed.returncode == 0:
            return self.current_commit()
        subprocess.run(
            ["git", "-C", str(self.bundle_path), "commit", "-qm", message[:120]], check=True
        )
        return self.current_commit()

    def current_commit(self) -> str:
        self.ensure_git()
        return subprocess.check_output(
            ["git", "-C", str(self.bundle_path), "rev-parse", "HEAD"], text=True
        ).strip()

    def list_concepts(self) -> list[dict[str, Any]]:
        from .okf import parse_concept

        result = []
        if not self.bundle_path.exists():
            return result
        for path in sorted(self.bundle_path.rglob("*.md")):
            if ".git" in path.parts or path.name in {"index.md", "log.md"}:
                continue
            try:
                concept = parse_concept(
                    path.relative_to(self.bundle_path).as_posix(),
                    path.read_text(encoding="utf-8"),
                )
            except (UnicodeDecodeError, ValueError):
                continue
            if concept:
                result.append(
                    {
                        "id": concept.id,
                        "path": concept.path,
                        "type": concept.type,
                        "title": concept.title,
                        "description": concept.description,
                        "body": concept.body,
                        "metadata": concept.metadata,
                    }
                )
        return result


def default_home() -> Path:
    return Path(os.environ.get("KNOWLEDGE_HOME", Path.cwd() / "data")).expanduser()
