from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from ..models import Audit, Org, Photo, Site


@dataclass
class JobContext:
    """Everything a tool may touch while one photo is processed. Always one tenant."""
    db: Session
    org: Org
    site: Site
    audit: Audit
    photo: Photo
    findings: dict[str, Any] | None = None
    heat: dict[str, Any] | None = None
    citations: list[dict] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)

    @property
    def captured_at(self) -> str:
        return self.photo.captured_at.isoformat(timespec="minutes") if self.photo.captured_at else ""
