import json

import fakeredis
import httpx
import pytest
from fastapi import FastAPI


@pytest.fixture
def stream_config(monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    monkeypatch.setattr(runtime_llm, "_client", fakeredis.FakeRedis(decode_responses=True))
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter", openrouter_api_key="test-private-key"))
    return runtime_llm


class Chunks(httpx.AsyncByteStream):
    def __init__(self, parts, before_chunk=None):
        self.parts = parts
        self.before_chunk = before_chunk

    async def __aiter__(self):
        for part in self.parts:
            if self.before_chunk:
                self.before_chunk()
            yield part.encode()


@pytest.mark.asyncio
async def test_provider_stream_publishes_answer_before_completion(stream_config, monkeypatch):
    from orchestrator.activity import activity_store
    from orchestrator.llm.client import LLMClient, current_task_id
    observed = []
    def handler(request):
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["provider"]["max_price"] == {"prompt": 0, "completion": 0}
        parts = [': keep-alive\n\ndata: {"choices":[{"delta":{"content":"**Hello","reasoning":"private thoughts"}}]}\n\n',
                 'data: {"model":"example/general:free","choices":[{"delta":{"content":" world**"}}]}\n\n',
                 'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":2,"cost":0}}\n\ndata: [DONE]\n\n']
        return httpx.Response(200, stream=Chunks(parts, lambda: observed.append(activity_store.get("stream-test"))))
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(**kwargs, transport=httpx.MockTransport(handler)))
    token = current_task_id.set("stream-test")
    try:
        response = await LLMClient().chat(messages=[{"role": "user", "content": "hi"}], stream=True)
    finally:
        current_task_id.reset(token)
    assert any(s.get("answer") == "**Hello" and s["streaming"] for s in observed)
    assert response["content"] == "**Hello world**"
    assert response["model"] == "example/general:free"
    assert response["input_tokens"] == 10
    snapshot = activity_store.get("stream-test")
    assert snapshot["answer"] == response["content"]
    assert snapshot["streaming"] is False
    assert "private thoughts" not in json.dumps(snapshot)


@pytest.mark.asyncio
@pytest.mark.parametrize("ending", ['data: {"error":{"message":"failed"}}\n\n', ''])
async def test_interrupted_stream_keeps_partial_but_does_not_succeed(stream_config, ending):
    from orchestrator.llm.streaming import consume_stream
    from orchestrator.activity import activity_store
    content = 'data: {"choices":[{"delta":{"content":"Partial"}}]}\n\n' + ending
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, text=content))) as client:
        with pytest.raises(RuntimeError, match="stream"):
            await consume_stream(client, "https://example.test", body={}, headers={}, model="test", task_id="broken")
    assert activity_store.get("broken") == {"label": "Writing", "answer": "Partial", "streaming": False}


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol,content", [
    ("ollama", '{"message":{"content":"Hello"},"done":false}\n{"message":{"content":" world"},"done":true,"prompt_eval_count":4,"eval_count":2}\n'),
    ("anthropic", 'event: message_start\ndata: {"type":"message_start","message":{"usage":{"input_tokens":4}}}\n\ndata: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hello world"}}\n\ndata: {"type":"message_delta","usage":{"output_tokens":2}}\n\ndata: {"type":"message_stop"}\n\n'),
])
async def test_other_provider_stream_protocols(stream_config, protocol, content):
    from orchestrator.llm.streaming import consume_stream
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, text=content))) as client:
        response = await consume_stream(client, "https://example.test", body={}, headers={}, model="test", task_id="other", protocol=protocol)
    assert response["content"] == "Hello world"
    assert response["input_tokens"] == 4
    assert response["output_tokens"] == 2


@pytest.mark.asyncio
async def test_output_limit_is_not_a_complete_reply(stream_config):
    from orchestrator.llm.streaming import consume_stream
    content = 'data: {"choices":[{"delta":{"content":"Cut off"},"finish_reason":"length"}]}\n\ndata: [DONE]\n\n'
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200, text=content))) as client:
        with pytest.raises(RuntimeError, match="output limit"):
            await consume_stream(client, "https://example.test", body={}, headers={}, model="test", task_id="limited")


@pytest.mark.asyncio
async def test_task_events_auth_and_completed_snapshot(stream_config, monkeypatch):
    from orchestrator.api import routes
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    from orchestrator.auth import settings
    monkeypatch.setattr(routes, "task_store", task_store)
    monkeypatch.setattr(settings, "orchestrator_api_token", "test-auth")
    task = task_store.save(TaskRecord(prompt="hello", status=TaskStatus.completed, deliverable="**Hello**"))
    app = FastAPI()
    app.include_router(routes.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        path = f"/v1/tasks/{task.id}/events"
        assert (await client.get(path)).status_code == 401
        response = await client.get(path, headers={"X-API-Key": "test-auth"})
        data = json.loads(response.text.removeprefix("data: ").strip())
        assert data["task"]["deliverable"] == "**Hello**"
        assert response.headers["content-type"].startswith("text/event-stream")
        assert (await client.get("/v1/tasks/missing/events", headers={"X-API-Key": "test-auth"})).status_code == 404


@pytest.mark.asyncio
async def test_followup_persists_lineage_and_rejects_running_parent(stream_config, monkeypatch):
    from orchestrator.api import routes
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    monkeypatch.setattr(routes, "task_store", task_store)
    monkeypatch.setattr(routes.run_task_job, "delay", lambda *args: None)
    parent = task_store.save(TaskRecord(prompt="First question", title="A conversation", status=TaskStatus.completed, deliverable="First answer"))
    app = FastAPI()
    app.include_router(routes.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/v1/tasks", json={"prompt": "Make it shorter", "parent_task_id": parent.id})
        assert response.status_code == 200
        child = response.json()
        assert child["title"] == "A conversation"
        turns = (await client.get(f"/v1/tasks/{child['id']}/conversation")).json()
        assert [t["prompt"] for t in turns] == ["First question", "Make it shorter"]
        assert turns[0]["deliverable"] == "First answer"
        assert (await client.post("/v1/tasks", json={"prompt": "Too early", "parent_task_id": child["id"]})).status_code == 409
        assert (await client.post("/v1/tasks", json={"prompt": "Missing", "parent_task_id": "missing"})).status_code == 404


@pytest.mark.asyncio
async def test_followup_passes_history_to_model(stream_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    from orchestrator.graph import nodes
    original = nodes.llm_client.chat
    prompts = []
    async def capture(**kwargs):
        prompts.extend(m["content"] for m in kwargs["messages"])
        return await original(**kwargs)
    # Use deterministic stub output; the assertion checks the effective model input.
    from orchestrator.runtime_llm import LLMSettingsUpdate
    stream_config.update(LLMSettingsUpdate(llm_provider="stub"))
    monkeypatch.setattr(nodes.llm_client, "chat", capture)
    parent = task_store.save(TaskRecord(prompt="Remember the project name: Cedar", status=TaskStatus.completed, deliverable="We are discussing Cedar."))
    task = task_store.save(TaskRecord(prompt="What was the name?", parent_task_id=parent.id))
    await run_task(task.id, task.prompt, force_hitl=False)
    assert "We are discussing Cedar." in prompts
    assert "What was the name?" in prompts
    assert task_store.get(task.id).prompt == "What was the name?"
