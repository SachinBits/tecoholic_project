"""SiteGuard API + web app (FastAPI). Serves /api/* and the built React SPA."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import foundry
from .auth import CSRF_HEADER
from .config import ROOT, get_settings, require_configured
from .db import engine
from .routers import accuracy, audits, auth, dashboard, incidents, org, reports, rules, sites
from .services.storage import blobs, queue

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("siteguard")
SPA = ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    require_configured()  # no Foundry/DB/Storage → do not start
    for backend in (blobs(), queue()):
        ensure = getattr(backend, "ensure", None)
        if ensure:
            ensure()
    if get_settings().tracing and foundry.enable_tracing():
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(app)
        except Exception:  # noqa: BLE001
            pass
    yield


app = FastAPI(title="SiteGuard API", version="2.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")


@app.middleware("http")
async def security(request: Request, call_next):
    if (request.url.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE")
            and request.headers.get(CSRF_HEADER) != "1"):
        return JSONResponse({"detail": "Missing CSRF header"}, status_code=403)
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(self), geolocation=()")
    if get_settings().cookie_secure:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if not request.url.path.startswith("/api/docs"):
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
    return resp


for r in (auth, org, sites, audits, incidents, reports, rules, dashboard, accuracy):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    out = {}
    try:
        with engine().connect() as c:
            c.execute(text("SELECT 1"))
        out["database"] = {"ok": True}
    except Exception as exc:  # noqa: BLE001
        out["database"] = {"ok": False, "error": str(exc)[:200]}
    out["blob_storage"] = blobs().health()
    out["queue"] = queue().health()
    out["foundry"] = foundry.health()
    out["ok"] = all(v.get("ok") for v in out.values())
    return JSONResponse(out, status_code=200 if out["ok"] else 503)


@app.get("/api/{path:path}", include_in_schema=False)
def api_404(path: str):
    return JSONResponse({"detail": "Not found"}, status_code=404)


# ---------- React single-page app ----------
if (SPA / "assets").exists():
    app.mount("/assets", StaticFiles(directory=SPA / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    candidate = (SPA / path).resolve()
    if path and candidate.is_file() and SPA.resolve() in candidate.parents:
        return FileResponse(candidate)
    index = SPA / "index.html"
    if not index.exists():
        return JSONResponse({"detail": "Frontend not built: cd frontend && npm run build"}, 404)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
