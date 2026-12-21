"""Public activity and answer snapshots shared between workers and API streams.

Only user-facing answer text is published here, never model reasoning or credentials.
"""
from __future__ import annotations

import json
from typing import Any

from orchestrator.runtime_llm import runtime_llm


class ActivityStore:
    def get(self, task_id: str) -> dict[str, Any]:
        raw = runtime_llm.client.get(f"activity:{task_id}")
        return json.loads(raw) if raw else {}

    def update(self, task_id: str | None, **fields: Any) -> None:
        if not task_id:
            return
        data = {**self.get(task_id), **fields}
        runtime_llm.client.setex(f"activity:{task_id}", 86400, json.dumps(data))


activity_store = ActivityStore()
