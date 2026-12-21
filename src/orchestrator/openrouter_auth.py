"""Browser sign-in to OpenRouter with S256 PKCE and one-use server-side state."""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
from urllib.parse import urlencode

import httpx

from orchestrator.config import settings
from orchestrator.runtime_llm import LLMSettingsUpdate, runtime_llm

PREFIX = "orchestrator:openrouter_auth:"


def start_authorize(actor: str) -> dict[str, str]:
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    runtime_llm.client.setex(PREFIX + state, 600, json.dumps({"verifier": verifier, "actor": actor}))
    callback = settings.orchestrator_public_url.rstrip("/") + "/oauth/openrouter/callback"
    return {"authorize_url": "https://openrouter.ai/auth?" + urlencode({
        "callback_url": callback, "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "key_label": "Elio",
    })}


async def finish_callback(code: str, state: str) -> None:
    raw = runtime_llm.client.getdel(PREFIX + state)
    if not raw:
        raise ValueError("Sign-in expired or was already used; connect OpenRouter again")
    session = json.loads(raw)
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post("https://openrouter.ai/api/v1/auth/keys", json={
            "code": code, "code_verifier": session["verifier"], "code_challenge_method": "S256",
        })
        response.raise_for_status()
        key = response.json().get("key")
    if not isinstance(key, str) or not key.strip():
        raise ValueError("OpenRouter did not provide a key; connect again")
    runtime_llm.update(LLMSettingsUpdate(
        llm_provider="openrouter", openrouter_api_key=key,
        openrouter_free_only=True, openrouter_supervisor_model="openrouter/free",
        openrouter_specialist_model="openrouter/free", embedding_provider="none",
    ))


async def free_models() -> list[str]:
    """Public model discovery; free price and model ID must both agree."""
    from decimal import Decimal, InvalidOperation
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get("https://openrouter.ai/api/v1/models")
        response.raise_for_status()
        data = response.json().get("data", [])
    models = {"openrouter/free"}
    for item in data:
        model = item.get("id", "")
        pricing = item.get("pricing") or {}
        try:
            free = Decimal(str(pricing["prompt"])) == 0 and Decimal(str(pricing["completion"])) == 0
        except (KeyError, InvalidOperation):
            continue
        if model.endswith(":free") and free:
            models.add(model)
    return sorted(models)
