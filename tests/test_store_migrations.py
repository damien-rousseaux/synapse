import sqlite3

import pytest

from knowledge.store import SCHEMA_VERSION, Store


def test_new_database_gets_version_and_reopens(tmp_path):
    store = Store(tmp_path)
    with store.connection() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        db.execute("UPDATE settings SET value='custom-model' WHERE key='llm_model'")
    reopened = Store(tmp_path)
    with reopened.connection() as db:
        assert db.execute("SELECT value FROM settings WHERE key='llm_model'").fetchone()[0] == 'custom-model'


def test_unversioned_database_is_migrated_without_losing_data(tmp_path):
    db_path = tmp_path / "knowledge.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.executescript("""
            CREATE TABLE sources (id TEXT PRIMARY KEY, name TEXT NOT NULL, path TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL DEFAULT 'directory', status TEXT NOT NULL DEFAULT 'new',
                last_ingested_at TEXT, last_hash TEXT, created_at TEXT NOT NULL);
            INSERT INTO sources (id,name,path,created_at) VALUES ('s','Source','/example','2026');
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT INTO settings VALUES ('llm_model','existing-model');
            CREATE TABLE proposals (id TEXT PRIMARY KEY, source_id TEXT, run_id TEXT,
                concept_path TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
                metadata TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL,
                reviewed_at TEXT, decision_reason TEXT, published_commit TEXT);
            INSERT INTO proposals (id,source_id,concept_path,title,body,metadata,created_at)
                VALUES ('p','s','page.md','Page','Original','{"type":"Concept"}','2026');
        """)
    store = Store(tmp_path)
    with store.connection() as db:
        source = db.execute("SELECT * FROM sources WHERE id='s'").fetchone()
        proposal = db.execute("SELECT * FROM proposals WHERE id='p'").fetchone()
        assert source['locator'] == '/example'
        assert proposal['body'] == 'Original' and proposal['operation'] == 'create'
        assert db.execute("SELECT value FROM settings WHERE key='llm_model'").fetchone()[0] == 'existing-model'
        assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_failed_migration_rolls_back_schema_and_version(tmp_path, monkeypatch):
    def failing_migration(db):
        db.execute("CREATE TABLE migration_marker (id INTEGER)")
        raise RuntimeError("migration failed")

    monkeypatch.setattr(Store, '_migrate_to_v1', staticmethod(failing_migration))
    with pytest.raises(RuntimeError, match='migration failed'):
        Store(tmp_path)
    with sqlite3.connect(tmp_path / 'knowledge.sqlite3') as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 0
        assert db.execute("SELECT name FROM sqlite_master WHERE name='migration_marker'").fetchone() is None


def test_newer_schema_is_rejected_without_changes(tmp_path):
    with sqlite3.connect(tmp_path / 'knowledge.sqlite3') as db:
        db.execute(f'PRAGMA user_version = {SCHEMA_VERSION + 1}')
    with pytest.raises(RuntimeError, match='plus récent'):
        Store(tmp_path)
    with sqlite3.connect(tmp_path / 'knowledge.sqlite3') as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == SCHEMA_VERSION + 1
