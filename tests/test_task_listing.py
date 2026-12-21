from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi import FastAPI


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["awaiting_approval", "queued"])
async def test_listing_preserves_in_flight_task_state(status, monkeypatch):
    from orchestrator.api import routes
    from orchestrator import store
    from orchestrator.hitl import queue
    from orchestrator.schemas import (
        ApprovalLevel, ApprovalRequest, ApprovalStatus, TaskRecord, TaskStatus,
    )

    monkeypatch.setattr(routes, "task_store", store.task_store)
    monkeypatch.setattr(routes, "approval_queue", queue.approval_queue)
    task = TaskRecord(
        prompt="Local task listing regression",
        status=TaskStatus(status),
        created_at=(datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(),
    )
    store.task_store.save(task)
    if status == "awaiting_approval":
        # Auto-approval is enabled by the test fixture. Reproduce the interval
        # after resolution but before the worker has saved its next status.
        request = ApprovalRequest(
            task_id=task.id,
            level=ApprovalLevel.approve_action,
            reason="test final approval",
            proposed_action="local stub output",
        )
        queue.approval_queue.enqueue(request)
        assert queue.approval_queue.get(request.id).status == ApprovalStatus.approved
        assert not queue.approval_queue.list_pending(task_id=task.id)

    app = FastAPI()
    app.include_router(routes.router)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/v1/tasks")
    assert response.status_code == 200
    listed = next(row for row in response.json() if row["id"] == task.id)
    assert listed["status"] == status
    saved = store.task_store.get(task.id)
    assert saved.status == TaskStatus(status)
    assert saved.error == ""
