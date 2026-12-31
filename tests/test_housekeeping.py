"""Deleting chats and videos, bringing a video back, and not re-listing connector tools on every poll."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from orchestrator.studio.schemas import Post, Reel, ReelStatus


@pytest.fixture
def client():
    from orchestrator.main import app

    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _reel(**kw) -> Reel:
    from orchestrator.studio import store

    reel = store.reel_store.save(Reel(prompt="A test video", **{"status": ReelStatus.review, **kw}))
    (store.project_dir(reel.id) / "clip.txt").write_text("footage")
    return reel


async def test_a_deleted_video_can_be_brought_back_whole(client):
    from orchestrator.studio import store

    reel = _reel()
    async with client as c:
        assert (await c.patch(f"/v1/studio/reels/{reel.id}", json={"name": " Chai "})).json()["name"] == "Chai"
        assert (await c.delete(f"/v1/studio/reels/{reel.id}")).status_code == 200
        assert (await c.get(f"/v1/studio/reels/{reel.id}")).status_code == 404
        back = await c.post(f"/v1/studio/reels/{reel.id}/restore")
        assert back.status_code == 200 and back.json()["name"] == "Chai"
        assert back.json()["created_at"] == reel.created_at
        assert (store.project_dir(reel.id) / "clip.txt").read_text() == "footage"
        assert (await c.post(f"/v1/studio/reels/{reel.id}/restore")).status_code == 409
        assert (await c.post("/v1/studio/reels/reel_nothere/restore")).status_code == 404
        assert (await c.post("/v1/studio/reels/reel_..%2F..%2Fx/restore")).status_code in (404, 409)


@pytest.mark.parametrize("kw", [{"status": ReelStatus.rendering}, {"posts": [Post(platform="youtube")]}])
async def test_a_busy_or_scheduled_video_is_not_deleted(client, kw):
    reel = _reel(**kw)
    async with client as c:
        assert (await c.delete(f"/v1/studio/reels/{reel.id}")).status_code == 409
        assert (await c.get(f"/v1/studio/reels/{reel.id}")).status_code == 200


async def test_deleting_a_chat_removes_every_turn_and_its_approvals_only(client):
    from orchestrator.hitl import queue
    from orchestrator.schemas import ApprovalRequest, TaskRecord, TaskStatus
    from orchestrator.store import task_store

    first = task_store.save(TaskRecord(prompt="one", status=TaskStatus.completed))
    last = task_store.save(TaskRecord(prompt="two", status=TaskStatus.completed, parent_task_id=first.id))
    other = task_store.save(TaskRecord(prompt="other", status=TaskStatus.completed))
    busy = task_store.save(TaskRecord(prompt="busy", status=TaskStatus.executing))
    for t in (last, other):
        queue.approval_queue.enqueue(ApprovalRequest(task_id=t.id, level="approve_action", reason="r", proposed_action="x"))
    from orchestrator.llm.transcript import transcript_store

    transcript_store.append(task_id=first.id, agent="a", messages=[], response="secret", model="m", provider="p",
                            input_tokens=1, output_tokens=1)
    async with client as c:
        assert set((await c.delete(f"/v1/tasks/{last.id}")).json()["deleted"]) == {first.id, last.id}
        assert (await c.delete(f"/v1/tasks/{busy.id}")).status_code == 409
        assert (await c.delete(f"/v1/tasks/{last.id}")).status_code == 404
    assert transcript_store.list_turns(first.id) == []
    assert task_store.get(first.id) is None and task_store.get(other.id) is not None


def test_connector_tools_are_listed_once_until_a_reload(monkeypatch):
    from orchestrator.tools import mcp_bridge

    calls = []
    monkeypatch.setattr(mcp_bridge, "_PROBES", {})
    monkeypatch.setattr(mcp_bridge, "_probe", lambda cfg: calls.append(cfg) or {"name": "x", "ok": True, "tools": [], "error": None})
    for _ in range(3):
        mcp_bridge.probe_mcp_server({"name": "x"})
    assert len(calls) == 1
    mcp_bridge.probe_mcp_server({"name": "x"}, fresh=True)
    mcp_bridge.probe_mcp_server({"name": "x", "args": ["changed"]})
    assert len(calls) == 3


async def test_a_video_without_footage_has_no_cover(client):
    reel = _reel()
    async with client as c:
        assert (await c.get(f"/studio-media/{reel.id}/{reel.media_token}/cover.jpg")).status_code == 404


async def test_a_running_job_neither_undoes_a_rename_nor_revives_a_deleted_video(client):
    from orchestrator.studio import store

    reel = _reel()
    held = store.reel_store.get(reel.id)  # what a render keeps in hand
    async with client as c:
        await c.patch(f"/v1/studio/reels/{reel.id}", json={"name": "New title"})
        assert store.reel_store.save(held).name == "New title"
        await c.delete(f"/v1/studio/reels/{reel.id}")
        with pytest.raises(KeyError):
            store.reel_store.save(held)
        (store.project_dir(reel.id) / "late.txt").write_text("written after the delete")
        assert reel.id in [r["id"] for r in (await c.get("/v1/studio/trash")).json()]
        assert (await c.post(f"/v1/studio/reels/{reel.id}/restore")).status_code == 200
        assert reel.id not in [r["id"] for r in (await c.get("/v1/studio/trash")).json()]


def test_an_old_video_keeps_one_media_link():
    import json

    from orchestrator.db import SessionLocal
    from orchestrator.db_models import ReelRow
    from orchestrator.studio import store

    reel = _reel()
    with SessionLocal() as session:
        row = session.get(ReelRow, reel.id)
        payload = json.loads(row.payload_json)
        del payload["media_token"]
        row.payload_json = json.dumps(payload)
        session.commit()
    token = store.reel_store.get(reel.id).media_token
    assert token == store.reel_store.get(reel.id).media_token
