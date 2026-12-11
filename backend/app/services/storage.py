"""Azure Blob Storage + Azure Storage Queue. Entra ID (managed identity / az login) by
default, or a connection string. Tests replace these with in-memory fakes via set_*()."""

from __future__ import annotations

import base64
import json
from functools import lru_cache
from typing import Protocol

from ..config import get_settings

PHOTOS, EVIDENCE, POLICIES, REPORTS = "photos", "evidence", "policies", "reports"
CONTAINERS = (PHOTOS, EVIDENCE, POLICIES, REPORTS)


class BlobStore(Protocol):
    def put(self, container: str, name: str, data: bytes, content_type: str) -> None: ...
    def get(self, container: str, name: str) -> bytes: ...
    def delete(self, container: str, name: str) -> None: ...
    def health(self) -> dict: ...


class JobQueue(Protocol):
    def send(self, job: dict, delay_s: int = 0) -> None: ...
    def receive(self, max_messages: int = 4, visibility_s: int = 300) -> list: ...
    def done(self, msg) -> None: ...
    def health(self) -> dict: ...


def _credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


class AzureBlobStore:
    def __init__(self):
        from azure.storage.blob import BlobServiceClient

        s = get_settings()
        self.svc = (BlobServiceClient.from_connection_string(s.storage_connection_string)
                    if s.storage_connection_string
                    else BlobServiceClient(s.storage_blob_url, credential=_credential()))

    def ensure(self) -> None:
        from azure.core.exceptions import ResourceExistsError

        for c in CONTAINERS:
            try:
                self.svc.create_container(c)
            except ResourceExistsError:
                pass

    def put(self, container, name, data, content_type):
        from azure.storage.blob import ContentSettings

        self.svc.get_blob_client(container, name).upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=content_type))

    def get(self, container, name):
        return self.svc.get_blob_client(container, name).download_blob().readall()

    def delete(self, container, name):
        self.svc.get_blob_client(container, name).delete_blob(delete_snapshots="include")

    def health(self):
        try:
            self.svc.get_container_client(PHOTOS).get_container_properties()
            return {"ok": True}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}


class AzureJobQueue:
    def __init__(self):
        from azure.storage.queue import QueueClient

        s = get_settings()
        self.q = (QueueClient.from_connection_string(s.storage_connection_string, s.photo_queue)
                  if s.storage_connection_string
                  else QueueClient(s.storage_queue_url, s.photo_queue, credential=_credential()))

    def ensure(self) -> None:
        from azure.core.exceptions import ResourceExistsError

        try:
            self.q.create_queue()
        except ResourceExistsError:
            pass

    def send(self, job, delay_s=0):
        body = base64.b64encode(json.dumps(job).encode()).decode()
        self.q.send_message(body, visibility_timeout=delay_s or None)

    def receive(self, max_messages=4, visibility_s=300):
        msgs = self.q.receive_messages(messages_per_page=max_messages, max_messages=max_messages,
                                       visibility_timeout=visibility_s)
        out = []
        for m in msgs:
            try:
                m.job = json.loads(base64.b64decode(m.content))
            except Exception:  # noqa: BLE001 - malformed: drop it
                self.q.delete_message(m)
                continue
            out.append(m)
        return out

    def done(self, msg):
        self.q.delete_message(msg)

    def health(self):
        try:
            props = self.q.get_queue_properties()
            return {"ok": True, "approximate_messages": props.approximate_message_count}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}


class LocalBlobStore:
    """Files on this machine (STORAGE_BACKEND=local)."""

    def __init__(self):
        self.root = get_settings().data_dir

    def _path(self, container, name):
        from pathlib import Path

        p = (self.root / container / name).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("bad blob name")
        return p

    def ensure(self) -> None:
        for c in CONTAINERS:
            (self.root / c).mkdir(parents=True, exist_ok=True)

    def put(self, container, name, data, content_type):
        p = self._path(container, name)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)

    def get(self, container, name):
        return self._path(container, name).read_bytes()

    def delete(self, container, name):
        self._path(container, name).unlink(missing_ok=True)

    def health(self):
        return {"ok": self.root.exists(), "kind": "local", "path": str(self.root)}


class PostgresJobQueue:
    """Job queue in the database (STORAGE_BACKEND=local). SKIP LOCKED lets several
    workers share it safely; a message reappears after visibility_s unless done()."""

    def __init__(self):
        self.name = get_settings().photo_queue

    def ensure(self) -> None:  # the jobs table comes from the Alembic migration
        pass

    def send(self, job, delay_s=0):
        from datetime import timedelta

        from ..db import session_factory
        from ..models import Job, utcnow

        with session_factory()() as db:
            db.add(Job(queue=self.name, payload=job, visible_at=utcnow() + timedelta(seconds=delay_s)))
            db.commit()

    def receive(self, max_messages=4, visibility_s=300):
        from datetime import timedelta
        from types import SimpleNamespace

        from sqlalchemy import select

        from ..db import session_factory
        from ..models import Job, utcnow

        with session_factory()() as db:
            rows = db.scalars(select(Job).where(Job.queue == self.name, Job.visible_at <= utcnow())
                              .order_by(Job.created_at).limit(max_messages)
                              .with_for_update(skip_locked=True)).all()
            out = []
            for r in rows:
                r.visible_at = utcnow() + timedelta(seconds=visibility_s)
                r.dequeue_count += 1
                out.append(SimpleNamespace(id=r.id, job=dict(r.payload)))
            db.commit()
            return out

    def done(self, msg):
        from ..db import session_factory
        from ..models import Job

        with session_factory()() as db:
            row = db.get(Job, msg.id)
            if row:
                db.delete(row)
                db.commit()

    def health(self):
        from sqlalchemy import func, select

        from ..db import session_factory
        from ..models import Job

        try:
            with session_factory()() as db:
                n = db.scalar(select(func.count()).select_from(Job).where(Job.queue == self.name))
            return {"ok": True, "kind": "postgres", "approximate_messages": n}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)[:200]}


_blob: BlobStore | None = None
_queue: JobQueue | None = None


def blobs() -> BlobStore:
    global _blob
    if _blob is None:
        _blob = LocalBlobStore() if get_settings().storage_backend == "local" else AzureBlobStore()
    return _blob


def queue() -> JobQueue:
    global _queue
    if _queue is None:
        _queue = PostgresJobQueue() if get_settings().storage_backend == "local" else AzureJobQueue()
    return _queue


def set_backends(blob: BlobStore | None, q: JobQueue | None) -> None:
    """Used by tests and by restore tooling."""
    global _blob, _queue
    _blob, _queue = blob, q
