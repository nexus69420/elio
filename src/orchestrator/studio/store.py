from __future__ import annotations

from pathlib import Path
from typing import Optional

from orchestrator import config
from orchestrator.db import SessionLocal, init_db
from orchestrator.db_models import ReelRow
from orchestrator.schemas import utc_now
from orchestrator.studio.schemas import Reel


class ReelStore:
    def __init__(self) -> None:
        init_db()

    def save(self, reel: Reel) -> Reel:
        reel.updated_at = utc_now()
        with SessionLocal() as session:
            row = session.get(ReelRow, reel.id)
            if row is None:
                session.add(ReelRow(id=reel.id, payload_json=reel.model_dump_json(), status=reel.status.value))
            else:
                row.payload_json = reel.model_dump_json()
                row.status = reel.status.value
            session.commit()
        return reel

    def get(self, reel_id: str) -> Optional[Reel]:
        with SessionLocal() as session:
            row = session.get(ReelRow, reel_id)
            return Reel.model_validate_json(row.payload_json) if row else None

    def list_recent(self, limit: int = 50) -> list[Reel]:
        with SessionLocal() as session:
            rows = session.query(ReelRow).order_by(ReelRow.created_at.desc()).limit(limit).all()
            return [Reel.model_validate_json(r.payload_json) for r in rows]

    def update(self, reel_id: str, **fields) -> Reel:
        reel = self.get(reel_id)
        if reel is None:
            raise KeyError(reel_id)
        for key, value in fields.items():
            setattr(reel, key, value)
        return self.save(reel)


def project_dir(reel_id: str) -> Path:
    """Per-reel HyperFrames project folder (absolute)."""
    path = (config.settings.studio_dir / reel_id).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


reel_store = ReelStore()
