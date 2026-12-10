from pathlib import Path

from knowledge.service import KnowledgeService
from knowledge.store import Store


def make_service(tmp_path: Path) -> tuple[KnowledgeService, Path]:
    source = tmp_path / "source"
    source.mkdir()
    return KnowledgeService(Store(tmp_path / "app-data")), source


def test_ingest_indexes_docs_and_skips_private_and_ignored_files(tmp_path):
    service, source = make_service(tmp_path)
    (source / "README.md").write_text("# Harness\n\nThe lifecycle uses explicit approvals.", encoding="utf-8")
    (source / ".env").write_text("PASSWORD=super-secret-value", encoding="utf-8")
    (source / "settings.yaml").write_text("api_key: abcdefghijklmnopqrstuvwxyz123456", encoding="utf-8")
    (source / ".git").mkdir()
    (source / ".git" / "history.md").write_text("# Private", encoding="utf-8")
    (source / ".agents").mkdir()
    (source / ".agents" / "guide.md").write_text("# Agent guide\n\nKnowledge context.", encoding="utf-8")

    registered = service.add_source(str(source))
    result = service.ingest(registered["id"])

    assert result["status"] == "succeeded"
    assert result["files_seen"] == 2
    assert [item["path"] for item in service.search("explicit approvals")] == ["README.md"]
    assert [item["path"] for item in service.search("Knowledge context")] == [".agents/guide.md"]
    assert service.search("super-secret-value") == []
    assert service.search("abcdefghijklmnopqrstuvwxyz123456") == []
    assert len(service.proposals("pending")) == 1


def test_reingest_is_idempotent_and_removes_deleted_documents(tmp_path):
    service, source = make_service(tmp_path)
    doc = source / "guide.md"
    doc.write_text("# Source\n\nStable content.", encoding="utf-8")
    registered = service.add_source(str(source))

    first = service.ingest(registered["id"])
    second = service.ingest(registered["id"])
    assert first["files_changed"] == 1
    assert second["files_changed"] == 0
    assert len(service.proposals("pending")) == 1

    doc.unlink()
    service.ingest(registered["id"])
    assert service.search("Stable content") == []


def test_proposal_requires_review_before_git_publication(tmp_path):
    service, _ = make_service(tmp_path)
    proposal = service.propose({
        "title": "Approval policy",
        "body": "# Policy\n\nHumans review semantic changes.",
        "type": "Business Rule",
        "metadata": {"type": "Business Rule", "title": "Approval policy", "x-test": "preserved"},
    })
    assert not service.get_knowledge(proposal["concept_path"])
    assert service.validate_proposal(proposal["id"])["valid"] is True

    published = service.review_proposal(proposal["id"], "approved", "Reviewed in test")
    concept = service.get_knowledge(proposal["concept_path"])
    assert published["status"] == "approved"
    assert published["published_commit"]
    assert concept and concept["metadata"]["x-test"] == "preserved"
    assert service.store.current_commit() == published["published_commit"]
    try:
        service.review_proposal(proposal["id"], "approved")
    except ValueError as error:
        assert "déjà traitée" in str(error)
    else:
        raise AssertionError("A reviewed proposal must not be applied twice")


def test_agent_proposals_with_secret_like_content_are_rejected(tmp_path):
    service, _ = make_service(tmp_path)
    try:
        service.propose({
            "title": "Credential",
            "body": "api_key = abcdefghijklmnopqrstuvwxyz123456",
            "type": "Reference",
        })
    except ValueError as error:
        assert "secret" in str(error)
    else:
        raise AssertionError("Secret-like proposal content must not be persisted")


def test_updates_replace_existing_concept_only_after_review(tmp_path):
    service, _ = make_service(tmp_path)
    original = service.propose({
        "title": "System", "body": "Version one.", "type": "Application",
        "concept_path": "systems/app.md",
    })
    service.review_proposal(original["id"], "approved")
    update = service.propose({
        "title": "System", "body": "Version two.", "type": "Application",
        "concept_path": "systems/app.md", "operation": "update",
    })
    assert service.get_knowledge("systems/app")["body"].strip() == "Version one."
    assert service.validate_proposal(update["id"])["valid"] is True
    service.review_proposal(update["id"], "approved")
    assert service.get_knowledge("systems/app")["body"].strip() == "Version two."


def test_search_and_chat_return_provenance_and_abstain(tmp_path, monkeypatch):
    service, source = make_service(tmp_path)
    (source / "architecture.md").write_text(
        "# Architecture\n\nThe API uses a modular design.", encoding="utf-8"
    )
    registered = service.add_source(str(source))
    service.ingest(registered["id"])
    monkeypatch.setattr(service.llm, "api_key", lambda: None)

    answer = service.chat("modular design")
    assert answer["mode"] == "retrieval_only"
    assert answer["evidence"][0]["path"] == "architecture.md"
    assert answer["snapshot"] == service.store.current_commit()
    assert not service.chat("unknown topic zebra")["evidence"]


def test_update_and_disable_source_clear_searchable_content(tmp_path):
    service, source = make_service(tmp_path)
    (source / "guide.md").write_text("# Source\n\nDistinctive local phrase.", encoding="utf-8")
    registered = service.add_source(str(source))
    service.ingest(registered["id"])
    assert service.search("Distinctive local")[0]["path"] == "guide.md"

    renamed = service.update_source(registered["id"], name="Updated source")
    assert renamed["name"] == "Updated source"
    assert service.search("Distinctive local")

    service.disable_source(registered["id"])
    assert service.list_sources() == []
    assert service.list_sources(include_disabled=True)[0]["status"] == "disabled"
    assert service.search("Distinctive local") == []
    try:
        service.ingest(registered["id"])
    except ValueError as error:
        assert "désactivée" in str(error)
    else:
        raise AssertionError("Disabled sources must not be ingested")
