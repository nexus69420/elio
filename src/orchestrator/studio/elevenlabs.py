"""Connect ElevenLabs: the user signs in on ElevenLabs' own page and Elio uses their account and credits.

This is ElevenLabs' hosted MCP server (https://elevenlabs.io/docs/eleven-api/resources/mcp-server) with OAuth 2.1
and PKCE. Elio has no client secret: a small public page (`elevenlabs_client_id`) says which app is asking and which
addresses may receive the sign-in. Tokens stay in Redis and are never returned to the browser or logged.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx
import redis
import redis.asyncio as aredis

from orchestrator import config

REDIS_KEY = "orchestrator:elevenlabs"
STATE_PREFIX = "orchestrator:elevenlabs_state:"
STATE_TTL = 600

MCP_URL = "https://api.elevenlabs.io/v1/mcp"
ISSUER = "https://api.us.elevenlabs.io"
AUTHORIZE_URL = "https://elevenlabs.io/app/oauth/authorize"
TOKEN_URL = f"{ISSUER}/v1/oauth/token"
REVOKE_URL = f"{ISSUER}/v1/oauth/revoke"
# Only what speech needs: nothing for agents, ads, webhooks or workspace members.
SCOPES = "text_to_speech flows user_read"
PREFIX = "el:"  # marks an ElevenLabs voice wherever Elio keeps the name of a voice


class ElevenLabsError(RuntimeError):
    """Safe to show: never holds a token or the provider's raw reply."""


def _r() -> redis.Redis:
    return redis.Redis.from_url(config.settings.redis_url, decode_responses=True)


def _load() -> dict[str, Any]:
    try:
        return json.loads(_r().get(REDIS_KEY) or "{}")
    except ValueError:
        return {}


def redirect_uri() -> str:
    return f"{config.settings.orchestrator_public_url.rstrip('/')}/oauth/elevenlabs/callback"


def connected() -> bool:
    return bool(_load().get("access_token"))


def public_view() -> dict[str, Any]:
    data = _load()
    return {"connected": bool(data.get("access_token")), "connected_at": data.get("connected_at", ""), "subtitles": subtitles_wanted()}


def subtitles_wanted() -> bool:
    """Uploads are only sent while the creator leaves this on. It outlives signing out and in again."""
    return _r().get(f"{REDIS_KEY}:subtitles") != "off"


def set_subtitles(on: bool) -> dict[str, Any]:
    _r().set(f"{REDIS_KEY}:subtitles", "on" if on else "off")
    return public_view()


def start() -> str:
    """The ElevenLabs sign-in address for the browser."""
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    _r().setex(f"{STATE_PREFIX}{state}", STATE_TTL, verifier)
    return f"{AUTHORIZE_URL}?" + urlencode({
        "response_type": "code", "client_id": config.settings.elevenlabs_client_id, "redirect_uri": redirect_uri(),
        "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        "resource": MCP_URL,
    })


async def finish(code: str, state: str, issuer: str = "") -> None:
    verifier = _r().getdel(f"{STATE_PREFIX}{state}")
    if not verifier:
        raise ElevenLabsError("Sign-in expired or did not start here. Try Connect again.")
    if issuer and issuer.rstrip("/") != ISSUER:
        raise ElevenLabsError("The sign-in did not come back from ElevenLabs. Try Connect again.")
    token = await _token({"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(),
                          "code_verifier": verifier})
    token["connected_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _r().set(REDIS_KEY, json.dumps(token))


async def _token(fields: dict[str, str]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(TOKEN_URL, data={"client_id": config.settings.elevenlabs_client_id, "resource": MCP_URL, **fields})
    except httpx.HTTPError:
        raise ElevenLabsError("ElevenLabs could not be reached. Try again.") from None
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code >= 500 or resp.status_code == 429:
        raise ElevenLabsError("ElevenLabs is busy. Try again in a minute.")
    if resp.status_code >= 400 or not body.get("access_token"):
        raise _Refused("ElevenLabs did not accept the sign-in. Connect again.")
    return {"access_token": body["access_token"], "refresh_token": body.get("refresh_token", ""),
            "scope": body.get("scope", ""), "expires_at": time.time() + int(body.get("expires_in") or 3600) - 60}


class _Refused(ElevenLabsError):
    """The sign-in itself is no longer good, as opposed to a passing fault."""


async def access_token() -> str:
    """A token that works now. The API and the worker share it, and a refresh token may only be good once, so
    one of them refreshes while the other waits."""
    data = _load()
    if not data.get("access_token"):
        raise ElevenLabsError("ElevenLabs is not connected.")
    if data["expires_at"] > time.time():
        return data["access_token"]
    client = aredis.Redis.from_url(config.settings.redis_url, decode_responses=True)
    try:
        async with client.lock(f"{REDIS_KEY}:refresh", timeout=45, blocking_timeout=45):
            data = _load()
            if not data.get("access_token"):
                raise ElevenLabsError("ElevenLabs is not connected.")
            if data["expires_at"] > time.time():
                return data["access_token"]
            if not data.get("refresh_token"):
                _r().delete(REDIS_KEY)
                raise ElevenLabsError("ElevenLabs sign-in expired. Connect again.")
            try:
                new = await _token({"grant_type": "refresh_token", "refresh_token": data["refresh_token"]})
            except _Refused:
                _r().delete(REDIS_KEY)
                raise ElevenLabsError("ElevenLabs sign-in expired. Connect again.") from None
            new["refresh_token"] = new["refresh_token"] or data["refresh_token"]
            new["connected_at"] = data.get("connected_at", "")
            # Disconnected while we waited: leave it that way.
            if not _r().set(REDIS_KEY, json.dumps(new), xx=True):
                raise ElevenLabsError("ElevenLabs is not connected.")
            return new["access_token"]
    except redis.exceptions.LockError:
        raise ElevenLabsError("ElevenLabs is busy. Try again in a minute.") from None
    finally:
        await client.aclose()


async def disconnect() -> dict[str, Any]:
    """Forget the sign-in here first, then ask ElevenLabs to end it."""
    data = _load()
    _r().delete(REDIS_KEY, f"{REDIS_KEY}:voices")
    token = data.get("refresh_token") or data.get("access_token")
    if token:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                await client.post(REVOKE_URL, data={"client_id": config.settings.elevenlabs_client_id, "token": token})
        except httpx.HTTPError:
            pass
    return public_view()


async def tools() -> list[dict[str, Any]]:
    """What this connection can do, as ElevenLabs describes it. Costs no credits."""
    async with _session(await access_token()) as session:
        out, cursor = [], None
        while True:
            page = await session.list_tools(cursor=cursor)
            out += [t.model_dump(mode="json", exclude_none=True) for t in page.tools]
            cursor = page.nextCursor
            if not cursor:
                return out


def _session(token: str):
    from contextlib import asynccontextmanager

    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    @asynccontextmanager
    async def opened():
        async with streamablehttp_client(MCP_URL, headers={"Authorization": f"Bearer {token}"}) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session

    return opened()


# ---------------------------------------------------------------- reading lines aloud

LINE_TIMEOUT = 90
BUSY_WAITS = (12, 20, 30)  # free accounts are asked to wait when ElevenLabs is busy; nothing is charged for those
AUDIO_HOSTS = ("elevenlabsusercontent.com", "storage.googleapis.com")


async def _with(work):
    """Run `work(call)` in one connection. Whatever goes wrong comes out as an ElevenLabsError."""
    token = await access_token()
    try:
        async with _session(token) as session:
            async def call(tool: str, /, **args: Any) -> dict[str, Any]:
                result = await session.call_tool(tool, args)
                body = result.structuredContent
                if not isinstance(body, dict):
                    text = "".join(getattr(c, "text", "") for c in result.content)
                    try:
                        body = json.loads(text)
                    except ValueError:
                        body = {"error": text}
                if not isinstance(body, dict):
                    body = {"error": ""}
                if result.isError:
                    body = {"error": str(body.get("error") or "unknown")}
                return body

            return await work(call)
    except ElevenLabsError:
        raise
    except Exception as exc:  # noqa: BLE001 - the client wraps errors in groups
        raise _ours(exc) or ElevenLabsError("ElevenLabs could not be reached.") from None


def _ours(exc: BaseException) -> ElevenLabsError | None:
    if isinstance(exc, ElevenLabsError):
        return exc
    return next((found for e in getattr(exc, "exceptions", ()) if (found := _ours(e))), None)


def clean(text: str) -> str:
    """Square brackets are stage directions to ElevenLabs, so they are not sent."""
    return " ".join(text.replace("[", " ").replace("]", " ").split())


def _kept(voice_id: str, text: str):
    key = hashlib.sha256(json.dumps([config.settings.elevenlabs_model, voice_id, text]).encode()).hexdigest()[:32]
    folder = config.settings.data_dir / "voice-cache"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{key}.mp3", folder / f"{key}.json"


async def read(lines: list[tuple[str, str]], title: str = "") -> list[tuple[Any, list[dict]]]:
    """Read (text, voice id) lines aloud: for each, the sound file and when every word is said.

    A line already read in that voice is reused, so changing one line of a video only pays for that line."""
    lines = [(clean(text), voice_id) for text, voice_id in lines]
    todo = [(t, v) for t, v in dict.fromkeys(lines) if t and not _kept(v, t)[1].exists()]

    async def work(call):
        usage = await call("account_get_usage")
        need, limit, used = sum(len(t) for t, _ in todo), usage.get("character_limit"), usage.get("character_count")
        if isinstance(limit, int) and isinstance(used, int) and usage.get("tier") == "free" and need > limit - used:
            raise ElevenLabsError(f"This needs about {need} ElevenLabs credits and you have {max(limit - used, 0)} left.")
        flow = (await call("creative_create_flow", name=f"Elio: {title or 'voices'}"[:80])).get("flow_id")
        for text, voice_id in todo:  # one at a time: free accounts may not run two together
            await _read_one(call, flow, text, voice_id)

    if todo:
        await _with(work)
    return [(_kept(v, t)[0], json.loads(_kept(v, t)[1].read_text())) if t else (None, []) for t, v in lines]


async def _start(call, tool: str, problem: str, **args: Any) -> dict[str, Any]:
    """Start one paid piece of work. Only one that never started may be asked for again: a second would be paid for too."""
    import asyncio

    for wait in (*BUSY_WAITS, None):
        run = await call(tool, **args)
        error = str(run.get("error") or "")
        if not error:
            break
        if "busy" not in error.lower() or "nothing was charged" not in error.lower():
            raise ElevenLabsError(problem)
        if wait is None:
            raise ElevenLabsError("ElevenLabs is busy right now.")
        await asyncio.sleep(wait)
    if not run.get("session_ids") or not run.get("flow_id"):
        raise ElevenLabsError(problem)
    return run


async def _wait(call, run: dict[str, Any], pick, problem: str, seconds: float) -> dict[str, Any]:
    """What the finished work gave, found by `pick`."""
    import asyncio

    until = time.monotonic() + seconds
    while True:
        state = await call("creative_get_flow_run_status", flow_id=run["flow_id"], session_ids=run["session_ids"])
        if state.get("has_failures"):
            raise ElevenLabsError(problem)
        if state.get("all_completed") and (found := pick(state)) is not None:
            return found
        if time.monotonic() > until:
            raise ElevenLabsError("ElevenLabs took too long to answer.")
        await asyncio.sleep(1.2)


async def _read_one(call, flow: str | None, text: str, voice_id: str) -> None:
    problem = "ElevenLabs could not read a line in this voice."
    run = await _start(call, "creative_generate_speech", problem, prompt=text, voice_id=voice_id, generations_count=1,
                       model_id=config.settings.elevenlabs_model, **({"flow_id": flow} if flow else {}))
    media = await _wait(call, run, lambda s: next((m for m in s.get("media") or [] if m.get("kind") == "audio" and m.get("url")), None),
                        problem, LINE_TIMEOUT)
    sound, words = _kept(voice_id, text)
    part = sound.with_suffix(f".{secrets.token_hex(4)}.part")
    part.write_bytes(await _fetch(media["url"]))
    part.replace(sound)
    words.write_text(json.dumps(_times(media.get("words")), ensure_ascii=False))


def _times(words: list[dict] | None) -> list[dict]:
    return [{"text": w["text"], "start": float(w["start"]), "end": float(w["end"])} for w in words or [] if (w.get("text") or "").strip()]


# ---------------------------------------------------------------- listening

SCRIBE = "eleven_scribe_v1"
# Measured on a free account in December 2026: a 56 s recording took 782 credits, though the estimate said 63.
SCRIBE_CREDITS_PER_SECOND = 14
# Scribe names languages with three letters; the rest of Elio uses two.
_LANGUAGES = {"hin": "hi", "eng": "en", "mar": "mr", "ben": "bn", "tam": "ta", "tel": "te", "guj": "gu", "kan": "kn", "mal": "ml",
              "pan": "pa", "urd": "ur", "spa": "es", "fra": "fr", "deu": "de", "por": "pt", "ita": "it", "jpn": "ja", "kor": "ko",
              "zho": "zh", "cmn": "zh", "ara": "ar", "rus": "ru", "ind": "id", "nld": "nl", "tur": "tr", "pol": "pl"}


async def listen(sound: bytes, mime: str = "audio/mpeg", seconds: float = 0) -> tuple[list[dict], str]:
    """Every word of a recording with its time, and the language. The same recording is only ever sent once."""
    import asyncio

    problem = "ElevenLabs could not write down this recording."
    kept = _kept(SCRIBE, hashlib.sha256(sound).hexdigest())[1]
    if kept.exists():
        got = json.loads(kept.read_text())
        return got["words"], got["language"]

    async def work(call):
        async def must(tool: str, **args: Any) -> dict[str, Any]:
            got = await call(tool, **args)
            if got.get("error"):
                raise ElevenLabsError(problem)
            return got

        flow = (await must("creative_create_flow", name="Elio: subtitles"))["flow_id"]
        slot = await must("creative_create_asset_upload", name="Elio recording", mime_type=mime, file_size=len(sound))
        _check_address(slot["upload_url"])
        async with httpx.AsyncClient(timeout=300) as client:
            if (await client.put(slot["upload_url"], content=sound, headers={"Content-Type": mime})).status_code >= 300:
                raise ElevenLabsError("The recording could not be sent to ElevenLabs.")
        until = time.monotonic() + 120
        while (asset := await must("creative_finalize_asset_upload", asset_id=slot["asset_id"], flow_id=flow)).get("status") == "processing":
            if time.monotonic() > until:
                raise ElevenLabsError("ElevenLabs took too long to answer.")
            await asyncio.sleep(2)
        args = {"model_id": SCRIBE, "flow_id": flow, "connect_from": [asset["node_id"]]}
        price = ((await must("creative_transcribe_audio", estimate_only=True, **args)).get("estimate") or {}).get("credits") or 0
        price = max(price, seconds * SCRIBE_CREDITS_PER_SECOND)
        usage = await call("account_get_usage")
        if usage.get("tier") == "free" and price > (left := max(usage.get("character_limit", 0) - usage.get("character_count", 0), 0)):
            raise ElevenLabsError(f"This needs about {price:.0f} ElevenLabs credits and you have {left} left.")
        run = await _start(call, "creative_transcribe_audio", problem, **args)
        got = await _wait(call, run, lambda s: next(iter(s.get("transcripts") or []), None), problem, 120 + seconds)
        words = got.get("words")
        if got.get("words_truncated") or (words is None and got.get("words_download_url")):
            words = json.loads(await _fetch(got["words_download_url"]))["words"]
        return {"words": _times(words), "language": _LANGUAGES.get(got.get("language_code") or "", got.get("language_code") or ""), "credits": price}

    got = await _with(work)
    kept.write_text(json.dumps(got, ensure_ascii=False))
    return got["words"], got["language"]


def _check_address(url: str) -> None:
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme != "https" or not any(parts.hostname == h or (parts.hostname or "").endswith(f".{h}") for h in AUDIO_HOSTS):
        raise ElevenLabsError("ElevenLabs gave an unexpected address for a file.")


async def _fetch(url: str) -> bytes:
    _check_address(url)
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url)
    if resp.status_code != 200 or not resp.content:
        raise ElevenLabsError("The ElevenLabs recording could not be downloaded.")
    return resp.content


async def voices() -> list[dict[str, str]]:
    """The creator's own voices, then the standard ones and some Indian ones. Free, and kept for an hour."""
    key = f"{REDIS_KEY}:voices"
    if kept := _r().get(key):
        return json.loads(kept)

    async def work(call):
        mine = (await call("voices_list_mine", limit=50)).get("voices") or []
        found = [("Your voices", v) for v in mine if not v.get("needs_verification")]
        for group, args in (("English", {"languages": ["en"], "page_size": 21}),
                            ("Indian English", {"languages": ["en"], "accent": "indian", "page_size": 15}),
                            ("Hindi", {"languages": ["hi"], "page_size": 20})):
            found += [(group, v) for v in (await call("creative_list_voices", **args)).get("voices") or []]
        return found

    out = {}
    for group, v in await _with(work):
        out.setdefault(v["voice_id"], {"id": f"{PREFIX}{v['voice_id']}", "name": v.get("name") or "Voice", "group": group,
                                       "preview": v.get("preview_url") or ""})
    if out:
        _r().setex(key, 3600, json.dumps(list(out.values())))
    return list(out.values())


async def preview(voice: str) -> bytes:
    """ElevenLabs' own sample of a voice, which costs nothing."""
    url = next((v["preview"] for v in await voices() if v["id"] == voice), "")
    if not url:  # one of ours that is not in the list: a short line, made once and then kept
        sound, _ = (await read([("Hi, this is how I sound.", voice.removeprefix(PREFIX))], "voice sample"))[0]
        return sound.read_bytes()
    return await _fetch(url)
