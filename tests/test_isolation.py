"""Tests must never run against the database or Redis that Elio itself uses."""
from __future__ import annotations

import redis

from tests import isolation


def test_the_app_under_test_uses_the_runs_own_stores():
    from orchestrator import config
    from orchestrator.db import engine
    from orchestrator.worker import celery_app

    s = config.settings
    name = engine.url.database
    assert engine.url.get_backend_name() == "sqlite" or name.startswith(isolation.PREFIX)
    assert s.redis_url == s.celery_broker_url == s.celery_result_backend == celery_app.conf.broker_url
    assert redis.Redis.from_url(s.redis_url).connection_pool.connection_kwargs["db"] >= 3


def test_a_missing_server_skips_instead_of_using_real_data(monkeypatch):
    for name in ("DATABASE_URL", "REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
        monkeypatch.setenv(name, "sqlite://" if name == "DATABASE_URL" else "redis://127.0.0.1:1/0")
    run = isolation.Isolation()
    run.start()
    try:
        assert "Infra not up" in run.problem
        assert isolation.os.environ["REDIS_URL"].endswith(":1/0")
    finally:
        run.stop()
