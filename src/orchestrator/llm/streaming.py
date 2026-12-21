"""Consume provider streams and publish only the final answer's text deltas."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import httpx

from orchestrator.activity import activity_store
from orchestrator.llm.errors import ModelResponseError


async def consume_stream(
    client: httpx.AsyncClient, url: str, *, body: dict, headers: dict,
    model: str, task_id: str | None, protocol: str = "openai",
) -> dict[str, Any]:
    text = ""
    usage: dict[str, Any] = {}
    last_publish = 0.0
    completed = False
    activity_store.update(task_id, label="Writing", answer="", streaming=True)
    try:
        # A total deadline also bounds providers sending keep-alive comments forever.
        async with asyncio.timeout(180):
            async with client.stream("POST", url, headers=headers, json=body) as response:
                if response.status_code in {401, 402, 429}:
                    raise RuntimeError({401: "Model sign-in is invalid; reconnect in Settings",
                        402: "Model account or key budget is unavailable",
                        429: "Model request limit reached; wait before retrying"}[response.status_code])
                response.raise_for_status()
                pending: list[str] = []

                async def frames():
                    async for line in response.aiter_lines():
                        if protocol == "ollama":
                            if line.strip():
                                yield json.loads(line)
                        elif line.startswith("data:"):
                            pending.append(line[5:].lstrip())
                        elif not line and pending:
                            payload = "\n".join(pending)
                            pending.clear()
                            yield {"_done": True} if payload == "[DONE]" else json.loads(payload)
                    if pending:
                        payload = "\n".join(pending)
                        yield {"_done": True} if payload == "[DONE]" else json.loads(payload)

                async for event in frames():
                    if event.get("error"):
                        code = str((event["error"] if isinstance(event["error"], dict) else {}).get("code", ""))
                        if code in {"401", "402", "429"}:
                            raise RuntimeError("The model account or request limit is unavailable. Check Settings or wait before retrying.")
                        raise ModelResponseError("The model stream failed; retry the reply")
                    if event.get("_done"):
                        completed = True
                        break
                    model = event.get("model") or model
                    if protocol == "ollama":
                        delta = (event.get("message") or {}).get("content") or ""
                        if event.get("done"):
                            completed = True
                            usage = {"prompt_tokens": event.get("prompt_eval_count", 0),
                                     "completion_tokens": event.get("eval_count", 0)}
                    elif protocol == "anthropic":
                        delta = ""
                        kind = event.get("type")
                        if kind == "message_start":
                            usage["prompt_tokens"] = (event.get("message", {}).get("usage") or {}).get("input_tokens", 0)
                        elif kind == "content_block_delta" and event.get("delta", {}).get("type") == "text_delta":
                            delta = event["delta"].get("text", "")
                        elif kind == "message_delta":
                            usage["completion_tokens"] = (event.get("usage") or {}).get("output_tokens", 0)
                            if event.get("delta", {}).get("stop_reason") == "max_tokens":
                                raise RuntimeError("The reply reached the model's output limit before completion")
                        elif kind == "message_stop":
                            completed = True
                    else:
                        choices = event.get("choices") or []
                        choice = choices[0] if choices else {}
                        delta = (choice.get("delta") or {}).get("content") or ""
                        if choice.get("finish_reason") == "error":
                            raise RuntimeError("The model stream failed; retry the reply")
                        if choice.get("finish_reason") == "length":
                            raise RuntimeError("The reply reached the model's output limit before completion")
                        if event.get("usage"):
                            usage = event["usage"]
                    if isinstance(delta, str) and delta:
                        text += delta
                        if time.monotonic() - last_publish >= 0.04:
                            activity_store.update(task_id, answer=text)
                            last_publish = time.monotonic()
                if not completed:
                    raise ModelResponseError("The model stream ended before completion; retry the reply")
        if not text.strip():
            raise ModelResponseError("The model returned an empty reply; retry with another model")
        return {"content": text, "model": model,
                "input_tokens": int(usage.get("prompt_tokens") or 0),
                "output_tokens": int(usage.get("completion_tokens") or 0),
                "raw": {"usage": usage}}
    except json.JSONDecodeError as exc:
        raise ModelResponseError("The model sent an unreadable stream. Try another model.") from exc
    finally:
        activity_store.update(task_id, answer=text, streaming=False)
