import pytest
from fastapi.testclient import TestClient

from knowledge.api import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "data"), base_url="http://127.0.0.1:8765") as test_client:
        yield test_client


def test_same_origin_and_non_browser_clients_can_write(client):
    same = client.post("/api/sources", headers={
        "Origin": "http://127.0.0.1:8765", "Sec-Fetch-Site": "same-origin",
    }, json={"kind": "concept", "locator": "first subject"})
    command = client.post("/api/sources", json={"kind": "concept", "locator": "second subject"})
    assert same.status_code == command.status_code == 201


@pytest.mark.parametrize("headers", [
    {"Origin": "https://attacker.example"},
    {"Origin": "null"},
    {"Origin": "http://localhost:8765"},
    {"Origin": "http://127.0.0.1:8766"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
])
def test_cross_origin_mutations_are_rejected_without_side_effects(client, headers):
    response = client.post("/api/sources", headers=headers,
                           json={"kind": "concept", "locator": "should not exist"})
    assert response.status_code == 403
    assert client.get("/api/sources").json() == []


def test_browser_request_rejects_rebinding_host_even_on_get(client):
    response = client.get("/api/sources", headers={
        "Host": "attacker.example:8765", "Sec-Fetch-Site": "same-origin",
    })
    assert response.status_code == 403


def test_non_browser_client_with_custom_host_remains_compatible(client):
    response = client.get("/api/health", headers={"Host": "example.internal"})
    assert response.status_code == 200
