"""Laptop backends used with LabOnDemand (STORAGE_BACKEND=local)."""
import pytest

from app.services.storage import LocalBlobStore, PostgresJobQueue


def test_local_blob_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from app.config import get_settings
    get_settings.cache_clear()
    s = LocalBlobStore()
    s.ensure()
    s.put("photos", "org/a/b.jpg", b"jpeg", "image/jpeg")
    assert s.get("photos", "org/a/b.jpg") == b"jpeg"
    with pytest.raises(ValueError):
        s.get("photos", "../../etc/passwd")
    s.delete("photos", "org/a/b.jpg")
    assert not (tmp_path / "photos/org/a/b.jpg").exists()


def test_postgres_job_queue_visibility():
    q = PostgresJobQueue()
    q.send({"photo_id": "1"})
    q.send({"photo_id": "2"}, delay_s=3600)
    first = q.receive(max_messages=5, visibility_s=600)
    assert [m.job["photo_id"] for m in first] == ["1"]
    assert q.receive() == []  # invisible while being processed
    q.done(first[0])
    assert q.health()["approximate_messages"] == 1
