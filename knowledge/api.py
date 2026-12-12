"""Local HTTP API and static console."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .service import KnowledgeService
from .store import Store, default_home


class SourceInput(BaseModel):
    path: str | None = None
    kind: str = "directory"
    locator: str | None = None
    config: dict = Field(default_factory=dict)
    name: str | None = None


class DirectiveInput(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    supersedes: str | None = None


class SourceUpdate(BaseModel):
    path: str | None = None
    name: str | None = None


class ProposalInput(BaseModel):
    title: str
    body: str
    type: str = "Concept"
    metadata: dict = Field(default_factory=dict)
    concept_path: str | None = None
    operation: str = "create"
    source_id: str | None = None
    run_id: str | None = None


class DecisionInput(BaseModel):
    decision: str
    reason: str = ""


class ChatInput(BaseModel):
    question: str = Field(min_length=1)
    limit: int = 6


class LLMSettingsInput(BaseModel):
    provider: str = "openai"
    model: str = Field(min_length=1, max_length=100)
    semantic_review_required: bool | None = None


class APIKeyInput(BaseModel):
    api_key: str = Field(min_length=1, max_length=1024)


class GitHubCredentialInput(BaseModel):
    token: str = Field(min_length=20, max_length=1024)


class ExtractionInput(BaseModel):
    max_documents: int = Field(default=5, ge=1, le=10)
    profile: Literal["business", "technical"] = "business"


def _origin(value: str) -> tuple[str, str, int] | None:
    try:
        parsed = urlsplit(value)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
            return None
        return (parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except ValueError:
        return None


def create_app(home: Path | None = None) -> FastAPI:
    data_home = home or default_home()
    service = KnowledgeService(Store(data_home))
    app = FastAPI(title="Knowledge Local", version="0.1.0")
    app.state.knowledge = service
    static_dir = Path(__file__).parent / "static"

    @app.middleware("http")
    async def browser_origin_guard(request: Request, call_next):
        # This is a browser CSRF/DNS-rebinding mitigation, not authentication.
        # Non-browser clients without Origin/Fetch Metadata remain unrestricted;
        # older browsers without those headers still need a trusted local network.
        origin = request.headers.get("origin")
        fetch_site = request.headers.get("sec-fetch-site")
        browser_request = origin is not None or fetch_site is not None
        host = request.headers.get("host", "")
        target = _origin(f"{request.url.scheme}://{host}")
        if browser_request and (target is None or target[1] not in {"localhost", "127.0.0.1", "::1"}):
            return JSONResponse({"detail": "Hôte navigateur non autorisé."}, status_code=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if fetch_site is not None and fetch_site not in {"same-origin", "none"}:
                return JSONResponse({"detail": "Requête inter-origine refusée."}, status_code=403)
            if origin is not None and (_origin(origin) is None or _origin(origin) != target):
                return JSONResponse({"detail": "Origine non autorisée."}, status_code=403)
        return await call_next(request)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(static_dir / "index.html")

    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    def call(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (ValueError, OSError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    def call_llm(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/health")
    def health():
        return {"status": "ok", "home": str(data_home.resolve())}

    @app.get("/api/dashboard")
    def dashboard():
        return service.dashboard()

    @app.get("/api/sources")
    def sources():
        return service.list_sources()

    @app.post("/api/sources", status_code=201)
    def add_source(payload: SourceInput):
        locator = payload.locator or payload.path
        if not locator:
            raise HTTPException(status_code=400, detail="Le locator de source est requis.")
        return call(service.add_typed_source, payload.kind, locator, payload.name, payload.config)

    @app.get("/api/sources/{source_id}/directives")
    def source_directives(source_id: str):
        return call(service.source_directives, source_id)

    @app.post("/api/sources/{source_id}/directives", status_code=201)
    def add_source_directive(source_id: str, payload: DirectiveInput):
        return call(service.add_source_directive, source_id, payload.body, payload.supersedes)

    @app.post("/api/sources/{source_id}/research")
    def research_concept(source_id: str):
        return call_llm(service.research_concept, source_id)

    @app.get("/api/sources/{source_id}/research")
    def concept_research_runs(source_id: str):
        return call(service.concept_research_runs, source_id)

    @app.post("/api/sources/{source_id}/github-credential")
    def set_github_credential(source_id: str, payload: GitHubCredentialInput):
        return call_llm(service.set_github_credential, source_id, payload.token)

    @app.delete("/api/sources/{source_id}/github-credential")
    def delete_github_credential(source_id: str):
        return call_llm(service.delete_github_credential, source_id)

    @app.get("/api/github/settings")
    def github_settings():
        return service.github_status()

    @app.post("/api/github/token")
    def set_github_token(payload: GitHubCredentialInput):
        return call_llm(service.set_github_token, payload.token)

    @app.delete("/api/github/token")
    def delete_github_token():
        return call_llm(service.delete_github_token)

    @app.post("/api/github/test")
    def test_github_connection():
        return call(service.test_github_connection)

    @app.get("/api/github/repositories")
    def github_repositories():
        return call(service.github_repositories)

    @app.put("/api/sources/{source_id}")
    def update_source(source_id: str, payload: SourceUpdate):
        if payload.path is None and payload.name is None:
            raise HTTPException(status_code=400, detail="Aucun champ à modifier.")
        return call(service.update_source, source_id, payload.path, payload.name)

    @app.delete("/api/sources/{source_id}")
    def disable_source(source_id: str):
        return call(service.disable_source, source_id)

    @app.post("/api/sources/{source_id}/ingest", status_code=200)
    def ingest(source_id: str):
        # This local MVP runs ingestion synchronously, then returns its durable result.
        return call(service.ingest, source_id)

    @app.post("/api/sources/{source_id}/extract", status_code=202)
    def extract(source_id: str, payload: ExtractionInput, background_tasks: BackgroundTasks):
        run = call(service.start_extraction, source_id, payload.max_documents, payload.profile)
        background_tasks.add_task(service.run_extraction, run["id"])
        return run

    @app.get("/api/extractions")
    def extraction_runs(limit: int = Query(50, ge=1, le=200)):
        return service.extraction_runs(limit)

    @app.get("/api/sources/{source_id}/extraction-coverage")
    def extraction_coverage(
        source_id: str,
        profile: Literal["business", "technical"] = "business",
    ):
        return call(service.extraction_coverage, source_id, profile)

    @app.get("/api/extractions/{run_id}")
    def extraction_run(run_id: str):
        return call(service.get_extraction_run, run_id)

    @app.post("/api/extractions/{run_id}/interrupt")
    def interrupt_extraction(run_id: str):
        return call(service.interrupt_extraction, run_id)

    @app.get("/api/runs")
    def runs(limit: int = Query(100, ge=1, le=500)):
        return service.runs(limit)

    @app.get("/api/search")
    def search(q: str = "", limit: int = Query(10, ge=1, le=100)):
        return service.search(q, limit)

    @app.get("/api/documents/{document_id}")
    def document(document_id: str):
        item = service.get_document(document_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Document introuvable.")
        return item

    @app.get("/api/knowledge")
    def knowledge(q: str = ""):
        return service.knowledge(q)

    @app.get("/api/knowledge/{concept_id:path}/related")
    def related(concept_id: str, depth: int = Query(1, ge=1, le=3)):
        return service.related(concept_id, depth)

    @app.get("/api/knowledge/{concept_id:path}")
    def get_knowledge(concept_id: str):
        item = service.get_knowledge(concept_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Connaissance introuvable.")
        return item

    @app.post("/api/chat")
    def chat(payload: ChatInput):
        return service.chat(payload.question, payload.limit)

    @app.get("/api/llm/settings")
    def llm_settings():
        return service.llm.status()

    @app.put("/api/llm/settings")
    def update_llm_settings(payload: LLMSettingsInput):
        return call(
            service.llm.update, payload.provider, payload.model,
            payload.semantic_review_required,
        )

    @app.post("/api/llm/key")
    def set_llm_key(payload: APIKeyInput):
        return call_llm(service.llm.set_key, payload.api_key)

    @app.delete("/api/llm/key")
    def delete_llm_key():
        return call_llm(service.llm.delete_key)

    @app.post("/api/llm/test")
    def test_llm_connection():
        return call_llm(service.llm.test_connection)

    @app.get("/api/proposals")
    def proposals(status: str | None = None):
        return service.proposals(status)

    @app.post("/api/proposals", status_code=201)
    def propose(payload: ProposalInput):
        data = payload.model_dump()
        if not data["metadata"]:
            data["metadata"] = {"type": payload.type, "title": payload.title}
        return call(service.propose, data)

    @app.post("/api/proposals/{proposal_id}/validate")
    def validate_proposal(proposal_id: str):
        return call(service.validate_proposal, proposal_id)

    @app.post("/api/proposals/{proposal_id}/review")
    def review_proposal(proposal_id: str, payload: DecisionInput):
        return call(service.review_proposal, proposal_id, payload.decision, payload.reason)

    @app.get("/api/impact")
    def impact(q: str):
        return service.impact(q)

    @app.get("/api/events")
    def events(limit: int = Query(100, ge=1, le=500)):
        return service.events(limit)

    return app


app = create_app()
