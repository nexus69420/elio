import json

import fakeredis
import httpx
import pytest

HTTP_CLIENT = httpx.AsyncClient


@pytest.fixture
def chat_config(monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.graph import nodes
    monkeypatch.setattr(runtime_llm, "_client", fakeredis.FakeRedis(decode_responses=True))
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter", openrouter_api_key="test-private"))
    monkeypatch.setattr(nodes.settings, "hitl_force_final", False)
    return runtime_llm


def mock_http(monkeypatch, handler):
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: HTTP_CLIENT(**kwargs, transport=httpx.MockTransport(handler)))


def stream(text, model="nvidia/nemotron-3.5-super-vl:free"):
    chunk = json.dumps({"model": model, "choices": [{"delta": {"content": text}}],
                        "usage": {"prompt_tokens": 20, "completion_tokens": 10, "cost": 0}})
    return httpx.Response(200, text=f"data: {chunk}\n\ndata: [DONE]\n\n")


@pytest.mark.parametrize("prompt,mode,previous,expected", [
    ("Hello!", "auto", "", "chat"),
    ("Make that shorter", "auto", "work", "chat"),
    ("Plan my day in three steps. Do not browse or call tools.", "auto", "", "chat"),
    ("Explain recursion", "auto", "", "chat"),
    ("Search for the latest Python release", "auto", "", "work"),
    ("List my GitHub issues", "auto", "", "work"),
    ("Write a file called notes.txt", "auto", "", "work"),
    ("Run this code", "auto", "", "work"),
    ("Go ahead", "auto", "work", "work"),
    ("Explain recursion", "work", "", "work"),
    ("Search the web", "chat", "", "chat"),
])
def test_routing(prompt, mode, previous, expected):
    from orchestrator.routing import execution_path
    assert execution_path(prompt, mode, previous_path=previous) == expected
    assert execution_path(prompt, mode, preset_id="chosen-team") == "work"


@pytest.mark.asyncio
async def test_direct_reply_uses_one_stream_no_graph_and_keeps_history(chat_config, monkeypatch):
    from orchestrator.graph import workflow
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    from orchestrator.tracing.spans import trace_store
    from orchestrator.llm.transcript import transcript_store
    calls = []
    def handler(req):
        body = json.loads(req.content)
        calls.append(body)
        return stream("**Cedar** is the project name.")
    mock_http(monkeypatch, handler)
    monkeypatch.setattr(workflow, "get_graph", lambda: pytest.fail("Chat must bypass the graph"))
    parent = task_store.save(TaskRecord(prompt="Project name is Cedar.", deliverable="We are discussing Cedar.", status=TaskStatus.completed))
    task = task_store.save(TaskRecord(prompt="What is its name?", parent_task_id=parent.id, force_hitl=False))
    final = await workflow.run_task(task.id, task.prompt, force_hitl=False)
    assert final["deliverable"] == "**Cedar** is the project name."
    assert len(calls) == 1
    assert calls[0]["stream"]
    assert "Prefer 3 subtasks" not in calls[0]["messages"][0]["content"]
    assert calls[0]["models"] == ["nvidia/nemotron-3.5-super-vl:free", "particle-ai/particle-1:free", "google/gemma-4-31b-it:free"]
    assert calls[0]["provider"]["max_price"] == {"prompt": 0, "completion": 0}
    assert calls[0]["reasoning"] == {"enabled": False}
    assert calls[0]["messages"][-2:] == [{"role": "assistant", "content": "We are discussing Cedar."}, {"role": "user", "content": task.prompt}]
    saved = task_store.get(task.id)
    assert saved.status == TaskStatus.completed and saved.execution_path == "chat"
    spans = {s["name"] for s in trace_store.list_spans(task.id)}
    assert "chat" in spans and not spans.intersection({"plan", "review", "synthesize"})
    assert transcript_store.list_turns(task.id)[0]["model"] == "nvidia/nemotron-3.5-super-vl:free"


@pytest.mark.asyncio
async def test_empty_stream_retries_once_but_partial_stream_does_not(chat_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    calls = []
    def handler(req):
        calls.append(req)
        return httpx.Response(200, text="data: [DONE]\n\n") if len(calls) == 1 else stream("Ready")
    mock_http(monkeypatch, handler)
    task = task_store.save(TaskRecord(prompt="Hello", force_hitl=False))
    await run_task(task.id, task.prompt, force_hitl=False)
    assert len(calls) == 2 and task_store.get(task.id).status == TaskStatus.completed
    calls.clear()
    def broken(req):
        calls.append(req)
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"Partial"}}]}\n\n')
    mock_http(monkeypatch, broken)
    task = task_store.save(TaskRecord(prompt="Hello again", force_hitl=False))
    with pytest.raises(RuntimeError, match="before completion"):
        await run_task(task.id, task.prompt, force_hitl=False)
    assert len(calls) == 1 and task_store.get(task.id).status == TaskStatus.failed


@pytest.mark.asyncio
@pytest.mark.parametrize("valid_second", [True, False])
async def test_json_repair_is_bounded_and_checks_keys(chat_config, monkeypatch, valid_second):
    from orchestrator.llm.client import LLMClient
    from orchestrator.llm.errors import ModelResponseError
    calls = []
    def handler(req):
        body = json.loads(req.content)
        calls.append(body)
        text = '{"subtasks":[]}' if valid_second and len(calls) == 2 else '{"wrong":"keys"}'
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})
    mock_http(monkeypatch, handler)
    client = LLMClient()
    if valid_second:
        parsed, _ = await client.chat_json(system="Plan", user="Task", required_keys=("subtasks",))
        assert parsed == {"subtasks": []}
    else:
        with pytest.raises(ModelResponseError, match="two attempts"):
            await client.chat_json(system="Plan", user="Task", required_keys=("subtasks",))
    assert len(calls) == 2
    assert "matching the requested keys" in calls[1]["messages"][-1]["content"]


@pytest.mark.asyncio
async def test_direct_chat_preserves_final_approval(chat_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord
    from orchestrator.graph import nodes
    observed = []
    enqueue = nodes.approval_queue.enqueue
    def capture(req):
        observed.append(req)
        return enqueue(req)
    monkeypatch.setattr(nodes.approval_queue, "enqueue", capture)
    mock_http(monkeypatch, lambda req: stream("A harmless draft"))
    task = task_store.save(TaskRecord(prompt="Say hello", force_hitl=True))
    await run_task(task.id, task.prompt, force_hitl=True)
    assert len(observed) == 1
    assert observed[0].proposed_action == "A harmless draft"


@pytest.mark.asyncio
async def test_direct_chat_rejection_is_preserved(chat_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus, ApprovalStatus
    from orchestrator.graph import nodes
    async def reject(request_id):
        request = nodes.approval_queue.get(request_id)
        request.status = ApprovalStatus.rejected
        return request
    monkeypatch.setattr(nodes.approval_queue, "wait", reject)
    mock_http(monkeypatch, lambda req: stream("Not approved"))
    task = task_store.save(TaskRecord(prompt="Say hello", force_hitl=True))
    await run_task(task.id, task.prompt, force_hitl=True)
    assert task_store.get(task.id).status == TaskStatus.rejected


@pytest.mark.asyncio
async def test_total_deadline_fails_clearly_without_retry(chat_config, monkeypatch):
    import asyncio
    from orchestrator.llm.client import settings
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    monkeypatch.setattr(settings, "openrouter_request_timeout", 0.01)
    calls = []
    async def slow(req):
        calls.append(req)
        await asyncio.sleep(0.1)
        return stream("Too late")
    mock_http(monkeypatch, slow)
    task = task_store.save(TaskRecord(prompt="Hello", force_hitl=False))
    with pytest.raises(RuntimeError, match="too long"):
        await run_task(task.id, task.prompt, force_hitl=False)
    assert len(calls) == 1
    assert task_store.get(task.id).status == TaskStatus.failed


@pytest.mark.asyncio
async def test_rate_limit_does_not_retry_or_select_paid_model(chat_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord
    calls = []
    def limited(req):
        calls.append(json.loads(req.content))
        return httpx.Response(429, json={"error": {"message": "Rate limited"}})
    mock_http(monkeypatch, limited)
    task = task_store.save(TaskRecord(prompt="Hello", force_hitl=False))
    with pytest.raises(RuntimeError, match="limit"):
        await run_task(task.id, task.prompt, force_hitl=False)
    assert len(calls) == 1
    assert all(model.endswith(":free") for model in calls[0]["models"])


@pytest.mark.asyncio
async def test_rate_limit_inside_successful_stream_is_not_retried(chat_config, monkeypatch):
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord
    calls = []
    def limited(req):
        calls.append(req)
        return httpx.Response(200, text='data: {"error":{"code":429}}\n\n')
    mock_http(monkeypatch, limited)
    task = task_store.save(TaskRecord(prompt="Hello", force_hitl=False))
    with pytest.raises(RuntimeError, match="limit"):
        await run_task(task.id, task.prompt, force_hitl=False)
    assert len(calls) == 1
