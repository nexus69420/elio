"""Give a test run its own empty Postgres database and Redis database, so it never touches Elio's real chats,
settings, tokens or job queue. Both live on the servers Elio already uses and are removed when the run ends.

`start()` must run before anything imports `orchestrator`, whose engine is created on import.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

import redis
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

PREFIX = "elio_test_"
CLAIM = "elio:test-run"  # marks a Redis database as a test run's own; holds the run's process id
_DEFAULTS = {"DATABASE_URL": "postgresql+psycopg://orchestrator:orchestrator@127.0.0.1:5432/orchestrator",
             "REDIS_URL": "redis://127.0.0.1:6379/0"}


def _setting(name: str) -> str:
    return os.environ.get(name) or dotenv_values(".env").get(name) or _DEFAULTS[name]


def _running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


class Isolation:
    def __init__(self) -> None:
        self.problem = ""  # why the servers can't be used; the run is then skipped
        self._server: URL | None = None
        self._database = ""
        self._redis: redis.Redis | None = None
        self.folder = Path(tempfile.mkdtemp(prefix="elio-tests-"))

    def start(self) -> None:
        real_db, real_redis = make_url(_setting("DATABASE_URL")), _setting("REDIS_URL")
        # Until both are ready, point at nothing real: a failure below must not fall back to the user's data.
        os.environ["DATABASE_URL"] = f"sqlite:///{self.folder / 'tests.db'}"
        for name in ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
            os.environ[name] = "redis://127.0.0.1:1/0"
        try:
            if not real_db.get_backend_name().startswith("sqlite"):
                os.environ["DATABASE_URL"] = self._postgres(real_db)
            url = self._claim_redis(real_redis)
            for name in ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
                os.environ[name] = url
        except Exception as exc:  # noqa: BLE001
            self.problem = f"Infra not up (docker compose up -d postgres redis): {exc}"

    def _admin(self, *statements: str) -> None:
        engine = create_engine(self._server, isolation_level="AUTOCOMMIT")
        try:
            with engine.connect() as conn:
                for statement in statements:
                    conn.execute(text(statement))
        finally:
            engine.dispose()

    def _postgres(self, real: URL) -> str:
        self._server = real
        engine = create_engine(real)
        try:
            with engine.connect() as conn:
                names = conn.execute(text("SELECT datname FROM pg_database")).scalars().all()
        finally:
            engine.dispose()
        killed = [n for n in names if re.fullmatch(PREFIX + r"\d+", n) and not _running(int(n[len(PREFIX):]))]
        name = f"{PREFIX}{os.getpid()}"
        self._admin(*(f'DROP DATABASE IF EXISTS "{n}"' for n in killed), f'CREATE DATABASE "{name}"')
        self._database = name
        return real.set(database=name).render_as_string(hide_password=False)

    def _claim_redis(self, real: str) -> str:
        base = re.sub(r"/\d*(?=\?|$)", "", real) if re.search(r"://[^/]+/", real) else real
        base, _, query = base.partition("?")
        for number in range(15, 2, -1):  # Elio uses 0 to 2
            url = f"{base}/{number}" + (f"?{query}" if query else "")
            client = redis.Redis.from_url(url, decode_responses=True)
            owner = client.get(CLAIM) if client.type(CLAIM) == "string" else None
            if owner and owner.isdigit() and not _running(int(owner)):
                client.flushdb()  # left by a test run that was killed
            if client.dbsize() == 0 and client.set(CLAIM, os.getpid(), nx=True):
                self._redis = client
                return url
            client.close()
        raise RuntimeError("no empty Redis database between 3 and 15 for the tests")

    def stop(self) -> None:
        if self._redis is not None:
            self._redis.flushdb()
            self._redis.close()
            self._redis = None
        if self._database:
            self._admin(f'DROP DATABASE IF EXISTS "{self._database}" WITH (FORCE)')
            self._database = ""
        shutil.rmtree(self.folder, ignore_errors=True)
