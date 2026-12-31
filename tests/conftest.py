from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.isolation import Isolation

_isolation = Isolation()
_isolation.start()  # before any test imports orchestrator

os.environ.setdefault("ORCHESTRATOR_STUB_LLM", "1")
os.environ.setdefault("ORCHESTRATOR_AUTO_APPROVE", "1")
os.environ.setdefault("OTEL_ENABLED", "0")
os.environ.setdefault("MCP_ENABLED", "0")
os.environ.setdefault("DATA_DIR", str(Path(__file__).resolve().parent / "_testdata"))
os.environ.setdefault("WORKSPACE_DIR", str(Path(__file__).resolve().parent / "_testdata" / "workspace"))
os.environ["STUDIO_DIR"] = str(_isolation.folder / "studio")  # never the real videos


@pytest.fixture(scope="session", autouse=True)
def _infra_or_skip():
    """Require Postgres + Redis (docker compose up -d postgres redis)."""
    if _isolation.problem:
        pytest.skip(_isolation.problem)


def pytest_unconfigure(config):
    _isolation.stop()


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("ORCHESTRATOR_STUB_LLM", "1")
    monkeypatch.setenv("ORCHESTRATOR_AUTO_APPROVE", "1")
    monkeypatch.setenv("OTEL_ENABLED", "0")
    monkeypatch.setenv("MCP_ENABLED", "0")
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WORKSPACE_DIR", str(tmp_path / "data" / "workspace"))
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "data" / "chroma"))

    from orchestrator import config
    from orchestrator.llm import client as llm_mod
    from orchestrator.memory import semantic as sem_mod
    from orchestrator.memory import working as work_mod
    from orchestrator.hitl import queue as hitl_mod
    from orchestrator import store as store_mod
    from orchestrator.tracing import spans as span_mod
    import orchestrator.graph.nodes as nodes
    import orchestrator.graph.workflow as wf

    config.settings = config.Settings()
    config.settings.ensure_dirs()
    store_mod.task_store = store_mod.TaskStore()
    hitl_mod.approval_queue = hitl_mod.ApprovalQueue()
    work_mod.working_memory = work_mod.WorkingMemory()
    span_mod.trace_store = span_mod.TraceStore()
    sem_mod.semantic_memory = sem_mod.SemanticMemory()
    llm_mod.llm_client = llm_mod.LLMClient()

    nodes.task_store = store_mod.task_store
    nodes.approval_queue = hitl_mod.approval_queue
    nodes.working_memory = work_mod.working_memory
    nodes.semantic_memory = sem_mod.semantic_memory
    nodes.trace_store = span_mod.trace_store
    nodes.llm_client = llm_mod.llm_client
    nodes.settings = config.settings

    wf.task_store = store_mod.task_store
    wf.trace_store = span_mod.trace_store
    wf._graph = None
    yield
