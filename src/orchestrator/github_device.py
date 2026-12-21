"""GitHub device authorization. Device codes and access tokens stay server-side."""
from __future__ import annotations

import json
import secrets
import time
from typing import Any

import httpx

from orchestrator.github_oauth import get_oauth_app
from orchestrator.runtime_mcp import ConnectorEnableBody, runtime_mcp

PREFIX = "orchestrator:github_device:"
GENERATION = "orchestrator:github_device_generation"


def device_status() -> dict[str, Any]:
    return {"configured": bool(get_oauth_app()["client_id"])}


def _generation() -> int:
    return int(runtime_mcp.client.get(GENERATION) or 0)


async def start_device(actor: str) -> dict[str, Any]:
    client_id = get_oauth_app()["client_id"]
    if not client_id:
        raise ValueError("GitHub sign-in is not configured on this installation")
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            "https://github.com/login/device/code",
            headers={"Accept": "application/json"},
            data={"client_id": client_id, "scope": "repo read:user"},
        )
        response.raise_for_status()
        data = response.json()
    if not data.get("device_code") or not data.get("user_code"):
        raise ValueError("GitHub device sign-in is unavailable; check the app's device-flow configuration")
    # Only link to GitHub's documented verification page.
    expires = max(1, min(int(data.get("expires_in", 900)), 900))
    interval = max(5, int(data.get("interval", 5)))
    session_id = secrets.token_urlsafe(32)
    runtime_mcp.client.setex(PREFIX + session_id, expires, json.dumps({
        "device_code": data["device_code"], "client_id": client_id,
        "actor": actor, "generation": _generation(), "interval": interval,
        "next_poll": time.time() + interval,
    }))
    return {
        "session_id": session_id, "user_code": data["user_code"],
        "verification_uri": "https://github.com/login/device",
        "expires_in": expires, "interval": interval,
    }


def _session(session_id: str, actor: str) -> dict[str, Any] | None:
    raw = runtime_mcp.client.get(PREFIX + session_id)
    if not raw:
        return None
    session = json.loads(raw)
    if session["actor"] != actor:
        raise PermissionError("Sign-in session belongs to another actor")
    if session["generation"] != _generation():
        runtime_mcp.client.delete(PREFIX + session_id)
        return None
    return session


def cancel_device(session_id: str, actor: str) -> None:
    if _session(session_id, actor):
        runtime_mcp.client.delete(PREFIX + session_id)


async def poll_device(session_id: str, actor: str) -> dict[str, Any]:
    session = _session(session_id, actor)
    if not session:
        return {"status": "expired"}
    lock = PREFIX + session_id + ":lock"
    if not runtime_mcp.client.set(lock, "1", nx=True, ex=120):
        return {"status": "pending", "interval": session["interval"]}
    try:
        if time.time() < session["next_poll"]:
            return {"status": "pending", "interval": session["interval"]}
        session["next_poll"] = time.time() + session["interval"]
        if not runtime_mcp.client.set(PREFIX + session_id, json.dumps(session), keepttl=True, xx=True):
            return {"status": "expired"}
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={"client_id": session["client_id"], "device_code": session["device_code"],
                      "grant_type": "urn:ietf:params:oauth:grant-type:device_code"},
            )
            response.raise_for_status()
            data = response.json()
            error = data.get("error")
            if error in {"authorization_pending", "slow_down"}:
                if error == "slow_down":
                    session["interval"] = max(session["interval"] + 5, int(data.get("interval", 0)))
                    session["next_poll"] = time.time() + session["interval"]
                    if runtime_mcp.client.exists(PREFIX + session_id):
                        runtime_mcp.client.set(PREFIX + session_id, json.dumps(session), keepttl=True, xx=True)
                return {"status": "pending", "interval": session["interval"]}
            if error or not data.get("access_token"):
                runtime_mcp.client.delete(PREFIX + session_id)
                return {"status": "denied" if error == "access_denied" else "expired"}
            token = data["access_token"]
            identity = await client.get("https://api.github.com/user", headers={
                "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            })
            identity.raise_for_status()
            login = identity.json()["login"]
        # Cancellation/disconnect during network I/O must not reconnect the account.
        if not _session(session_id, actor):
            return {"status": "expired"}
        runtime_mcp.enable_connector("github", ConnectorEnableBody(
            secrets={"GITHUB_TOKEN": token}, config={"GITHUB_DEFAULT_OWNER": login},
        ))
        runtime_mcp.client.delete(PREFIX + session_id)
        return {"status": "connected", "login": login}
    finally:
        runtime_mcp.client.delete(lock)
