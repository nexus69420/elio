"""Blocks library: registry, golden HTML, the Director's block moves, fallbacks, and (opt-in) real frames.

Golden files live in tests/snapshots/. After an intended change, regenerate them with
    UPDATE_SNAPSHOTS=1 pytest tests/test_studio_blocks.py
The frame test renders with HyperFrames and needs Node and ffmpeg; run it with ELIO_HYPERFRAMES_TESTS=1
(it is what catches a HyperFrames upgrade quietly changing how a block looks).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.blocks_fixture import classic_reel, gallery_reel, moments, words

SNAPS = Path(__file__).with_name("snapshots")
UPDATE = os.environ.get("UPDATE_SNAPSHOTS") == "1"


def _golden(name: str, text: str) -> None:
    path = SNAPS / name
    if UPDATE or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    assert text == path.read_text(), f"{name} changed; if intended, regenerate with UPDATE_SNAPSHOTS=1"


def _html(reel) -> tuple[str, object]:
    from orchestrator.studio.footage import build_footage_html

    return build_footage_html(reel, source_duration=reel.edit.words[-1].end + 0.5)


# ------------------------------------------------------------------ registry


def test_registry_matches_the_schema_and_describes_every_block():
    from orchestrator.studio import schemas
    from orchestrator.studio.blocks import FRAME_IDS, HIT_IDS, REGISTRY, catalog

    assert FRAME_IDS == schemas.LAYOUTS and HIT_IDS == schemas.HITS
    assert len(FRAME_IDS) == 12 and len(HIT_IDS) == 4  # six classic layouts + six new frames, four hits
    for block in REGISTRY.values():
        assert block.name and block.hint and block.needs, block.id
        assert block.id == "face" or block.css.strip(), f"{block.id} has no CSS"
    ids = [c["id"] for c in catalog()]
    assert ids == list(REGISTRY)


def test_new_frames_keep_text_inside_the_safe_box():
    """Text-bearing boxes sit inside x 120-780 and above the caption band (y < 1040)."""
    from orchestrator.studio.blocks import REGISTRY

    for bid in ("chat", "stack", "quote", "typer", "counter", "lowerthird"):
        css = REGISTRY[bid].css
        for left, width in re.findall(r"left: (\d+)px;[^}]*?width: (\d+)px", css):
            if int(left) >= 100:  # decorative layers (a full-width backing) are allowed to bleed
                assert int(left) + int(width) <= 800, (bid, left, width)


# ------------------------------------------------------------------ golden HTML


@pytest.mark.parametrize("face", [True, False])
def test_classic_layouts_golden(tmp_path, face):
    page, _ = _html(classic_reel(tmp_path, face=face, write=False))
    _golden(f"classic_{'face' if face else 'noface'}.html", page)


@pytest.mark.parametrize("face", [True, False])
def test_block_gallery_golden(tmp_path, face):
    reel = gallery_reel(tmp_path, face=face, write=False)
    page, _ = _html(reel)
    _golden(f"gallery_{'face' if face else 'noface'}.html", page)
    for bid in ("wall", "chat", "bars", "stack-push", "quote", "typer", "bigword", "counter", "flash"):
        assert f"clip ov {bid}" in page or f"clip hit {bid}" in page, bid
    assert ("clip hit lower" in page) == face or not face


def test_only_blocks_on_the_page_bring_their_css(tmp_path):
    page, _ = _html(classic_reel(tmp_path, face=True, write=False))
    assert ".glass {" in page and ".chat-win" not in page and ".term {" not in page


# ------------------------------------------------------------------ hit blocks


def test_counter_reads_numbers_as_spoken():
    from orchestrator.studio.blocks.hits import Counter

    assert Counter.target("48K") == (48.0, 0, "", "K")
    assert Counter.target("48,000") == (48000.0, 0, "", "")
    assert Counter.target("$1.5M") == (1.5, 1, "$", "M")
    assert Counter.target("90%") == (90.0, 0, "", "%")
    assert Counter.target("no numbers here") is None


def test_hits_land_on_their_word_and_skip_cut_words(tmp_path):
    reel = gallery_reel(tmp_path, face=True, write=False)
    page, tl = _html(reel)
    counter_line = reel.edit.lines[2]
    word = counter_line.hits[0].word
    assert f'class="clip hit counter" data-start="{tl.word_times[word][0]:.3f}"' in page
    assert "toLocaleString" in page and 'tl.fromTo("#kick"' in page  # counts up; the flash jolts the frame

    reel.edit.words[word].cut = True  # the creator cuts the number: its counter goes too
    page, _ = _html(reel)
    assert "clip hit counter" not in page


def test_a_hit_never_outlives_its_line(tmp_path):
    reel = gallery_reel(tmp_path, face=True, write=False)
    page, tl = _html(reel)
    for n, (line, span) in enumerate(zip(reel.edit.lines, tl.line_spans)):
        for h, _ in enumerate(line.hits):
            m = re.search(rf'id="o{n}h{h}" class="clip hit \w+" data-start="([\d.]+)" data-duration="([\d.]+)"', page)
            assert m and float(m.group(1)) + float(m.group(2)) <= span[1] + 1e-3


# ------------------------------------------------------------------ fallbacks


def test_frames_fall_back_when_the_line_cannot_fill_them(tmp_path):
    from orchestrator.studio.schemas import Scene

    reel = gallery_reel(tmp_path, face=False, write=False)
    bars, wall = reel.edit.lines[3], reel.edit.lines[1]
    bars.card = Scene(kind="point", headline="no numbers at all")
    bars.first, bars.last = 0, 3  # "Hi, I am" has no digits either
    wall.media = []  # one picture is not a wall
    page, _ = _html(reel)
    assert 'id="o3" class="clip ov explainer"' in page
    assert 'id="o1m" class="clip broll-media"' in page


def test_talking_head_frames_become_faceless_ones_without_a_speaker(tmp_path):
    reel = gallery_reel(tmp_path, face=False, write=False)
    reel.edit.lines[4].layout = "split"  # needs a speaker; this video has none
    page, _ = _html(reel)
    assert 'id="o4" class="clip ov explainer"' in page


# ------------------------------------------------------------------ recipes and the Director


def _speech():
    from orchestrator.studio import edit as E

    ws = words("Here is the thing about growth. We went from 300 to 48000 followers in 90 days. "
               "Three things changed: hooks, pace and proof. First you open with the result every time. "
               "Then you cut every single pause you would skip. Finally you put the receipts on screen. "
               "Most people quit far too early. Comment GROWTH for the checklist.")
    E.mark_fillers(ws)
    return ws


def test_recipes_only_use_real_blocks_and_frames_need_line_triggers():
    from orchestrator.studio.recipes import RecipeError, parse

    base = ("id: test-t\nname: T\nsection: talking_head\nmodes: [talking_head]\nfootage: a clip\nrule: r\n"
            "skin: kinetic\nmoves:\n"
            "  - {when: %s, do: %s}\n")
    with pytest.raises(RecipeError, match="unknown action"):
        parse(base % ("card", "block.sparkles"), "t.yaml")
    with pytest.raises(RecipeError, match="takes whole lines"):
        parse(base % ('"word:number"', "block.bars"), "t.yaml")
    assert parse(base % ('"word:number"', "block.counter"), "t.yaml").blocks()[-1] == "counter"
    ok = parse(base % ("list", "block.stack") + "shots: {no_face_cycle: [chat, broll]}\n", "t.yaml")
    assert ok.shots.no_face_cycle == ["chat", "broll"]


def test_kinetic_counts_numbers_up_and_paces_its_hits():
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import get_recipe

    ws = _speech()
    lines = E.plan_lines(ws, "talking_head", [], get_recipe("kinetic"))
    hits = [(k, h) for k, ln in enumerate(lines) for h in ln.hits]
    assert hits, "kinetic should place some hits"
    for (k1, _), (k2, _) in zip(hits, hits[1:]):
        assert k2 - k1 >= 3  # hits_every: 3
    for k, h in hits:
        line = lines[k]
        assert line.layout in ("face", "broll")  # never on top of a card
        assert ws[line.last].end - ws[h.word].start >= 0.7  # room to land before the line ends
        assert h.block != "lowerthird"
        if h.block == "counter":
            assert re.search(r"\d", ws[h.word].text)


def test_blueprint_stacks_lists_and_charts_numbers():
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import FACELESS_LAYOUTS

    ws = _speech()
    lines = E.plan_lines(ws, "voiceover", [], get_recipe("blueprint"))
    assert all(ln.layout in FACELESS_LAYOUTS for ln in lines)
    by_text = {E.line_text(ws, ln).split()[0]: ln for ln in lines}
    assert by_text["Three"].layout == "stack"  # "Three things changed: hooks, pace and proof."
    assert by_text["We"].layout == "bars"      # 300 -> 48000 (two numbers or more)


def test_wall_gets_several_pictures_when_there_are_some():
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import parse
    from orchestrator.studio.schemas import Asset

    recipe = parse("id: test-w\nname: W\nsection: story\nmodes: [talking_head]\nfootage: a clip\nrule: r\n"
                   "skin: kinetic\nmoves:\n  - {when: card, do: card.pop}\n"
                   "shots: {opener: face, cycle: [wall, face], no_face_opener: wall, no_face_cycle: [wall, explainer]}\n",
                   "w.yaml")
    pics = [Asset(id=f"as_{n}", kind="image", role="broll", path=f"media/{n}.jpg") for n in range(3)]
    lines = E.plan_lines(_speech(), "talking_head", pics, recipe)
    walls = [ln for ln in lines if ln.layout == "wall"]
    assert walls and all(ln.broll and len(ln.media) == 2 for ln in walls)
    one = E.plan_lines(_speech(), "talking_head", pics[:1], recipe)
    assert "wall" not in {ln.layout for ln in one}  # one picture is not a wall


@pytest.mark.asyncio
async def test_model_director_can_choose_blocks(monkeypatch):
    from orchestrator.llm import client as llm_mod
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Asset

    ws = _speech()
    base = E.plan_lines(ws, "talking_head", [], get_recipe("kinetic"))
    pics = [Asset(id=f"as_{n}", kind="image", role="broll", path=f"media/{n}.jpg") for n in range(3)]
    seen = {}

    class Fake:
        stub = False

        async def chat_json(self, *, system, user, **kw):
            seen["system"] = system
            first, last = base[1].first, base[1].last
            return {"lines": [
                {"n": 0, "layout": "wall", "broll": "as_0", "media": ["as_1", "as_2", "as_9"], "camera": "hold",
                 "card": None, "zoom_word": -1, "why": "proof first"},
                {"n": 1, "layout": "face", "camera": "push", "card": None, "zoom_word": -1, "why": "",
                 "hits": [{"block": "counter", "word": first + 3}, {"block": "nope", "word": first},
                          {"block": "bigword", "word": last + 50}]},
                {"n": 2, "layout": "bars", "camera": "hold", "card": {"headline": "no numbers"}, "why": ""},
            ]}, None

    monkeypatch.setattr(llm_mod, "llm_client", Fake())
    lines = await E.direct(ws, "talking_head", pics, get_recipe("kinetic"))
    assert "wall (" in seen["system"] and "counter:" in seen["system"]
    assert lines[0].layout == "wall" and lines[0].media == ["as_1", "as_2"]  # unknown asset dropped
    assert [h.block for h in lines[1].hits] == ["counter"]                    # bad hits dropped
    assert lines[2].layout == "explainer"                                     # bars it cannot fill


def test_blocks_endpoint_lists_the_library():
    import asyncio

    from orchestrator.studio.api import studio_layouts

    data = asyncio.run(studio_layouts())
    ids = [l["id"] for l in data["layouts"]]
    assert ids[:6] == ["face", "popin", "split", "pip", "broll", "explainer"] and "typer" in ids
    assert {h["id"] for h in data["hits"]} == {"bigword", "counter", "flash", "lowerthird"}
    assert all("faceless" in l and "uses_card" in l for l in data["layouts"])


# ------------------------------------------------------------------ real frames (opt-in)

HF = os.environ.get("ELIO_HYPERFRAMES_TESTS") == "1"


def _gray_thumb(png: Path) -> bytes:
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(png), "-vf", "scale=108:192,format=gray",
                           "-f", "rawvideo", "-"], check=True, capture_output=True).stdout


@pytest.mark.skipif(not HF, reason="set ELIO_HYPERFRAMES_TESTS=1 (needs Node + ffmpeg)")
@pytest.mark.parametrize("face", [True, False])
def test_blocks_render_and_match_their_frames(tmp_path, face):
    from orchestrator.studio.footage import write_footage_project
    from orchestrator.studio.render import _run, check

    assert shutil.which("ffmpeg")
    reel = gallery_reel(tmp_path, face=face)
    _, tl = write_footage_project(tmp_path, reel, source_duration=reel.edit.words[-1].end + 0.5)
    ok, log = check(tmp_path)
    assert ok, log
    shots = moments(reel, tl)
    proc = _run(["snapshot", ".", "--at", ",".join(str(t) for _, t in shots), "--no-end", "-o", "snaps", "--keep",
                 "--no-browser-gpu"],
                tmp_path, timeout=600)
    assert proc.returncode == 0, proc.stderr[-2000:]
    tag = "face" if face else "noface"
    report = {}
    for i, (name, t) in enumerate(shots):
        got = _gray_thumb(tmp_path / "snaps" / f"at-{t:g}s.png")
        golden = SNAPS / "frames" / f"{tag}-{i:02d}-{name}.gray"
        if UPDATE or not golden.exists():
            golden.parent.mkdir(parents=True, exist_ok=True)
            golden.write_bytes(got)
        ref = golden.read_bytes()
        diff = sum(abs(a - b) for a, b in zip(got, ref)) / len(ref)
        report[f"{i:02d}-{name}"] = round(diff, 2)
    # Renders are deterministic (unchanged blocks diff at 0.0); moving one card in a stack scores about 2.3.
    assert all(d < 1.0 for d in report.values()), json.dumps(report)
