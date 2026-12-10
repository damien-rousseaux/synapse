import json

from fastapi.testclient import TestClient

from knowledge.api import create_app
from knowledge.mcp_server import dispatch
from knowledge.service import KnowledgeService
from knowledge.store import Store


def test_api_serves_console_and_proposal_workflow(tmp_path):
    client = TestClient(create_app(tmp_path / "app"))
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"

    created = client.post("/api/proposals", json={
        "title": "Local API", "body": "A shared local API.",
        "type": "Application", "concept_path": "apps/local-api.md",
    })
    assert created.status_code == 201
    proposal_id = created.json()["id"]
    assert client.post(f"/api/proposals/{proposal_id}/validate").json()["valid"] is True
    assert client.post(f"/api/proposals/{proposal_id}/review",
                       json={"decision": "approved", "reason": "test"}).status_code == 200
    assert client.get("/api/knowledge/apps/local-api").json()["title"] == "Local API"


def test_mcp_tools_dispatch_to_shared_use_cases(tmp_path):
    service = KnowledgeService(Store(tmp_path / "app"))
    result = dispatch(service, "propose_knowledge_update", {
        "title": "Agent context", "body": "Context includes a commit snapshot.",
        "type": "Concept",
    })
    assert result["status"] == "pending"
    validated = dispatch(service, "validate_knowledge", {"proposal_id": result["id"]})
    assert validated["valid"] is True
    with service.store.connection() as db:
        proposal = db.execute("SELECT status FROM proposals WHERE id=?", (result["id"],)).fetchone()
    assert proposal["status"] == "pending"
