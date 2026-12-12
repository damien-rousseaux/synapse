import json

from fastapi.testclient import TestClient

from knowledge.api import create_app
from knowledge.credentials import GITHUB_KEYRING_ACCOUNT, GITHUB_KEYRING_SERVICE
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


def test_typed_source_api_and_directive_history(tmp_path):
    client = TestClient(create_app(tmp_path / "app"))
    source = client.post("/api/sources", json={
        "kind": "concept", "locator": "zero trust architecture", "name": "Zero trust"
    })
    assert source.status_code == 201
    source_id = source.json()["id"]

    first = client.post(f"/api/sources/{source_id}/directives", json={
        "body": "Focus on threat modeling."
    })
    second = client.post(f"/api/sources/{source_id}/directives", json={
        "body": "Focus on operational controls."
    })

    assert first.status_code == second.status_code == 201
    history = client.get(f"/api/sources/{source_id}/directives").json()
    assert [entry["active"] for entry in history] == [False, True]
    rejected = client.post("/api/sources", json={
        "kind": "url", "locator": "file:///etc/passwd"
    })
    assert rejected.status_code == 400


def test_github_pat_api_keeps_token_in_keyring_only(tmp_path, monkeypatch):
    saved = {}
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_keyring",
        lambda: type("Backend", (), {"priority": 1})(),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.set_password",
        lambda service, account, token: saved.update({(service, account): token}),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_password",
        lambda service, account: saved.get((service, account)),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.delete_password",
        lambda service, account: saved.pop((service, account), None),
    )

    home = tmp_path / "app"
    client = TestClient(create_app(home))
    source = client.post("/api/sources", json={
        "kind": "github", "locator": "acme/private-docs",
    }).json()
    token = "github_pat_test_token_never_in_database"
    response = client.post(
        f"/api/sources/{source['id']}/github-credential", json={"token": token}
    )

    assert response.status_code == 200
    assert response.json() == {"configured": True}
    listed = client.get("/api/sources").json()[0]
    assert listed["github_credential_configured"] is True
    assert token not in response.text
    assert token not in client.get("/api/sources").text
    with Store(home).connection() as db:
        persisted = "\n".join(db.iterdump())
    assert token not in persisted
    assert saved[(GITHUB_KEYRING_SERVICE, source["id"])] == token

    removed = client.delete(f"/api/sources/{source['id']}/github-credential")
    assert removed.status_code == 200
    assert removed.json() == {"configured": False}
    assert not saved


def test_shared_github_token_can_be_tested_without_exposing_it(tmp_path, monkeypatch):
    saved = {}
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_keyring",
        lambda: type("Backend", (), {"priority": 1})(),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.set_password",
        lambda service, account, token: saved.update({(service, account): token}),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_password",
        lambda service, account: saved.get((service, account)),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.delete_password",
        lambda service, account: saved.pop((service, account), None),
    )
    checked = {}
    monkeypatch.setattr(
        "knowledge.service.verify_github_token",
        lambda token: checked.update({"token": token}) or "damien",
    )

    home = tmp_path / "app"
    client = TestClient(create_app(home))
    token = "github_pat_shared_test_token_never_returned"
    saved_response = client.post("/api/github/token", json={"token": token})

    assert saved_response.status_code == 200
    assert saved_response.json() == {"token_configured": True}
    assert token not in saved_response.text
    assert client.get("/api/github/settings").json() == {
        "keyring_available": True, "token_configured": True,
    }
    source = client.post("/api/sources", json={
        "kind": "github", "locator": "acme/private-docs",
    }).json()
    listed_source = next(
        item for item in client.get("/api/sources").json()
        if item["id"] == source["id"]
    )
    assert listed_source["github_credential_configured"] is True
    assert client.app.state.knowledge.github_credentials.get(source["id"]) == token
    tested = client.post("/api/github/test", json={})
    assert tested.status_code == 200
    assert tested.json() == {"connected": True, "login": "damien"}
    assert token not in tested.text
    assert checked["token"] == token
    with Store(home).connection() as db:
        assert token not in "\n".join(db.iterdump())
    assert saved[(GITHUB_KEYRING_SERVICE, GITHUB_KEYRING_ACCOUNT)] == token

    removed = client.delete("/api/github/token")
    assert removed.status_code == 200
    assert removed.json() == {"token_configured": False}
    assert not saved


def test_github_repository_picker_uses_keyring_and_never_returns_token(tmp_path, monkeypatch):
    saved = {}
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_keyring",
        lambda: type("Backend", (), {"priority": 1})(),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.set_password",
        lambda service, account, token: saved.update({(service, account): token}),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_password",
        lambda service, account: saved.get((service, account)),
    )
    token = "github_pat_picker_token_not_returned"
    client = TestClient(create_app(tmp_path / "app"))
    client.post("/api/github/token", json={"token": token})
    requested = {}

    def fake_list_github_repositories(received_token):
        requested["token"] = received_token
        return [{"full_name": "acme/docs", "private": True, "description": "Docs"}]

    monkeypatch.setattr(
        "knowledge.service.list_github_repositories", fake_list_github_repositories
    )

    response = client.get("/api/github/repositories")

    assert response.status_code == 200
    assert response.json() == [
        {"full_name": "acme/docs", "private": True, "description": "Docs"}
    ]
    assert token not in response.text
    assert requested["token"] == token
    assert saved[(GITHUB_KEYRING_SERVICE, GITHUB_KEYRING_ACCOUNT)] == token


def test_github_repository_picker_requires_shared_token(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_keyring",
        lambda: type("Backend", (), {"priority": 1})(),
    )
    monkeypatch.setattr(
        "knowledge.credentials.keyring.get_password", lambda service, account: None
    )
    client = TestClient(create_app(tmp_path / "app"))
    response = client.get("/api/github/repositories")
    assert response.status_code == 400
    assert "PAT GitHub" in response.json()["detail"]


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
