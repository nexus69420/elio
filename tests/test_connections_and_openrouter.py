import asyncio
import base64
import hashlib
import json
from urllib.parse import parse_qs, urlparse

import fakeredis
import httpx
import pytest


def test_openrouter_reported_cost_is_used():
    from orchestrator.costing import estimate_task_cost
    result = estimate_task_cost([{
        "provider": "openrouter", "model": "example/paid", "input_tokens": 20,
        "output_tokens": 10, "reported_cost_usd": 0.0123,
    }])
    assert result["cost_usd"] == 0.0123
    assert result["by_model"][0]["cost_usd"] == 0.0123


@pytest.fixture
def integration_config(monkeypatch):
    from orchestrator.runtime_mcp import runtime_mcp
    from orchestrator.runtime_llm import runtime_llm
    from orchestrator.github_oauth import settings
    redis = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(runtime_mcp, "_client", redis)
    monkeypatch.setattr(runtime_llm, "_client", redis)
    monkeypatch.setattr(settings, "github_oauth_client_id", "test-client-id")
    monkeypatch.setattr(settings, "github_oauth_client_secret", "")
    return redis


def mock_http(monkeypatch, handler):
    original = httpx.AsyncClient
    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return original(*args, **kwargs)
    monkeypatch.setattr(httpx, "AsyncClient", factory)


def ready(redis, session_id):
    from orchestrator.github_device import PREFIX
    data = json.loads(redis.get(PREFIX + session_id))
    data["next_poll"] = 0
    redis.set(PREFIX + session_id, json.dumps(data), keepttl=True)


@pytest.mark.asyncio
async def test_device_flow_client_id_only_and_poll_interval(integration_config, monkeypatch):
    from orchestrator.github_device import start_device, poll_device
    calls = []
    def handler(req):
        calls.append(req)
        return httpx.Response(200, json={"device_code": "private-code", "user_code": "ABCD-EFGH", "interval": 5, "expires_in": 900})
    mock_http(monkeypatch, handler)
    device = await start_device("operator")
    assert "private-code" not in json.dumps(device)
    assert "client_secret" not in calls[0].content.decode()
    assert device["verification_uri"] == "https://github.com/login/device"
    assert (await poll_device(device["session_id"], "operator"))["status"] == "pending"
    assert len(calls) == 1  # No premature upstream polling.


@pytest.mark.asyncio
async def test_device_slow_down_then_connect_and_no_replay(integration_config, monkeypatch):
    from orchestrator.github_device import start_device, poll_device
    from orchestrator.runtime_mcp import runtime_mcp
    responses = [
        {"device_code": "secret-device", "user_code": "ABCD-EFGH", "interval": 5, "expires_in": 900},
        {"error": "slow_down"}, {"access_token": "secret-access"}, {"login": "test-user"},
    ]
    mock_http(monkeypatch, lambda req: httpx.Response(200, json=responses.pop(0)))
    d = await start_device("operator")
    ready(integration_config, d["session_id"])
    assert (await poll_device(d["session_id"], "operator"))["interval"] == 10
    ready(integration_config, d["session_id"])
    result = await poll_device(d["session_id"], "operator")
    assert result == {"status": "connected", "login": "test-user"}
    assert "secret-access" not in json.dumps(result)
    assert runtime_mcp._secrets()["github"]["GITHUB_TOKEN"] == "secret-access"
    assert (await poll_device(d["session_id"], "operator"))["status"] == "expired"


@pytest.mark.asyncio
@pytest.mark.parametrize("error,status", [("access_denied", "denied"), ("expired_token", "expired")])
async def test_device_denial_and_expiry(integration_config, monkeypatch, error, status):
    from orchestrator.github_device import start_device, poll_device
    responses = [{"device_code": "private", "user_code": "TEST-CODE"}, {"error": error}]
    mock_http(monkeypatch, lambda req: httpx.Response(200, json=responses.pop(0)))
    d = await start_device("operator")
    ready(integration_config, d["session_id"])
    assert (await poll_device(d["session_id"], "operator"))["status"] == status


@pytest.mark.asyncio
async def test_device_cancel_and_actor_binding(integration_config, monkeypatch):
    from orchestrator.github_device import start_device, poll_device, cancel_device
    mock_http(monkeypatch, lambda req: httpx.Response(200, json={"device_code": "private", "user_code": "TEST-CODE"}))
    d = await start_device("operator")
    with pytest.raises(PermissionError):
        await poll_device(d["session_id"], "different-actor")
    cancel_device(d["session_id"], "operator")
    assert (await poll_device(d["session_id"], "operator"))["status"] == "expired"


@pytest.mark.asyncio
async def test_disconnect_invalidates_pending_device_login(integration_config, monkeypatch):
    from orchestrator.github_device import start_device, poll_device
    from orchestrator.runtime_mcp import runtime_mcp
    mock_http(monkeypatch, lambda req: httpx.Response(200, json={"device_code": "private", "user_code": "TEST-CODE"}))
    d = await start_device("operator")
    runtime_mcp.disable_connector("github")
    assert (await poll_device(d["session_id"], "operator"))["status"] == "expired"


def test_disconnect_disables_native_tools_and_removes_credentials(integration_config):
    from orchestrator.runtime_mcp import runtime_mcp, ConnectorEnableBody, McpRuntimeUpdate
    from orchestrator.tools.native_github import register_native_github_tools
    runtime_mcp.enable_connector("github", ConnectorEnableBody(secrets={"GITHUB_TOKEN": "private-token"}))
    assert register_native_github_tools(reload=True)
    public = runtime_mcp.update(McpRuntimeUpdate(enabled=True))
    assert "private-token" not in json.dumps(public)
    runtime_mcp.disable_connector("github")
    assert not register_native_github_tools(reload=True)
    assert "github" not in runtime_mcp._secrets()


@pytest.mark.asyncio
async def test_openrouter_pkce_exchange_is_single_use(integration_config, monkeypatch):
    from orchestrator import openrouter_auth as auth
    from orchestrator.runtime_llm import runtime_llm
    start = auth.start_authorize("operator")
    params = parse_qs(urlparse(start["authorize_url"]).query)
    state = params["state"][0]
    stored = json.loads(integration_config.get(auth.PREFIX + state))
    expected = base64.urlsafe_b64encode(hashlib.sha256(stored["verifier"].encode()).digest()).decode().rstrip("=")
    assert params["code_challenge"] == [expected]
    assert params["code_challenge_method"] == ["S256"]
    assert stored["verifier"] not in start["authorize_url"]
    def exchange(req):
        assert json.loads(req.content)["code_verifier"] == stored["verifier"]
        return httpx.Response(200, json={"key": "private-router-key"})
    mock_http(monkeypatch, exchange)
    await auth.finish_callback("code", state)
    cfg = runtime_llm.get()
    assert cfg["llm_provider"] == "openrouter" and cfg["openrouter_free_only"]
    assert cfg["embedding_provider"] == "none"
    assert "private-router-key" not in json.dumps(runtime_llm.public_view())
    with pytest.raises(ValueError):
        await auth.finish_callback("code", state)


@pytest.mark.asyncio
async def test_openrouter_free_chat_and_paid_override_block(integration_config, monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.llm.client import LLMClient
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter", openrouter_api_key="private-router-key"))
    calls = []
    def handler(req):
        calls.append(req)
        body = json.loads(req.content)
        assert str(req.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert body["provider"]["max_price"] == {"prompt": 0, "completion": 0}
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok":true}'}}]})
    mock_http(monkeypatch, handler)
    parsed, response = await LLMClient().chat_json(system="JSON", user="test")
    assert parsed["ok"] and response["provider"] == "openrouter"
    with pytest.raises(ValueError):
        await LLMClient().chat(messages=[], model="paid/model")
    assert len(calls) == 1
    with pytest.raises(ValueError):
        runtime_llm.update(LLMSettingsUpdate(openrouter_supervisor_model="paid/model"))


@pytest.mark.asyncio
async def test_openrouter_does_not_require_local_embeddings(integration_config, monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.memory.semantic import SemanticMemory
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter"))
    memory = SemanticMemory()
    monkeypatch.setattr(memory, "_get_collection", lambda: pytest.fail("Disabled embeddings must not open Chroma"))
    assert await memory.retrieve("test") == []
    assert memory.list_all() == []
    assert (await memory.add_lesson(task_id="test", prompt="test", summary="test", approach="test", tools_used=[]))["skipped"]


@pytest.mark.asyncio
async def test_free_model_discovery_filters_paid_and_malformed(integration_config, monkeypatch):
    from orchestrator.openrouter_auth import free_models
    mock_http(monkeypatch, lambda req: httpx.Response(200, json={"data": [
        {"id": "good/model:free", "pricing": {"prompt": "0", "completion": "0"}},
        {"id": "bad/model:free", "pricing": {"prompt": "1", "completion": "0"}},
        {"id": "bad/pricing:free", "pricing": {"prompt": "unknown", "completion": "0"}},
    ]}))
    assert await free_models() == ["good/model:free", "openrouter/free"]


def test_stub_memory_collection_uses_effective_runtime(integration_config):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.memory.semantic import SemanticMemory
    runtime_llm.update(LLMSettingsUpdate(llm_provider="ollama"))
    assert SemanticMemory()._collection_name_for() != "agent_lessons_stub_d8"


@pytest.mark.asyncio
async def test_device_disconnect_during_token_exchange(integration_config, monkeypatch):
    from orchestrator.github_device import start_device, poll_device
    from orchestrator.runtime_mcp import runtime_mcp
    requests = []
    def handler(req):
        requests.append(req)
        if len(requests) == 1:
            return httpx.Response(200, json={"device_code": "private", "user_code": "TEST-CODE"})
        if len(requests) == 2:
            runtime_mcp.disable_connector("github")
            return httpx.Response(200, json={"access_token": "private-token"})
        return httpx.Response(200, json={"login": "test-user"})
    mock_http(monkeypatch, handler)
    device = await start_device("operator")
    ready(integration_config, device["session_id"])
    assert (await poll_device(device["session_id"], "operator"))["status"] == "expired"
    assert "github" not in runtime_mcp._secrets()


@pytest.mark.asyncio
async def test_openrouter_quota_error_does_not_retry_paid(integration_config, monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.llm.client import LLMClient
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter", openrouter_api_key="private"))
    calls = []
    def handler(req):
        calls.append(req)
        return httpx.Response(429, json={"error": {"message": "quota"}})
    mock_http(monkeypatch, handler)
    with pytest.raises(RuntimeError, match="limit reached"):
        await LLMClient().chat(messages=[{"role": "user", "content": "test"}])
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_openrouter_full_graph_without_ollama(integration_config, monkeypatch):
    from orchestrator.runtime_llm import runtime_llm, LLMSettingsUpdate
    from orchestrator.graph.workflow import run_task
    from orchestrator.store import task_store
    from orchestrator.schemas import TaskRecord, TaskStatus
    runtime_llm.update(LLMSettingsUpdate(llm_provider="openrouter", openrouter_api_key="private"))
    urls = []
    def handler(req):
        urls.append(str(req.url))
        assert req.url.host == "openrouter.ai"  # No Ollama/embedding endpoint.
        body = json.loads(req.content)
        system = body["messages"][0]["content"]
        if "Create an execution plan" in system:
            text = json.dumps({"goal": "local test", "subtasks": [{"description": "Answer the question", "specialist": "research"}]})
        elif "strict Reviewer" in system:
            text = '{"passed":true,"score":0.9,"feedback":"ok"}'
        elif "specialist agent" in system:
            text = '{"tool_calls":[],"final_answer":"Fixture answer"}'
        else:
            text = "Fixture final answer"
        if body.get("stream"):
            data = json.dumps({"choices": [{"delta": {"content": text}}]})
            return httpx.Response(200, text=f"data: {data}\n\ndata: [DONE]\n\n", headers={"Content-Type": "text/event-stream"})
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})
    mock_http(monkeypatch, handler)
    task = TaskRecord(prompt="Local OpenRouter graph test", force_hitl=True, execution_mode="work")
    task_store.save(task)
    result = await run_task(task.id, task.prompt, force_hitl=True)
    assert result["deliverable"] == "Fixture final answer"
    assert task_store.get(task.id).status == TaskStatus.completed
    assert urls and all("/chat/completions" in url for url in urls)


def test_global_disable_blocks_native_credentials(integration_config):
    from orchestrator.runtime_mcp import runtime_mcp, ConnectorEnableBody, McpRuntimeUpdate
    from orchestrator.tools.native_github import _creds
    runtime_mcp.enable_connector("github", ConnectorEnableBody(secrets={"GITHUB_TOKEN": "private-token"}))
    assert _creds()[0] == "private-token"
    runtime_mcp.update(McpRuntimeUpdate(enabled=False))
    assert _creds() == ("", "")


@pytest.mark.asyncio
async def test_disabled_mcp_does_not_start_process(integration_config, monkeypatch):
    from orchestrator.tools import mcp_bridge
    monkeypatch.setattr(mcp_bridge, "runtime_mcp", type("Disabled", (), {"get": lambda self: {"enabled": False, "servers": []}})())
    with pytest.raises(RuntimeError, match="disabled"):
        await mcp_bridge._call_mcp_tool("github", "github_whoami", {})
