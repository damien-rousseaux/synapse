import json
import socket

import pytest

from knowledge import connectors


def _dns(*addresses):
    return [(socket.AF_INET6 if ":" in address else socket.AF_INET,
             socket.SOCK_STREAM, 6, "", (address, 443)) for address in addresses]


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "::ffff:127.0.0.1"])
def test_remote_sources_reject_non_public_addresses(monkeypatch, address):
    monkeypatch.setattr(connectors.socket, "getaddrinfo", lambda *a, **kw: _dns(address))
    with pytest.raises(ValueError, match="non publiques"):
        connectors._fetch("https://example.org/")


def test_remote_sources_reject_mixed_public_and_private_dns(monkeypatch):
    monkeypatch.setattr(connectors.socket, "getaddrinfo", lambda *a, **kw: _dns("8.8.8.8", "127.0.0.1"))
    with pytest.raises(ValueError, match="non publiques"):
        connectors._fetch("https://example.org/")


def test_redirect_rechecks_dns_and_uses_resolved_address(monkeypatch):
    resolutions = iter([_dns("8.8.8.8"), _dns("127.0.0.1")])
    monkeypatch.setattr(connectors.socket, "getaddrinfo", lambda *a, **kw: next(resolutions))
    connections = []

    class Redirect:
        status = 302

        def getheader(self, name, default=None):
            return "/next" if name == "Location" else default

    class Connection:
        def request(self, method, target, headers):
            assert (method, target) == ("GET", "/first")

        def getresponse(self):
            return Redirect()

        def close(self):
            pass

    def connect(scheme, host, port, address):
        connections.append((scheme, host, port, address))
        return Connection()

    monkeypatch.setattr(connectors, "_connection", connect)
    with pytest.raises(ValueError, match="non publiques"):
        connectors._fetch("https://example.org/first")
    assert connections == [("https", "example.org", 443, "8.8.8.8")]


def test_remote_rejects_cross_origin_redirect_before_resolving_it(monkeypatch):
    monkeypatch.setattr(connectors.socket, "getaddrinfo", lambda *a, **kw: _dns("8.8.8.8"))

    class Connection:
        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            return type("Response", (), {"status": 302, "getheader": lambda self, name: "http://127.0.0.1/"})()

        def close(self):
            pass

    monkeypatch.setattr(connectors, "_connection", lambda *args: Connection())
    with pytest.raises(ValueError, match="inter-domaines"):
        connectors._fetch("https://example.org/")


def test_github_credentials_require_standard_https():
    with pytest.raises(ValueError, match="GitHub"):
        connectors._fetch("http://api.github.com/", {"Authorization": "Bearer token"})


def test_https_connection_pins_address_and_verifies_original_hostname(monkeypatch):
    calls = []
    sock = object()

    class Context:
        def wrap_socket(self, raw_socket, server_hostname):
            calls.append((raw_socket, server_hostname))
            return raw_socket

    monkeypatch.setattr(connectors.ssl, "create_default_context", Context)
    monkeypatch.setattr(connectors.socket, "create_connection", lambda address, timeout: (
        calls.append((address, timeout)) or sock
    ))
    connection = connectors._connection("https", "example.org", 443, "8.8.8.8")
    connection.connect()
    assert calls == [(('8.8.8.8', 443), connectors.TIMEOUT), (sock, "example.org")]


def test_private_github_sync_uses_pinned_commit_and_auth_only_on_github_hosts(monkeypatch):
    calls = []
    token = "github_pat_example_private_value"

    def fake_fetch(url, headers=None, max_bytes=connectors.MAX_BYTES):
        calls.append((url, headers or {}, max_bytes))
        if url.endswith("/repos/acme/private-docs"):
            return json.dumps({"default_branch": "main"}).encode(), "application/json"
        if url.endswith("/commits/main"):
            return json.dumps({
                "sha": "a" * 40,
                "commit": {"tree": {"sha": "c" * 40}},
            }).encode(), "application/json"
        if "/git/trees/" in url:
            return json.dumps({
                "sha": "tree-sha",
                "tree": [{
                    "type": "blob", "path": "README.md", "sha": "b" * 40, "size": 20,
                }],
            }).encode(), "application/json"
        if "raw.githubusercontent.com" in url:
            return b"# Private docs\n\nContents are private.", "text/plain"
        raise AssertionError(f"Unexpected mocked request URL: {url}")

    monkeypatch.setattr(connectors, "_fetch", fake_fetch)

    records, version = connectors.collect(
        {"kind": "github", "locator": "acme/private-docs"}, github_token=token
    )

    assert records == [("README.md", "# Private docs\n\nContents are private.")]
    assert version == "a" * 40
    assert any(f"/git/trees/{'c' * 40}?recursive=1" in call[0] for call in calls)
    assert all(call[1].get("Authorization") == f"Bearer {token}" for call in calls)
    assert all(
        "api.github.com" in call[0] or "raw.githubusercontent.com" in call[0]
        for call in calls
    )
    assert any(call[2] == 5_000_000 for call in calls)


def test_github_request_rejects_authorization_to_unapproved_host():
    with pytest.raises(ValueError, match="GitHub"):
        connectors._fetch(
            "https://example.org/private",
            headers={"Authorization": "Bearer must-not-leak"},
        )


def test_verify_github_token_checks_authenticated_user(monkeypatch):
    calls = []

    def fake_fetch(url, headers=None, max_bytes=connectors.MAX_BYTES):
        calls.append((url, headers))
        return json.dumps({"login": "octocat"}).encode(), "application/json"

    monkeypatch.setattr(connectors, "_fetch", fake_fetch)

    assert connectors.verify_github_token("github_pat_test_connection_token") == "octocat"
    assert calls == [(
        "https://api.github.com/user",
        {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Authorization": "Bearer github_pat_test_connection_token",
        },
    )]


def test_list_github_repositories_paginates_and_returns_only_picker_fields(monkeypatch):
    calls = []

    def fake_fetch(url, headers=None, max_bytes=connectors.MAX_BYTES):
        calls.append((url, headers, max_bytes))
        return json.dumps([
            {"full_name": f"acme/repo-{page}", "private": True, "description": "Docs",
             "html_url": "https://github.com/acme/repo", "owner": {"login": "acme"}}
            for page in range(100)
        ]).encode(), "application/json"

    monkeypatch.setattr(connectors, "_fetch", fake_fetch)

    repositories = connectors.list_github_repositories("github_pat_mock_token", limit=150)

    assert len(repositories) == 150
    assert repositories[0] == {
        "full_name": "acme/repo-0", "private": True, "description": "Docs",
    }
    assert len(calls) == 2
    assert "page=1" in calls[0][0] and "page=2" in calls[1][0]
    assert all(call[0].startswith("https://api.github.com/user/repos?") for call in calls)
    assert all(call[1]["Authorization"] == "Bearer github_pat_mock_token" for call in calls)
    assert all(call[2] == 5_000_000 for call in calls)
