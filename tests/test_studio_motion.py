"""The formats without characters: what is planned from a script, languages, extremes, escaping and repeatable drawing."""
from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from orchestrator.studio import worlds_motion as motion
from orchestrator.studio.acting import Beat
from orchestrator.studio.worlds import WORLDS, script_board
from orchestrator.studio.worlds2d import JS_DIR
from tests.test_studio_worlds2d import SCRIPTS, beats_of

STYLES = list(motion.WORLDS)
UNITS = {"big-type": "cards", "clear-explainer": "units", "chat-story": "msgs"}


def data_of(page) -> dict:
    return json.loads(re.search(r"const D = (.*);\n", page.script)[1])


def carded(text: str) -> tuple[list[Beat], float]:
    """Beats with the cards the app makes from a script."""
    t, out = 0.0, []
    for s in script_board(text).scenes:
        words = []
        start = t
        for w in s.voiceover.split():
            words.append((w, round(t + 0.05, 3), round(t + 0.28, 3)))
            t += 0.3
        t += 0.2
        out.append(Beat(start, t, words, speaker=s.speaker, name=s.name, kind=s.kind, headline=s.headline, items=list(s.items), stat=s.stat))
    return out, round(t, 3)


def check(style: str, data: dict, total: float) -> None:
    units = data[UNITS[style]]
    assert units[0]["a"] == 0 and units[-1]["b"] == pytest.approx(total, abs=0.01)
    assert all(one["b"] == two["a"] and one["w1"] == two["w0"] for one, two in zip(units, units[1:]))  # no gap, no word lost
    assert units[0]["w0"] == 0 and units[-1]["w1"] == len(data["words"])


def test_they_describe_themselves():
    assert STYLES == ["big-type", "clear-explainer", "chat-story"]
    for sid, world in motion.WORLDS.items():
        assert {"name", "tagline", "description", "sample_prompt", "bg", "accent", "speakers", "group"} <= set(world)
        assert world["group"] == "motion" and "cast" not in world and WORLDS[sid]["group"] == "motion"
        assert all((JS_DIR / name).is_file() for name in world["js"])


def test_they_are_offered_for_scripts_ideas_and_recordings():
    from orchestrator.studio.styles import list_styles

    offered = {s["id"]: s for s in list_styles() if s.get("recipe", {}).get("section") == "motion"}
    assert list(offered) == STYLES
    for s in offered.values():
        assert set(s["recipe"]["modes"]) == {"faceless", "broll", "voiceover"} and s["recipe"]["kind"] == "world"


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("text", [*SCRIPTS.values(), *(w["sample_prompt"] for w in motion.WORLDS.values())])
def test_every_word_has_its_place(style, text):
    beats, total = carded(text)
    page = motion.build(style, beats, total)
    check(style, data_of(page), total)
    assert "Kohinoor Devanagari Bold" in page.fonts


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("count, words, secs", [(1, 1, 3.0), (1, 14, 3.0), (80, 7, 2.25), (80, 1, 0.5), (20, 14, 9.0)])
def test_short_and_long(style, count, words, secs):
    beats = [Beat(n * secs, (n + 1) * secs, [(f"word{i}", n * secs + i * secs / words, n * secs + (i + 0.8) * secs / words) for i in range(words)])
             for n in range(count)]
    data = data_of(motion.build(style, beats, count * secs))
    check(style, data, count * secs)
    assert max(u["w1"] - u["w0"] for u in data[UNITS[style]]) <= 14


@pytest.mark.parametrize("style", STYLES)
def test_options(style):
    beats, total = beats_of(SCRIPTS["english"])
    beats[1].image, beats[1].image_kind = 'me"x.mp4', "video"
    page = motion.build(style, beats, total, accent="#12ab34", captions=False)
    assert '"accent":"#12ab34"' in page.script and '"captions":false' in page.script
    assert "<video" in page.body and "muted" in page.body and '"x.mp4' not in page.body
    assert "red;}" not in motion.build(style, beats, total, accent="red;}").script
    with pytest.raises(ValueError):
        motion.build(style, [], 3.0)


@pytest.mark.parametrize("style", STYLES)
def test_script_text_cannot_leave_its_place(style):
    beats, total = beats_of("Look </script><img src=x onerror=alert(1)> & done. Bye now friends.")
    beats[0].name = "</script><b>"
    page = motion.build(style, beats, total)
    assert "</script" not in page.script.lower() and "onerror=alert(1)>" not in page.script


def test_a_station_is_drawn_from_what_is_said():
    text = ("About 40% of the drain is the screen. You need three things: a list, a timer and a friend. "
            "Put it in the kitchen, not next to your bed. In 1928 he left. Nothing rhymes with orange juice.")
    units = data_of(motion.build("clear-explainer", *carded(text)))["units"]
    assert [u["show"] for u in units[:4]] == ["stat", "list", "versus", "stat"]
    assert units[0]["fig"]["t"] == "40%" and units[0]["label"] == "of the drain"
    assert [i["t"] for i in units[1]["items"]] == ["a list", "a timer", "a friend"]
    assert units[2]["pair"]["good"] == 0 and "kitchen" in units[2]["pair"]["l"]["t"] and "bed" in units[2]["pair"]["r"]["t"]


def test_figures_are_never_changed():
    for said in ("₹1,25,000", "12.5%", "$300", "48M", "3x", "1928"):
        fig = motion._figure(said + ".")
        whole = said[len(fig["pre"]):len(said) - len(fig["dec"] + fig["post"])]
        assert fig["t"] == said and fig["pre"] + whole + fig["dec"] + fig["post"] == said and fig["n"] == int(whole.replace(",", ""))
    assert motion._figure("9:30am")["n"] == 9 and motion._figure("hello") is None
    said = " ".join(SCRIPTS.values())
    beats, total = carded(said)
    for u in data_of(motion.build("clear-explainer", beats, total))["units"]:
        if "fig" in u:
            assert u["fig"]["t"] in said


def test_a_hindi_list_is_a_list():
    beats, total = carded("उसे तीन चीज़ें चाहिए थीं: पानी, किताब और नींद।")
    unit = data_of(motion.build("clear-explainer", beats, total))["units"][0]
    assert unit["show"] == "list" and [i["t"] for i in unit["items"]] == ["पानी", "किताब", "नींद"]


def test_what_is_refused_is_struck_out():
    beats, total = carded("Hello my friend. Never save your card. Buy a lamp.")
    cards = data_of(motion.build("big-type", beats, total))["cards"]
    words = [w[0] for b in beats for w in b.words]
    assert [words[c["w0"] + c["strike"]] for c in cards if c["strike"] >= 0] == ["save"]


def test_who_is_talking():
    data = data_of(motion.build("chat-story", *carded("Asha: Did you save anything?\nRavi: Haha, no. I bought 3 shirts.\nMira: Again?")))
    assert data["names"] == ["Asha", "Ravi", "Mira"] and [m["sp"] for m in data["msgs"]] == [0, 1, 1, 2]
    alone = data_of(motion.build("chat-story", *carded(SCRIPTS["english"])))
    assert alone["names"] == [""] and not any(m["react"] for m in alone["msgs"])


def test_a_picture_stays_in_the_thread():
    beats, total = carded(SCRIPTS["english"])
    beats[1].image, beats[1].image_kind = "a.jpg", "image"
    body = motion.build("chat-story", beats, total).body
    start, length = map(float, re.search(r'data-start="([\d.]+)" data-duration="([\d.]+)"', body).groups())
    assert start + length == pytest.approx(total, abs=0.01)


def test_the_explainers_captions_follow_the_creators_place_and_size():
    assert "window.__cap" in (JS_DIR / "explainer.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("style", STYLES)
def test_scripts_parse(style, tmp_path):
    file = tmp_path / "page.js"
    file.write_text(motion.build(style, *beats_of(SCRIPTS["hindi"])).script)
    done = subprocess.run(["node", "--check", str(file)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
