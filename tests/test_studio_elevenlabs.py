from __future__ import annotations

import asyncio
import json
import time
import uuid
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from orchestrator.studio import elevenlabs as el

pytestmark = pytest.mark.usefixtures("keys")
Client = httpx.AsyncClient


@pytest.fixture
def keys(monkeypatch):
    tag = uuid.uuid4().hex[:8]
    monkeypatch.setattr(el, "REDIS_KEY", f"test:elevenlabs:{tag}")
    monkeypatch.setattr(el, "STATE_PREFIX", f"test:elevenlabs_state:{tag}:")
    yield
    el._r().delete(el.REDIS_KEY, f"{el.REDIS_KEY}:subtitles", *el._r().scan_iter(f"{el.STATE_PREFIX}*"))


@pytest.fixture
def server(monkeypatch):
    """Stands in for ElevenLabs and keeps what it was sent."""
    seen: list[tuple[str, dict]] = []
    reply = {"status": 200, "body": {"access_token": "tok-new", "refresh_token": "ref-new", "expires_in": 3600}}

    async def handle(req: httpx.Request) -> httpx.Response:
        seen.append((str(req.url), {k: v[0] for k, v in parse_qs(req.content.decode()).items()}))
        await asyncio.sleep(0.05)
        return httpx.Response(reply["status"], json=reply["body"])

    monkeypatch.setattr(el.httpx, "AsyncClient", lambda **kw: Client(transport=httpx.MockTransport(handle), **kw))
    return seen, reply


def _save(**over):
    el._r().set(el.REDIS_KEY, json.dumps({"access_token": "tok-old", "refresh_token": "ref-old", "expires_at": time.time() - 5, **over}))


def _start():
    return {k: v[0] for k, v in parse_qs(urlsplit(el.start()).query).items()}


async def test_sign_in_proves_it_started_here(server):
    seen, _ = server
    q = _start()
    assert q["code_challenge_method"] == "S256" and q["client_id"].startswith("https://")
    await el.finish("the-code", q["state"], el.ISSUER)
    url, sent = seen[0]
    assert url == el.TOKEN_URL and sent["code"] == "the-code" and sent["redirect_uri"] == q["redirect_uri"]
    digest = el.hashlib.sha256(sent["code_verifier"].encode()).digest()
    assert el.base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == q["code_challenge"]
    assert el.public_view()["connected"] and "tok-new" not in json.dumps(el.public_view())
    with pytest.raises(el.ElevenLabsError):  # the same link cannot be used twice
        await el.finish("the-code", q["state"])


async def test_unknown_state_or_wrong_sender_is_refused(server):
    for state, issuer in (("made-up", ""), (_start()["state"], "https://evil.example")):
        with pytest.raises(el.ElevenLabsError):
            await el.finish("c", state, issuer)
    assert not server[0] and not el.connected()


async def test_two_at_once_refresh_only_once(server):
    _save()
    assert await asyncio.gather(*(el.access_token() for _ in range(4))) == ["tok-new"] * 4
    assert len(server[0]) == 1 and server[0][0][1]["refresh_token"] == "ref-old"


async def test_a_busy_server_keeps_the_sign_in_and_a_refusal_ends_it(server):
    _, reply = server
    _save()
    reply["status"] = 503
    with pytest.raises(el.ElevenLabsError):
        await el.access_token()
    assert el.connected()
    reply.update(status=400, body={"error": "invalid_grant", "secret": "ref-old"})
    with pytest.raises(el.ElevenLabsError) as err:
        await el.access_token()
    assert not el.connected() and "ref-old" not in str(err.value)


async def test_disconnect_forgets_and_revokes(server):
    _save()
    assert (await el.disconnect())["connected"] is False
    assert server[0][0][0] == el.REVOKE_URL


# ---------------------------------------------------------------- reading aloud

def _tone(seconds: float) -> bytes:
    import subprocess

    return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=300:d={seconds}", "-f", "mp3", "-"],
                          check=True, capture_output=True).stdout


@pytest.fixture
def studio(monkeypatch):
    """ElevenLabs' tools, without ElevenLabs: every line takes 1 second and words are spread evenly."""
    made: list[tuple[str, str]] = []
    state = {"left": 10_000, "busy": 0, "fail": False}
    sound = _tone(1.0)

    async def call(tool, /, **a):
        if tool == "account_get_usage":
            return {"tier": "free", "character_limit": 10_000, "character_count": 10_000 - state["left"]}
        if tool == "creative_create_flow":
            return {"flow_id": "f"}
        if tool == "creative_generate_speech":
            if state["busy"]:
                state["busy"] -= 1
                return {"error": "Free generations are busy right now. Nothing was charged."}
            if state["fail"]:
                return {"error": "secret detail"}
            assert a["generations_count"] == 1
            made.append((a["voice_id"], a["prompt"]))
            return {"flow_id": "f", "session_ids": [str(len(made) - 1)]}
        words = made[int(a["session_ids"][0])][1].split()
        return {"all_completed": True, "media": [{"kind": "audio", "url": "https://elevenlabsusercontent.com/a.mp3", "words": [
            {"text": w, "start": k / len(words), "end": (k + 0.8) / len(words)} for k, w in enumerate(words)]}]}

    async def connection(work):
        await el.access_token()
        return await work(call)

    async def fetch(url):
        return sound

    monkeypatch.setattr(el, "_with", connection)
    monkeypatch.setattr(el, "_fetch", fetch)
    monkeypatch.setattr(el, "BUSY_WAITS", (0, 0, 0))
    _save(expires_at=time.time() + 999)
    return made, state


def _board():
    from orchestrator.studio.schemas import Scene, Storyboard

    return Storyboard(title="t", scenes=[Scene(headline="a", voiceover="Hello there [whispers] friend", speaker=0),
                                         Scene(headline="b", voiceover="Not you again", speaker=1)])


async def test_each_character_reads_with_exact_times_and_lines_are_paid_for_once(studio, tmp_path):
    from orchestrator.studio import cast, voice

    made, state = studio
    state["busy"] = 1  # asked again after the wait, and still only made once
    who = [cast.Member(character="dabbu"), cast.Member(character="kiki", voice="el:mine")]
    provider, timings, total, note = voice.read_aloud(_board(), tmp_path, members=who, engine="elevenlabs", pad=0.25, shortest=0.6)
    assert (provider, note) == ("elevenlabs", "")
    assert [m[0] for m in made] == [cast._ELEVEN["dabbu"][0], "mine"] and "[" not in made[0][1]
    assert timings[1].start == timings[0].duration and total == pytest.approx(voice._wav_seconds(tmp_path / "audio/voice.wav"), abs=0.01)
    word, start, end = timings[1].words[1]
    assert word == "you" and start == pytest.approx(timings[1].start + 0.1 + 1 / 3 / voice.ELEVEN_PACE, abs=0.002) and end > start

    board = _board()
    board.scenes[1].voiceover = "Oh no"
    voice.read_aloud(board, tmp_path, members=who, engine="elevenlabs")
    assert [m[1] for m in made][2:] == ["Oh no"]


async def test_when_it_cannot_read_the_whole_video_uses_the_mac(studio, tmp_path, monkeypatch):
    from orchestrator.studio import voice

    made, state = studio
    calls = []
    monkeypatch.setattr(voice, "resolve_provider", lambda: "say")
    monkeypatch.setattr(voice, "synthesize", lambda *a, **k: calls.append(k) or ("say", [], 1.0))
    state["left"] = 5
    provider, *_, note = voice.read_aloud(_board(), tmp_path, engine="elevenlabs")
    assert provider == "say" and len(calls) == 1 and "5 left" in note and not made
    state.update(left=10_000, fail=True)
    assert "secret" not in voice.read_aloud(_board(), tmp_path, engine="elevenlabs")[3]
    monkeypatch.setattr(voice, "resolve_provider", lambda: "none")
    with pytest.raises(el.ElevenLabsError):
        voice.read_aloud(_board(), tmp_path, engine="elevenlabs")


def test_only_new_videos_use_it_and_only_when_connected(monkeypatch):
    from orchestrator import config
    from orchestrator.studio import voice

    monkeypatch.setattr(config.settings, "studio_voice", "auto")
    assert voice.engine() != "elevenlabs"
    _save(expires_at=time.time() + 999)
    assert voice.engine() == "elevenlabs" and voice.resolve_provider() != "elevenlabs"
    monkeypatch.setattr(config.settings, "studio_voice", "none")
    assert voice.engine() == "none"


def test_words_split_differently_keep_their_order():
    from orchestrator.studio.voice import _match

    got = _match("It took 30 hours, really".split(), [{"text": w, "start": k, "end": k + 0.5} for k, w in enumerate("It took thirty whole hours, really".split())], 0, 6)
    assert [w for w, *_ in got] == "It took 30 hours, really".split()
    assert got[2][1:] == (2, 3.5) and all(a[2] <= b[1] for a, b in zip(got, got[1:]))


async def test_sounds_only_come_from_elevenlabs():
    for url in ("http://elevenlabsusercontent.com/a", "https://evil.example/a", "https://xelevenlabsusercontent.com/a"):
        with pytest.raises(el.ElevenLabsError):
            await el._fetch(url)


# ---------------------------------------------------------------- subtitles

@pytest.fixture
def scribe(monkeypatch):
    calls: list[str] = []
    state = {"price": 5, "fail": False}
    word = {"text": " नमस्ते ", "start": 0.2, "end": 0.6}

    async def call(tool, /, **a):
        calls.append(tool + (":estimate" if a.get("estimate_only") else ""))
        return {"creative_create_flow": {"flow_id": "f"}, "account_get_usage": {"tier": "free", "character_limit": 100, "character_count": 90},
                "creative_create_asset_upload": {"asset_id": "a", "upload_url": "https://storage.googleapis.com/x"},
                "creative_finalize_asset_upload": {"status": "ready", "node_id": "n"},
                "creative_transcribe_audio": {"estimate": {"credits": state["price"]}} if a.get("estimate_only") else {"flow_id": "f", "session_ids": ["s"]},
                "creative_get_flow_run_status": {"has_failures": True} if state["fail"] else {"all_completed": True, "transcripts": [
                    {"language_code": "hin", "words": [word], "words_truncated": True, "words_download_url": "https://storage.googleapis.com/w"}]},
                }[tool]

    async def connection(work):
        return await work(call)

    async def fetch(url):
        return json.dumps({"words": [word, {"text": "दोस्त", "start": 0.5, "end": 0.9}]}).encode()

    monkeypatch.setattr(el, "_with", connection)
    monkeypatch.setattr(el, "_fetch", fetch)
    monkeypatch.setattr(el.httpx, "AsyncClient", lambda **kw: Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)), **kw))
    from orchestrator.studio import transcribe as T

    monkeypatch.setattr(T, "sound_only", lambda path: uuid.uuid4().bytes)
    monkeypatch.setattr(T, "transcribe", lambda path, language="": ([T.Word(text="mac", start=0, end=1)], "en"))
    return calls, state


def test_uploads_are_written_down_in_full_with_words_in_order(scribe):
    from orchestrator.studio.transcribe import write_down

    _save(expires_at=time.time() + 999)
    words, language, note = write_down("x.mp4")
    assert [w.text for w in words] == ["नमस्ते", "दोस्त"] and (language, note) == ("hi", "")
    assert words[1].start >= words[0].end


def test_nothing_is_sent_when_switched_off_or_not_connected(scribe):
    from orchestrator.studio.transcribe import write_down

    assert write_down("x.mp4")[0][0].text == "mac"
    _save(expires_at=time.time() + 999)
    assert el.set_subtitles(False)["subtitles"] is False
    assert write_down("x.mp4")[2] == "" and not scribe[0]


def test_the_mac_takes_over_when_it_fails_or_costs_too_much(scribe):
    from orchestrator.studio.transcribe import write_down

    calls, state = scribe
    _save(expires_at=time.time() + 999)
    state["price"] = 50
    words, _, note = write_down("x.mp4")
    assert words[0].text == "mac" and "10 left" in note and "creative_transcribe_audio" not in calls
    state.update(price=5, fail=True)
    assert "on this computer instead" in write_down("x.mp4")[2]


def test_hinglish_in_english_letters_stays_with_the_mac(scribe):
    from orchestrator.studio.transcribe import write_down

    _save(expires_at=time.time() + 999)
    words, _, note = write_down("x.mp4", "en")
    assert words[0].text == "mac" and "English letters" in note


def test_the_real_cost_counts_and_not_the_low_estimate(scribe):
    from orchestrator.studio.transcribe import write_down

    _save(expires_at=time.time() + 999)
    assert "about 840 ElevenLabs credits" in write_down("x.mp4", seconds=60)[2]
    assert "creative_transcribe_audio" not in scribe[0]
