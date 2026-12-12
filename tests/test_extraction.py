import json
from pathlib import Path

from fastapi.testclient import TestClient

from knowledge.api import create_app
from knowledge.service import KnowledgeService
from knowledge.store import Store


SOURCE_TEXT = (
    "# Deployment policy\n\n"
    "Production releases require approval from the service owner."
)


def extraction_json(quote=SOURCE_TEXT.split("\n\n", 1)[1], source_path="deployment.md"):
    return json.dumps({
        "observations": [{
            "source_path": source_path,
            "findings": [{
                "category": "business_rule",
                "statement": "Production releases need service-owner approval.",
                "evidence": [{"quote": quote}],
            }],
        }],
        "changes": [{
            "operation": "create",
            "target_path": None,
            "title": "Production release approval",
            "type": "Business Rule",
            "claims": [{
                "text": "Production releases require service-owner approval.",
                "evidence": [{"source_path": source_path, "quote": quote}],
            }],
            "related_paths": [],
            "contradictions": [],
        }]
    })


def prepare_source(tmp_path: Path):
    service = KnowledgeService(Store(tmp_path / "app"))
    source_path = tmp_path / "source"
    source_path.mkdir()
    (source_path / "deployment.md").write_text(SOURCE_TEXT, encoding="utf-8")
    source = service.add_source(str(source_path))
    service.ingest(source["id"])
    return service, source, source_path


def enable_fake_llm(service, monkeypatch, output=None):
    monkeypatch.setattr(service.llm, "status", lambda: {
        "provider": "openai",
        "model": "gpt-6-luna",
        "api_key_configured": True,
        "keyring_available": True,
        "semantic_review_required": service.llm.semantic_review_required(),
    })
    captured = []

    def generate(instructions, prompt, *, json_mode=False):
        captured.append((instructions, prompt, json_mode))
        if isinstance(output, Exception):
            raise output
        return output if output is not None else extraction_json()

    monkeypatch.setattr(service.llm, "generate", generate)
    return captured


def test_extraction_creates_sourced_pending_proposals_and_is_idempotent(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    captured = enable_fake_llm(service, monkeypatch)

    run = service.start_extraction(source["id"], max_documents=1)
    assert run["status"] == "queued"
    service.run_extraction(run["id"])
    completed = service.get_extraction_run(run["id"])

    assert completed["status"] == "awaiting_review"
    assert completed["files_processed"] == 1
    assert completed["proposals_created"] == 1
    assert completed["review_required"] == 1
    assert len(captured) == 1
    assert "données non fiables" in captured[0][0]
    assert "Production releases require approval" in captured[0][1]
    assert "current_wiki_pages" in captured[0][1]
    assert captured[0][2] is True

    proposal = service.proposals("pending")[0]
    assert proposal["status"] == "pending"
    assert proposal["metadata"]["x-knowledge-inputs"][0]["source_path"] == "deployment.md"
    assert proposal["metadata"]["x-knowledge-evidence"][0]["quote"] in SOURCE_TEXT
    assert "[1]" in proposal["body"]
    assert service.get_knowledge(proposal["concept_path"]) is None
    try:
        service.start_extraction(source["id"])
    except ValueError as error:
        assert "Aucun document nouveau" in str(error)
    else:
        raise AssertionError("Completed document hashes should not be extracted twice")


def test_changed_document_is_selected_for_a_new_extraction(tmp_path, monkeypatch):
    service, source, source_path = prepare_source(tmp_path)
    enable_fake_llm(service, monkeypatch)
    first = service.start_extraction(source["id"], 1)
    service.run_extraction(first["id"])

    changed_text = SOURCE_TEXT + "\n\nThe security lead also reviews emergency releases."
    (source_path / "deployment.md").write_text(changed_text, encoding="utf-8")
    service.ingest(source["id"])
    second = service.start_extraction(source["id"], 1)

    assert second["files_selected"] == 1
    assert second["items"][0]["relative_path"] == "deployment.md"


def test_abandoned_extraction_can_be_interrupted_and_restarted(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    enable_fake_llm(service, monkeypatch)
    run = service.start_extraction(source["id"], 1)
    with service.store.extraction_lock(run["id"]) as acquired:
        assert acquired
        try:
            service.interrupt_extraction(run["id"])
        except ValueError as exc:
            assert "encore active" in str(exc)
        else:
            raise AssertionError("An active extraction cannot be interrupted")
    assert service.interrupt_extraction(run["id"])["status"] == "failed"
    replacement = service.start_extraction(source["id"], 1)
    assert replacement["id"] != run["id"]


def test_fabricated_evidence_is_discarded(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    fake = extraction_json("This fabricated sentence is not in the source document.")
    enable_fake_llm(service, monkeypatch, fake)
    run = service.start_extraction(source["id"], 1)
    service.run_extraction(run["id"])

    completed = service.get_extraction_run(run["id"])
    assert completed["status"] == "succeeded"
    assert completed["proposals_created"] == 0
    extracted = [
        proposal for proposal in service.proposals("pending")
        if proposal["metadata"].get("x-knowledge-extraction-run-id") == run["id"]
    ]
    assert extracted == []


def test_compilation_batches_multiple_documents_and_keeps_both_citations(tmp_path, monkeypatch):
    service = KnowledgeService(Store(tmp_path / "app"))
    source_path = tmp_path / "source"
    source_path.mkdir()
    first_quote = "Production releases require approval from the service owner."
    second_quote = "The service owner records each release decision."
    (source_path / "release.md").write_text(first_quote, encoding="utf-8")
    (source_path / "audit.md").write_text(second_quote, encoding="utf-8")
    source = service.add_source(str(source_path))
    service.ingest(source["id"])
    output = json.dumps({"observations": [
        {
            "source_path": "release.md",
            "findings": [{
                "category": "business_rule",
                "statement": "Release decisions need approval.",
                "evidence": [{"quote": first_quote}],
            }],
        },
        {
            "source_path": "audit.md",
            "findings": [{
                "category": "business_rule",
                "statement": "The owner records release decisions.",
                "evidence": [{"quote": second_quote}],
            }],
        },
    ], "changes": [{
        "operation": "create",
        "target_path": None,
        "title": "Release governance",
        "type": "Business Rule",
        "claims": [{
            "text": "Release decisions are approved and recorded.",
            "evidence": [
                {"source_path": "release.md", "quote": first_quote},
                {"source_path": "audit.md", "quote": second_quote},
            ],
        }],
        "related_paths": [],
        "contradictions": [],
    }]})
    captured = enable_fake_llm(service, monkeypatch, output)

    run = service.start_extraction(source["id"], max_documents=2)
    service.run_extraction(run["id"])

    completed = service.get_extraction_run(run["id"])
    proposal = next(
        item for item in service.proposals("pending")
        if item["metadata"].get("x-knowledge-extraction-run-id") == run["id"]
    )
    assert completed["status"] == "awaiting_review"
    assert completed["files_selected"] == 2
    assert len(captured) == 1
    assert "release.md" in captured[0][1] and "audit.md" in captured[0][1]
    assert captured[0][2] is True
    assert {item["source_path"] for item in proposal["metadata"]["x-knowledge-inputs"]} == {
        "release.md", "audit.md",
    }
    assert len(proposal["metadata"]["x-knowledge-evidence"]) == 2


def test_disabling_review_auto_publishes_only_validated_semantic_proposals(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    service.llm.update("openai", "gpt-6-luna", semantic_review_required=False)
    enable_fake_llm(service, monkeypatch)
    run = service.start_extraction(source["id"], 1)

    service.run_extraction(run["id"])

    completed = service.get_extraction_run(run["id"])
    proposal = next(
        item for item in service.proposals()
        if item["metadata"].get("x-knowledge-extraction-run-id") == run["id"]
    )
    assert completed["status"] == "succeeded"
    assert completed["review_required"] == 0
    assert completed["proposals_published"] == 1
    assert proposal["status"] == "approved"
    assert "Auto-publication after validated semantic compilation" in proposal["decision_reason"]
    assert (service.store.bundle_path / "index.md").read_text(encoding="utf-8").find(
        proposal["title"]
    ) >= 0
    assert proposal["title"] in (service.store.bundle_path / "log.md").read_text(encoding="utf-8")


def test_provider_errors_do_not_persist_sensitive_details(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    enable_fake_llm(
        service, monkeypatch, RuntimeError("private request body and secret-key-value")
    )
    run = service.start_extraction(source["id"], 1)
    service.run_extraction(run["id"])

    failed = service.get_extraction_run(run["id"])
    serialized = json.dumps(failed)
    assert failed["status"] == "failed"
    assert "private request body" not in serialized
    assert "secret-key-value" not in serialized


def test_extraction_api_runs_background_job_and_enforces_batch_limit(tmp_path, monkeypatch):
    service, source, _ = prepare_source(tmp_path)
    app = create_app(tmp_path / "api-app")
    api_service = app.state.knowledge
    (tmp_path / "api-source").mkdir()
    api_source = api_service.add_source(str(tmp_path / "api-source"))
    (tmp_path / "api-source" / "guide.md").write_text(SOURCE_TEXT, encoding="utf-8")
    api_service.ingest(api_source["id"])
    enable_fake_llm(api_service, monkeypatch, extraction_json(source_path="guide.md"))
    client = TestClient(app)

    too_large = client.post(
        f"/api/sources/{api_source['id']}/extract", json={"max_documents": 26}
    )
    assert too_large.status_code == 422
    response = client.post(
        f"/api/sources/{api_source['id']}/extract", json={"max_documents": 1}
    )
    assert response.status_code == 202
    run_id = response.json()["id"]
    assert client.get(f"/api/extractions/{run_id}").json()["status"] == "awaiting_review"
