"""Bounded, read-only source readers. Remote responses are always untrusted input."""

from __future__ import annotations

from html.parser import HTMLParser
import http.client
import ipaddress
import json
from pathlib import Path
import re
import socket
import ssl
import urllib.parse
import zipfile
import xml.etree.ElementTree as ET

import yaml

MAX_BYTES = 300_000
TIMEOUT = 12
MAX_REDIRECTS = 3


class _TextHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden += 1
        elif tag in {"p", "br", "div", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _public_address(host: str, port: int) -> str:
    """Resolve once and reject every non-public or ambiguous destination."""
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("La source distante n’est pas accessible.") from exc
    if not addresses:
        raise ValueError("La source distante n’est pas accessible.")
    result = []
    for _, _, _, _, sockaddr in addresses:
        try:
            address = ipaddress.ip_address(sockaddr[0])
        except ValueError as exc:
            raise ValueError("Adresse distante invalide.") from exc
        if not address.is_global or (address.version == 6 and address.ipv4_mapped
                                     and not address.ipv4_mapped.is_global):
            raise ValueError("Les adresses réseau non publiques sont interdites.")
        result.append(str(address))
    return result[0]


def _connection(scheme: str, host: str, port: int, address: str):
    """Connect to the vetted IP, retaining the hostname for TLS and Host."""
    if scheme == "https":
        context = ssl.create_default_context()
        connection = http.client.HTTPSConnection(host, port, timeout=TIMEOUT, context=context)
        def connect():
            sock = socket.create_connection((address, port), timeout=TIMEOUT)
            try:
                connection.sock = context.wrap_socket(sock, server_hostname=host)
            except BaseException:
                sock.close()
                raise
    else:
        connection = http.client.HTTPConnection(host, port, timeout=TIMEOUT)
        def connect():
            connection.sock = socket.create_connection((address, port), timeout=TIMEOUT)
    connection.connect = connect
    return connection


def _fetch(
    url: str,
    headers: dict[str, str] | None = None,
    max_bytes: int = MAX_BYTES,
) -> tuple[bytes, str]:
    request_headers = {"User-Agent": "SynapseKnowledge/0.2"}
    for name, value in (headers or {}).items():
        if name.lower() in {"host", "proxy-authorization"}:
            raise ValueError("En-tête de requête interdit.")
        request_headers[name] = value
    origin = None
    for redirects in range(MAX_REDIRECTS + 1):
        try:
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Seules les URL HTTP(S) sont autorisées.")
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise ValueError("URL distante invalide.") from exc
        current_origin = (parsed.scheme, parsed.hostname, port)
        if origin is not None and current_origin != origin:
            raise ValueError("Les redirections inter-domaines sont refusées.")
        origin = current_origin
        if any(name.lower() == "authorization" for name in request_headers) and (
            parsed.scheme != "https" or port != 443 or parsed.hostname not in {
                "api.github.com", "raw.githubusercontent.com",
            }
        ):
            raise ValueError("L’authentification n’est autorisée que vers GitHub en HTTPS.")
        address = _public_address(parsed.hostname, port)
        connection = _connection(parsed.scheme, parsed.hostname, port, address)
        try:
            target = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            connection.request("GET", target, headers=request_headers)
            response = connection.getresponse()
            if response.status in {301, 302, 303, 307, 308}:
                location = response.getheader("Location")
                if not location or redirects == MAX_REDIRECTS:
                    raise ValueError("Limite de redirections atteinte ou redirection invalide.")
                url = urllib.parse.urljoin(url, location)
                continue
            if response.status < 200 or response.status >= 300:
                raise ValueError("La source distante n’est pas accessible.")
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError("La réponse distante dépasse la taille maximale autorisée.")
            return data, response.getheader("Content-Type", "")
        except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
            raise ValueError("La source distante n’est pas accessible.") from exc
        finally:
            connection.close()
    raise ValueError("Limite de redirections atteinte.")


def verify_github_token(token: str) -> str:
    """Verify a token against GitHub's authenticated-user endpoint."""
    data, _ = _fetch(
        "https://api.github.com/user",
        {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Authorization": f"Bearer {token}",
        },
    )
    login = json.loads(data).get("login")
    if not isinstance(login, str) or not login:
        raise ValueError("GitHub n’a pas retourné de compte authentifié valide.")
    return login


def list_github_repositories(token: str, limit: int = 300) -> list[dict[str, object]]:
    """List a bounded set of repositories visible to the authenticated user."""
    limit = max(1, min(limit, 300))
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Authorization": f"Bearer {token}",
    }
    repositories = []
    for page in range(1, 4):
        data, _ = _fetch(
            f"https://api.github.com/user/repos?visibility=all&affiliation=owner%2Ccollaborator%2Corganization_member&sort=full_name&direction=asc&per_page=100&page={page}",
            headers,
            max_bytes=5_000_000,
        )
        rows = json.loads(data)
        if not isinstance(rows, list):
            raise ValueError("GitHub n’a pas retourné une liste de dépôts valide.")
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("full_name"), str):
                continue
            repositories.append({
                "full_name": row["full_name"],
                "private": bool(row.get("private", False)),
                "description": row.get("description") if isinstance(row.get("description"), str) else None,
            })
            if len(repositories) >= limit:
                return repositories
        if len(rows) < 100:
            break
    return repositories


def _plain_html(data: bytes) -> str:
    parser = _TextHTML()
    parser.feed(data.decode("utf-8", errors="replace"))
    return re.sub(r"[ \t]+\n", "\n", " ".join(parser.parts)).strip()


def _openapi_text(data: bytes) -> str:
    try:
        spec = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        spec = yaml.safe_load(data)
    if not isinstance(spec, dict) or not isinstance(spec.get("paths", {}), dict):
        raise ValueError("Le document ne ressemble pas à une spécification OpenAPI/Swagger.")
    rows = [f"# {spec.get('info', {}).get('title', 'API specification')}", ""]
    for path, operations in spec.get("paths", {}).items():
        if not isinstance(operations, dict):
            continue
        for method, operation in operations.items():
            if method.lower() not in {"get", "post", "put", "patch", "delete", "head", "options"}:
                continue
            if isinstance(operation, dict):
                rows.extend([f"## {method.upper()} {path}", str(operation.get("summary", "")),
                             str(operation.get("description", "")), ""])
    return "\n".join(rows)[:MAX_BYTES]


def _office_text(path: Path) -> str:
    rows = []
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if sum(info.file_size for info in archive.infolist()) > 5_000_000:
            raise ValueError("Le contenu décompressé du document dépasse 5 Mo.")
        if path.suffix.lower() == ".docx" and "word/document.xml" in names:
            root = ET.fromstring(archive.read("word/document.xml"))
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for paragraph in root.findall(".//w:p", ns):
                rows.append("".join(node.text or "" for node in paragraph.findall(".//w:t", ns)))
        elif path.suffix.lower() in {".xlsx", ".xlsm"}:
            strings = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                strings = [
                    "".join(node.text or "" for node in item.iter() if node.tag.endswith("}t"))
                    for item in root
                ]
            for name in sorted(item for item in names
                               if item.startswith("xl/worksheets/sheet") and item.endswith(".xml")):
                sheet = ET.fromstring(archive.read(name))
                for cell in sheet.iter():
                    if not cell.tag.endswith("}c"):
                        continue
                    value = next((node.text for node in cell if node.tag.endswith("}v")), None)
                    if value is None:
                        value = "".join(
                            node.text or "" for node in cell.iter() if node.tag.endswith("}t")
                        )
                    elif cell.attrib.get("t") == "s":
                        try:
                            value = strings[int(value)]
                        except (ValueError, IndexError):
                            value = ""
                    if value:
                        rows.append(f"{cell.attrib.get('r', '')}: {value}")
        else:
            raise ValueError("Format de document non pris en charge.")
    return "\n".join(rows)[:MAX_BYTES]


def collect(
    source: dict, github_token: str | None = None
) -> tuple[list[tuple[str, str]], str | None]:
    """Return stable path/text records and a source revision token."""
    kind, locator = source["kind"], source.get("locator") or source["path"]
    if kind == "directory":
        root = Path(locator).resolve(strict=True)
        records = []
        excluded = {
            ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "vendor",
            "__pycache__", ".idea", ".vscode", "dist", "build", "coverage",
            ".next", ".cache", "generated", "repositories", "workspaces",
        }
        suffixes = {
            ".md", ".mdx", ".rst", ".txt", ".py", ".js", ".jsx", ".ts", ".tsx",
            ".json", ".jsonc", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".xml",
            ".html", ".css", ".scss", ".sh", ".bash", ".sql", ".go", ".rs", ".java",
            ".kt", ".php", ".rb", ".vue", ".svelte", ".docx", ".xlsx", ".xlsm",
        }
        for path in root.rglob("*"):
            relative = path.relative_to(root)
            if (path.is_symlink() or not path.is_file()
                    or any(part in excluded or (part.startswith(".") and part != ".agents")
                           for part in relative.parts)
                    or path.suffix.lower() not in suffixes or path.stat().st_size > MAX_BYTES):
                continue
            suffix = path.suffix.lower()
            if suffix in {".docx", ".xlsx", ".xlsm"}:
                text = _office_text(path)
            elif suffix in {".md", ".txt", ".rst", ".json", ".yaml", ".yml", ".py",
                            ".js", ".ts", ".html", ".xml", ".toml", ".sql"}:
                text = path.read_text(encoding="utf-8")
            else:
                continue
            records.append((relative.as_posix(), text))
            if len(records) >= 4001:
                break
        return records, None
    if kind == "url":
        data, content_type = _fetch(locator)
        text = _plain_html(data) if "html" in content_type else data.decode("utf-8", errors="replace")
        return [(urllib.parse.urlparse(locator).path.strip("/") or "index", text)], None
    if kind == "openapi":
        data, _ = _fetch(locator)
        return [(urllib.parse.urlparse(locator).path.strip("/") or "openapi", _openapi_text(data))], None
    if kind == "github":
        slug = locator.removeprefix("https://github.com/").removesuffix(".git").strip("/")
        api_root = f"https://api.github.com/repos/{slug}"
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if github_token:
            headers["Authorization"] = f"Bearer {github_token}"
        repository_data, _ = _fetch(api_root, headers)
        repository = json.loads(repository_data)
        branch = repository.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ValueError("GitHub n’a pas fourni de branche par défaut exploitable.")
        commit_data, _ = _fetch(
            f"{api_root}/commits/{urllib.parse.quote(branch, safe='')}", headers
        )
        commit = json.loads(commit_data)
        commit_sha = commit.get("sha")
        if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40,64}", commit_sha):
            raise ValueError("GitHub n’a pas fourni de version de commit valide.")
        tree_sha = commit.get("commit", {}).get("tree", {}).get("sha")
        if not isinstance(tree_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40,64}", tree_sha):
            raise ValueError("GitHub n’a pas fourni de tree SHA exploitable.")
        data, _ = _fetch(
            f"{api_root}/git/trees/{tree_sha}?recursive=1",
            headers,
            max_bytes=5_000_000,
        )
        tree = json.loads(data)
        if tree.get("truncated"):
            raise ValueError("L’arbre GitHub dépasse la limite de parcours autorisée.")
        records = []
        for item in tree.get("tree", []):
            path = item.get("path", "")
            if item.get("type") != "blob" or not isinstance(path, str) or not path.lower().endswith(
                (".md", ".txt", ".rst", ".py", ".js", ".ts", ".json", ".yaml", ".yml")
            ) or item.get("size", MAX_BYTES + 1) > MAX_BYTES:
                continue
            content, _ = _fetch(
                f"https://raw.githubusercontent.com/{slug}/{commit_sha}/{urllib.parse.quote(path)}",
                {"Authorization": f"Bearer {github_token}"} if github_token else None,
            )
            records.append((path, content.decode("utf-8", errors="replace")))
            if len(records) >= 4001:
                break
        return records, commit_sha
    if kind == "sharepoint":
        raise ValueError("SharePoint reste désactivé tant que l’authentification Graph n’est pas configurée.")
    if kind == "concept":
        raise ValueError("L’action de recherche web d’un concept doit être lancée séparément.")
    if kind == "document":
        path = Path(locator).expanduser().resolve(strict=True)
        if not path.is_file() or path.suffix.lower() not in {".docx", ".xlsx", ".xlsm"}:
            raise ValueError("Choisissez un document Word ou Excel pris en charge.")
        return [(path.name, _office_text(path))], None
    raise ValueError(f"Type de source non pris en charge: {kind}.")
