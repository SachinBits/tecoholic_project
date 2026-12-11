import io
import os

import pytest
from PIL import Image

# The app requires real Foundry/Postgres/Storage settings; the tests point them at SQLite and
# in-memory fakes (tests only; the product has no mock mode).
os.environ.update({
    "FOUNDRY_PROJECT_ENDPOINT": "https://test.services.ai.azure.com/api/projects/test",
    "STORAGE_CONNECTION_STRING": "UseTestFakes=true",
    "JWT_SECRET": "x" * 40,
    "COOKIE_SECURE": "false",
    "TRACING": "false",
    "MONTHLY_PHOTO_QUOTA": "20",
})


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    # TEST_DATABASE_URL=postgresql+psycopg://... runs the suite on a real PostgreSQL
    monkeypatch.setenv("DATABASE_URL", os.environ.get("TEST_DATABASE_URL")
                       or f"sqlite:///{tmp_path}/t.db")
    from app import db as dbmod
    from app.config import get_settings
    from app.services import storage
    from tests.fakes import MemoryBlobs, MemoryQueue

    get_settings.cache_clear()
    dbmod.engine.cache_clear()
    dbmod.session_factory.cache_clear()
    from app import models  # noqa: F401
    dbmod.Base.metadata.drop_all(dbmod.engine())
    dbmod.Base.metadata.create_all(dbmod.engine())
    blobs, q = MemoryBlobs(), MemoryQueue()
    storage.set_backends(blobs, q)
    yield {"blobs": blobs, "queue": q}
    storage.set_backends(None, None)
    dbmod.engine().dispose()


@pytest.fixture
def agent(monkeypatch):
    """Install a scripted Foundry agent + fixed vision findings."""
    from types import SimpleNamespace as NS

    import app.foundry as foundry
    import app.tools.analyze_image as ai
    from tests.fakes import ScriptedAgent

    holder = {}

    def install(script, findings, final_text="Found issues; please confirm."):
        a = ScriptedAgent(script, final_text)
        holder["agent"] = a
        monkeypatch.setattr(foundry, "openai_client", lambda: NS(responses=a))
        monkeypatch.setattr(ai, "analyze_jpeg", lambda jpeg: dict(findings))
        return a

    return install


def jpeg_bytes(exif_time: str | None = None) -> bytes:
    exif = Image.Exif()
    if exif_time:
        exif.get_ifd(0x8769)[0x9003] = exif_time
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), (120, 120, 120)).save(buf, "JPEG", exif=exif)
    return buf.getvalue()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        c.headers["x-siteguard-csrf"] = "1"
        yield c


def signup(c, company="Acme Contracting", email="owner@acme-contracting.com"):
    r = c.post("/api/auth/signup", json={"company": company, "name": "Owner", "email": email,
                                         "password": "Str0ng-pass!"})
    assert r.status_code == 200, r.text
    return r.json()
