from __future__ import annotations

import json
import shutil
from datetime import datetime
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
                if (_trash_dir(reel.id) / TRASHED).is_file():
                    raise KeyError(reel.id)  # deleted while a job was still running: the job must not bring it back
                session.add(ReelRow(id=reel.id, payload_json=reel.model_dump_json(), status=reel.status.value))
            else:
                # a render holds its copy for minutes; the title may have been changed meanwhile
                reel.name = json.loads(row.payload_json).get("name", "")
                row.payload_json = reel.model_dump_json()
                row.status = reel.status.value
            session.commit()
        return reel

    def get(self, reel_id: str) -> Optional[Reel]:
        with SessionLocal() as session:
            row = session.get(ReelRow, reel_id)
            reel = _read(row) if row else None
            session.commit()
            return reel

    def list_recent(self, limit: int = 50) -> list[Reel]:
        with SessionLocal() as session:
            rows = session.query(ReelRow).order_by(ReelRow.created_at.desc()).limit(limit).all()
            reels = [_read(r) for r in rows]
            session.commit()
            return reels

    def update(self, reel_id: str, **fields) -> Reel:
        reel = self.get(reel_id)
        if reel is None:
            raise KeyError(reel_id)
        for key, value in fields.items():
            setattr(reel, key, value)
        return self.save(reel)

    def rename(self, reel_id: str, name: str) -> Reel:
        with SessionLocal() as session:
            row = session.get(ReelRow, reel_id, with_for_update=True)
            if row is None:
                raise KeyError(reel_id)
            reel = _read(row)
            reel.name = name
            row.payload_json = reel.model_dump_json()
            session.commit()
        return reel

    def trash(self, reel_id: str) -> None:
        """Take a video out of Elio. Its files and settings wait in `_trash` so it can be restored."""
        reel = self.get(reel_id)
        if reel is None:
            raise KeyError(reel_id)
        target = _trash_dir(reel_id)
        shutil.rmtree(target, ignore_errors=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        files = (config.settings.studio_dir / reel_id).resolve()
        if files.is_dir():
            shutil.move(str(files), str(target))
        target.mkdir(exist_ok=True)
        (target / TRASHED).write_text(reel.model_dump_json())
        with SessionLocal() as session:
            session.query(ReelRow).filter(ReelRow.id == reel_id).delete()
            session.commit()

    def restore(self, reel_id: str) -> Reel:
        source = _trash_dir(reel_id)
        if not (source / TRASHED).is_file():
            raise KeyError(reel_id)
        reel = Reel.model_validate_json((source / TRASHED).read_text())
        target = (config.settings.studio_dir / reel_id).resolve()
        shutil.copytree(source, target, dirs_exist_ok=True)  # the folder may be back: a late job or a page asked for it
        shutil.rmtree(source)
        (target / TRASHED).unlink()
        with SessionLocal() as session:  # back at its old place in the list, not at the top
            session.merge(ReelRow(id=reel.id, payload_json=reel.model_dump_json(), status=reel.status.value,
                                  created_at=datetime.fromisoformat(reel.created_at)))
            session.commit()
        return reel

    def trashed(self) -> list[Reel]:
        """Deleted videos that can still be restored, newest first."""
        found = sorted((config.settings.studio_dir / "_trash").glob(f"*/{TRASHED}"), key=lambda p: -p.stat().st_mtime)
        return [Reel.model_validate_json(p.read_text()) for p in found]


def _read(row: ReelRow) -> Reel:
    reel = Reel.model_validate_json(row.payload_json)
    if "media_token" not in json.loads(row.payload_json):  # saved before links were signed: keep the new token
        row.payload_json = reel.model_dump_json()
    return reel


TRASHED = "trashed-reel.json"


def _trash_dir(reel_id: str) -> Path:
    return (config.settings.studio_dir / "_trash" / reel_id).resolve()


def project_dir(reel_id: str) -> Path:
    """Per-reel HyperFrames project folder (absolute)."""
    path = (config.settings.studio_dir / reel_id).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


reel_store = ReelStore()
