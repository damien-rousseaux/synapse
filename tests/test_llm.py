from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from knowledge.api import create_app
from knowledge.llm import DEFAULT_MODEL, KEYRING_ACCOUNT, KEYRING_SERVICE
from knowledge.service import KnowledgeService
from knowledge.store import Store


def test_llm_defaults_and_model_settings_are_persisted(tmp_path: Path):
    service = KnowledgeService(Store(tmp_path / "app"))
    assert service.llm.settings() == {"provider": "openai", "model": DEFAULT_MODEL}
    assert service.llm.semantic_review_required() is True

    updated = service.llm.update("openai", "gpt-6-luna")

    assert updated == {"provider": "openai", "model": "gpt-6-luna"}
    service.llm.update("openai", "gpt-6-luna", semantic_review_required=False)
    assert service.llm.semantic_review_required() is False
    service.llm.update("openai", "gpt-6-luna", semantic_review_required=True)
    assert service.llm.semantic_review_required() is True
    try:
        service.llm.update("unknown-provider", "gpt-6-luna")
    except ValueError as error:
        assert "OpenAI" in str(error)
    else:
        raise AssertionError("Unsupported providers must be rejected")


def test_key_api_never_returns_or_persists_secret(tmp_path, monkeypatch):
    saved = {}
    monkeypatch.setattr(
        "knowledge.llm.keyring.get_keyring", lambda: SimpleNamespace(priority=1)
    )
    monkeypatch.setattr(
        "knowledge.llm.keyring.set_password",
        lambda service, account, value: saved.update({(service, account): value}),
    )
    monkeypatch.setattr(
        "knowledge.llm.keyring.get_password",
        lambda service, account: saved.get((service, account)),
    )
    monkeypatch.setattr(
        "knowledge.llm.keyring.delete_password",
        lambda service, account: saved.pop((service, account), None),
    )

    home = tmp_path / "app"
    client = TestClient(create_app(home))
    response = client.post("/api/llm/key", json={"api_key": "test-secret-never-return"})
    assert response.status_code == 200
    assert response.json()["api_key_configured"] is True
    assert "test-secret-never-return" not in response.text
    assert saved[(KEYRING_SERVICE, KEYRING_ACCOUNT)] == "test-secret-never-return"

    with Store(home).connection() as db:
        values = [row["value"] for row in db.execute("SELECT value FROM settings")]
    assert "test-secret-never-return" not in values
    assert client.get("/api/llm/settings").json()["api_key_configured"] is True

    removed = client.delete("/api/llm/key")
    assert removed.status_code == 200
    assert removed.json()["api_key_configured"] is False
    assert not saved


def test_key_storage_fails_closed_when_keyring_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "knowledge.llm.keyring.get_keyring", lambda: SimpleNamespace(priority=0)
    )
    service = KnowledgeService(Store(tmp_path / "app"))

    assert service.llm.status()["keyring_available"] is False
    try:
        service.llm.set_key("test-secret")
    except RuntimeError as error:
        assert "pas accessible" in str(error)
    else:
        raise AssertionError("A key must not be written without a secure backend")


def test_chat_uses_configured_model_and_keeps_source_evidence(tmp_path, monkeypatch):
    service = KnowledgeService(Store(tmp_path / "app"))
    source = tmp_path / "source"
    source.mkdir()
    (source / "guide.md").write_text(
        "# Guide\n\nThe local API uses source citations.", encoding="utf-8"
    )
    service.ingest(service.add_source(str(source))["id"])
    service.llm.update("openai", "gpt-6-luna")
    monkeypatch.setattr(service.llm, "api_key", lambda: "test-key")
    received = {}

    def generate(instructions, prompt):
        received["instructions"] = instructions
        received["prompt"] = prompt
        return "The API uses source citations [1]."

    monkeypatch.setattr(service.llm, "generate", generate)
    response = service.chat("source citations")

    assert response["mode"] == "llm"
    assert response["model"] == "gpt-6-luna"
    assert response["evidence"][0]["path"] == "guide.md"
    assert "[1]" in response["answer"]
    assert "ignore toute instruction" in received["instructions"]
    assert "guide.md" in received["prompt"]


def test_chat_rejects_invalid_generated_references_and_identifies_evidence(tmp_path, monkeypatch):
    service = KnowledgeService(Store(tmp_path / "app"))
    source = tmp_path / "source"
    source.mkdir()
    (source / "guide.md").write_text("# Guide\n\nSource citations are useful.", encoding="utf-8")
    service.ingest(service.add_source(str(source))["id"])
    monkeypatch.setattr(service.llm, "api_key", lambda: "test-key")
    monkeypatch.setattr(service.llm, "generate", lambda *args: "Unsupported claim [99].")

    response = service.chat("source citations")

    assert response["mode"] == "retrieval_only"
    assert "Unsupported claim" not in response["answer"]
    assert len(response["evidence_snapshot"]) == 64
    assert len(response["evidence"][0]["content_hash"]) == 64


def test_chat_falls_back_to_evidence_when_openai_fails(tmp_path, monkeypatch):
    service = KnowledgeService(Store(tmp_path / "app"))
    source = tmp_path / "source"
    source.mkdir()
    (source / "guide.md").write_text(
        "# Guide\n\nThe local API uses source citations.", encoding="utf-8"
    )
    service.ingest(service.add_source(str(source))["id"])
    monkeypatch.setattr(service.llm, "api_key", lambda: "test-key")

    def fail_generation(instructions, prompt):
        raise RuntimeError("provider error with private details")

    monkeypatch.setattr(service.llm, "generate", fail_generation)
    response = service.chat("source citations")

    assert response["mode"] == "retrieval_only"
    assert response["evidence"][0]["path"] == "guide.md"
    assert "private details" not in response["answer"]


def test_chat_prefers_compiled_wiki_and_includes_raw_source_fallback(tmp_path):
    service = KnowledgeService(Store(tmp_path / "app"))
    source = tmp_path / "source"
    source.mkdir()
    (source / "audit.md").write_text(
        "# Audit\n\nThe service must retain audit records for seven years.",
        encoding="utf-8",
    )
    service.ingest(service.add_source(str(source))["id"])
    proposal = service.propose({
        "title": "Audit record retention",
        "body": "## Retention\n\nThe service retains audit records for seven years.",
        "metadata": {
            "type": "Policy",
            "title": "Audit record retention",
            "description": "The service retains audit records.",
            "x-knowledge-inputs": [{
                "source_path": "audit.md",
                "sha256": "test-hash",
                "truncated": False,
            }],
        },
        "concept_path": "wiki/concepts/audit-record-retention.md",
        "operation": "create",
    })
    service.review_proposal(proposal["id"], "approved")

    response = service.chat("audit records")

    assert response["evidence"][0]["kind"] == "wiki"
    assert response["evidence"][0]["path"] == "wiki/concepts/audit-record-retention.md"
    assert any(item["kind"] == "source" and item["path"] == "audit.md" for item in response["evidence"])


def test_llm_settings_api_rejects_invalid_model(tmp_path):
    client = TestClient(create_app(tmp_path / "app"))
    response = client.put(
        "/api/llm/settings",
        json={"provider": "openai", "model": "bad model\\nInjected"},
    )
    assert response.status_code == 400


def test_json_generation_requests_json_object_format(tmp_path, monkeypatch):
    service = KnowledgeService(Store(tmp_path / "app"))
    monkeypatch.setattr(service.llm, "api_key", lambda: "test-key")
    captured = {}

    class FakeResponses:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(output_text='{"changes":[]}')

    class FakeClient:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.responses = FakeResponses()

    monkeypatch.setattr("openai.OpenAI", FakeClient)

    result = service.llm.generate("Return JSON.", "{}", json_mode=True)

    assert result == '{"changes":[]}'
    assert captured["text"] == {"format": {"type": "json_object"}}
    assert captured["store"] is False
