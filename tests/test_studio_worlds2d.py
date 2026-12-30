"""The 2D worlds and presenters: planning, languages, escaping and repeatable drawing. Nothing is rendered here."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from orchestrator.studio import worlds2d
from orchestrator.studio.acting import Beat, parse_script

SCRIPTS = {
    "english": "Why do you always wake up tired? I slept 9 hours and it was awful. Then I bought water, a lamp, and a book. Follow for more!",
    "hinglish": "Kya tum bhi raat ko phone dekhte ho? Mera dost office se bhaag gaya. Usne sirf 500 rupaye bachaye. Follow karo.",
    "hindi": "क्या आप भी रोज़ रात को फ़ोन देखते हैं? एक गाँव में एक किसान रहता था। वह 3 घंटे काम करता था। फॉलो करो।",
}


def beats_of(text: str) -> tuple[list[Beat], float]:
    t, out = 0.1, []
    rows = parse_script(text)
    for n, (speaker, name, sentence) in enumerate(rows):
        words = []
        for word in sentence.split():
            words.append((word, t, t + 0.26))
            t += 0.3
        items = [i.strip() for i in sentence.split(",")] if sentence.count(",") > 1 else []
        out.append(Beat(words[0][1], words[-1][2], words, speaker=speaker, name=name, items=items,
                        kind="hook" if n == 0 else "cta" if n == len(rows) - 1 else "point"))
        t += 0.2
    return out, t + 0.3


def check_plan(data: dict, total: float) -> None:
    shots, caps = data["shots"], data["caps"]
    assert shots[0]["a"] == 0 and shots[-1]["b"] == pytest.approx(total, abs=0.01)
    assert all(one["b"] == two["a"] for one, two in zip(shots, shots[1:]))
    assert max(s["b"] - s["a"] for s in shots) < 4.5
    assert [i for c in caps for i in c["i"]] == list(range(len(data["words"])))
    assert all(1 <= len(c["i"]) <= 5 and c["b"] > c["a"] for c in caps)


def test_six_worlds_describe_themselves():
    assert list(worlds2d.WORLDS) == ["studio-host", "news-host", "kitchen-table", "gaming-den", "living-room", "library", "street-corner", "park-bench", "creature-host", "paper-theatre", "stick-fable", "pocket-arcade"]
    for world in worlds2d.WORLDS.values():
        assert {"name", "tagline", "description", "sample_prompt", "bg", "accent", "speakers", "group"} <= set(world)
        assert world["group"] in ("host", "story")
        assert 45 <= len(world["sample_prompt"].split()) <= 90
        assert all((worlds2d.JS_DIR / name).is_file() for name in world["js"])


@pytest.mark.parametrize("world", list(worlds2d.WORLDS))
def test_every_sample_script_plans_one_sentence_per_beat(world):
    beats, total = beats_of(worlds2d.WORLDS[world]["sample_prompt"])
    check_plan(worlds2d.plan(beats, total), total)


@pytest.mark.parametrize("text", SCRIPTS.values(), ids=SCRIPTS)
def test_languages(text):
    beats, total = beats_of(text)
    data = worlds2d.plan(beats, total)
    check_plan(data, total)
    assert any(s["show"] == "stat" for s in data["shots"])
    assert data["icons"]
    for world in worlds2d.WORLDS:
        page = worlds2d.build(world, beats, total)
        assert 'id="w2"' in page.body and page.script and page.fonts


@pytest.mark.parametrize("text, expected", [
    ("people always win", [[0, 1, 2]]),  # two groups become one
    ("wonderful people always win", [[0], [1, 2, 3]]),  # the last word joins its neighbour, not the group before
])
def test_a_short_last_caption_joins_the_one_before(text, expected):
    words = [(w, i * 0.3, i * 0.3 + 0.25) for i, w in enumerate(text.split())]
    assert worlds2d._captions(words, 0) == expected


def test_hindi_words_are_not_mistaken_for_others():
    assert not worlds2d._BAD.search("रोज़ हिम्मत करो")
    assert worlds2d._BAD.search("हार मत मानो")


def test_script_text_cannot_leave_its_place():
    beats, total = beats_of("Look </script><img src=x onerror=alert(1)> & done. Bye now friends.")
    beats[0].image, beats[0].image_kind = 'a"onload="x.jpg', "image"
    for page in [worlds2d.build(w, beats, total) for w in worlds2d.WORLDS] + [worlds2d.presenter("dev", beats[0].words, total)]:
        assert "</script" not in page.script.lower() and "onerror=alert(1)>" not in page.script
        assert '"onload="' not in page.body


def test_options():
    beats, total = beats_of(SCRIPTS["english"])
    beats[1].image, beats[1].image_kind = "me.mp4", "video"
    page = worlds2d.build("studio-host", beats, total, accent="red;}", captions=False)
    assert "red;}" not in page.script and '"captions":false' in page.script
    assert "<video" in page.body and "muted" in page.body
    assert '"accent":"#12ab34"' in worlds2d.build("studio-host", beats, total, accent="#12ab34").script


def test_drawing_depends_only_on_the_time():
    for file in worlds2d.JS_DIR.glob("*.js"):
        if file.name == "portrait.js":  # the character picker, never rendered
            continue
        assert not re.search(r"Math\.random|Date\b|performance\.|setInterval|setTimeout|requestAnimationFrame|fetch\(|https?://(?!www\.w3\.org)", file.read_text()), file.name


def test_presenters():
    beats, total = beats_of(SCRIPTS["english"])
    words = [w for b in beats for w in b.words]
    assert len(set(worlds2d.PRESENTERS)) == 4
    for who in worlds2d.PRESENTERS:
        room, keyed = worlds2d.presenter(who, words, total), worlds2d.presenter(who, words, total, screen="#00ff00")
        assert "background: #00ff00" in keyed.css and "#00ff00" not in room.css
        # only the switch differs, so the person moves the same in both
        assert room.script.replace('"screen":false', '"screen":true') == keyed.script
        cx, cy, height = worlds2d.presenter_face(who)
        assert 0 < cx < 1 and height / 2 < cy < 1 - height / 2
    assert worlds2d.presenter("mei", [], 2.0).script
    with pytest.raises(ValueError):
        worlds2d.presenter("nobody", words, total)
    with pytest.raises(ValueError):
        worlds2d.presenter("mei", words, total, screen="green")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_scripts_parse(tmp_path):
    beats, total = beats_of(SCRIPTS["hindi"])
    pages = {w: worlds2d.build(w, beats, total) for w in worlds2d.WORLDS} | {"presenter": worlds2d.presenter("asha", beats[0].words, total)}
    for name, page in pages.items():
        file = tmp_path / f"{name}.js"
        file.write_text(page.script)
        done = subprocess.run(["node", "--check", str(file)], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr


def test_data_survives_embedding():
    data = {"a": "</script>&<b>", "ह": 1}
    out = worlds2d._embed(data)
    assert "<" not in out and json.loads(out) == data
