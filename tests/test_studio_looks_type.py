"""The looks led by words: how they break captions, pick the big word and stay readable on any footage."""
from __future__ import annotations

import re

import pytest

from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)

STYLES = ("clean-cut", "behind-you", "say-it-loud", "one-colour", "marker-notes")
TEXTS = {
    "english": "The strong word fills the width. Small words wait in line. Nobody can miss the point.",
    "numbers": "I spent 45,000 rupees on advertisements. Unfortunately, misunderstanding customers costs everything. Stop.",
    "hindi": "पैसा बचाना मुश्किल नहीं है। पहले हर खर्चा लिखो। फिर 500 रुपये अलग रखो।",
}


def _page(style: str, text: str, face=(0.5, 0.4, 0.25), cut: bool = True, layout: str = "", headline: str = "") -> str:
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.footage import build_footage_html
    from orchestrator.studio.looks.stage import look_card
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Asset, Edit, Reel, Word

    words = [Word(text=w, start=round(n * 0.36, 3), end=round(n * 0.36 + 0.3, 3)) for n, w in enumerate(text.split())]
    recipe = get_recipe(style)
    source = Asset(id="s", kind="video", role="source", path="media/s.mp4", duration=words[-1].end + 0.5, width=1080, height=1920, has_audio=True,
                   face=list(face), cutout="media/s_cut.webm" if cut else "")
    lines = plan_lines(words, "talking_head", [], recipe)
    for line in lines:
        if layout:
            line.layout = layout
            line.card = None if layout == "face" else look_card(words, line)
        if headline and line.card:
            line.card.headline = headline
    reel = Reel(prompt="t", style=style, mode="talking_head", assets=[source])
    reel.edit = Edit(source="s", words=words, lines=lines, caption="style", caption_words=recipe.captions.words)
    return build_footage_html(reel, source_duration=source.duration)[0]


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("text", TEXTS.values(), ids=TEXTS)
@pytest.mark.parametrize("layout", ["", "face", "popin", "split", "explainer"])
def test_every_layout_shows_every_word_and_is_the_same_each_time(style, text, layout):
    page = _page(style, text, layout=layout)
    assert page == _page(style, text, layout=layout)
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids)) and "Date" not in page and "Math.random" not in page
    for sel in set(re.findall(r'(?:tl|gsap)\.\w+\("#([\w-]+)', page)):
        assert sel in ids, f"moves #{sel}, which is not on the page"
    shown = re.sub(r"<[^>]+>", "", page.split("<body>")[1].split("<script>")[0])
    for word in text.split():
        assert word.strip(".,।") in shown


def test_captions_break_where_a_reader_would_breathe():
    from orchestrator.studio.looks.stage import L, Said, Stage
    from orchestrator.studio.looks.styles_type import chunks
    from orchestrator.studio.schemas import Edit, Line

    text = "It stands behind the speaker. Every new point gets one strong word. Stop."
    words = [Said(i, w, i * 0.3, i * 0.3 + 0.25) for i, w in enumerate(text.split())]
    ln = L(n=1, start=0.0, end=4.2, words=words, line=Line(first=0, last=12), key=words[4], phrase="", layout="face", image=None, items=[], stat="")
    parts = chunks(Stage(edit=Edit(source="s", caption_words=3), ratio=1, face=[.5, .4, .25], has_cut=False, total=5, accent="#fff"), ln)
    assert [w for p, _, _ in parts for w in p] == words
    for part, a, b in parts:
        assert b > a and not any(w.text.endswith(".") for w in part[:-1])
        assert part[-1].text not in ("the", "one", "gets one")
    assert all(p[2] <= q[1] + 1e-6 for p, q in zip(parts, parts[1:]))


@pytest.mark.parametrize("face", [(0.5, 0.396, 0.25), (0.5, 0.42, 0.27), (0.3, 0.4, 0.12), (0.5, 0.45, 0.17)])
def test_behind_you_always_has_a_word_and_keeps_the_real_room(face):
    page = _page("behind-you", TEXTS["english"], face=face)
    spans = sorted((float(a), float(a) + float(d)) for a, d in re.findall(r'class="clip by-word"[^>]*data-start="([\d.]+)" data-duration="([\d.]+)"', page))
    assert spans[0][0] == 0
    assert all(b[0] - a[1] < 0.35 for a, b in zip(spans, spans[1:])), "a stretch without a big word"
    assert "blur(60px)" not in page


def test_a_line_that_counts_off_does_not_get_a_medal():
    from orchestrator.studio import icons

    page = _page("clean-cut", "First, move it out of the bedroom tonight.", layout="popin")
    assert icons.svg(icons.find("first"), 60, 2.4) not in page


def test_a_headline_the_creator_wrote_is_shown_with_the_captions():
    for style in STYLES:
        page = _page(style, TEXTS["english"], layout="explainer" if style != "behind-you" else "popin", headline="Read this")
        body = re.sub(r"<[^>]+>", "", page.split("<body>")[1].split("<script>")[0])
        assert "Read" in body and "Nobody" in body, style


def test_type_on_a_light_colour_turns_dark():
    from orchestrator.studio.looks.styles_type import ink_on

    assert ink_on("#ffd60a") == "#0c0c0c" and ink_on("#2b50ff") == "#ffffff" and ink_on("rgb(1,2,3)") == "#ffffff"


def _line(text: str, step: float = 0.36, pauses: dict | None = None, tail: float = 0.2):
    """A storyboard line: `step` seconds a word, with a kept pause before the words in `pauses`."""
    from orchestrator.studio.looks.stage import L, Said, key_word
    from orchestrator.studio.schemas import Line

    at, words = 0.0, []
    for n, w in enumerate(text.split()):
        at += (pauses or {}).get(n, 0)
        words.append(Said(n, w, at, at + step * 0.9))
        at += step
    return L(n=0, start=0.0, end=at + tail, words=words, line=Line(first=0, last=len(words) - 1), key=key_word(words), phrase="", layout="popin", image=None, items=[], stat="")


def test_quick_words_around_a_long_pause_still_get_their_big_words():
    """Splitting a long stretch and joining the short halves again must not go round for ever."""
    import signal

    from orchestrator.studio.looks.styles_type import BehindYou

    def stuck(*_):
        raise AssertionError("beats() never finishes")
    signal.signal(signal.SIGALRM, stuck)
    signal.alarm(20)
    try:
        for step in (0.12, 0.2, 0.3):
            for count in (6, 9, 12):
                for at in range(1, count):
                    for pause in (0.6, 1.5, 2.5, 4):
                        ln = _line(" ".join(("money people keep changing small habits " * 2).split()[:count]), step, {at: pause})
                        beats = BehindYou().beats(ln)
                        assert beats and all(b > a for _, a, b in beats)
                        assert all(p[2] == q[1] for p, q in zip(beats, beats[1:]))
    finally:
        signal.alarm(0)


@pytest.mark.parametrize("text, wrong", [
    ("Your phone is not the problem.", "problem"), ("Paisa bachana mushkil nahi hai.", "mushkil"),
    ("पैसा बचाना मुश्किल नहीं है।", "मुश्किल"), ("Don't buy it.", "buy")])
def test_a_word_is_never_shown_big_without_its_not(text, wrong):
    from orchestrator.studio.looks.stage import clean
    from orchestrator.studio.looks.styles_type import BehindYou, loudest, pick

    ln = _line(text)
    assert clean(pick(ln.words).text) != wrong
    assert clean(ln.words[loudest(ln.words, ln)].text) != wrong
    assert wrong not in [t for t, _, _ in BehindYou().beats(ln)]


def test_filler_gets_no_big_word_and_a_big_word_waits_until_it_is_said():
    from orchestrator.studio.looks.styles_type import BehindYou, loudest

    ln = _line("It is what it is.")
    assert BehindYou().beats(ln) == [] and loudest(ln.words, ln) == -1
    page = _page("behind-you", "Nobody reads long captions. The very best ones are really short.")
    shown = re.findall(r'class="clip by-word"[^>]*data-start="([\d.]+)"[^>]*><div[^>]*>([^<]+)<', page)
    said = {w.strip(".").lower(): n * 0.36 for n, w in enumerate("Nobody reads long captions. The very best ones are really short.".split())}
    seen = [text.lower() for _, text in shown]
    assert float(shown[0][0]) == 0
    assert all(float(a) > said[t] - 0.2 for n, ((a, _), t) in enumerate(zip(shown, seen)) if n and t not in seen[:n])


@pytest.mark.parametrize("text, name", [
    ("Clean cuts keep the story moving.", "Clean cuts keep the story moving"), ("Put the charger in the kitchen tonight.", "Put the charger"),
    ("First, move it out of the bedroom.", "Move it out of the bedroom"), ("It is what it is.", "")])
def test_a_label_is_a_whole_thought_or_nothing(text, name):
    from orchestrator.studio.looks.styles_type import label

    assert label(_line(text)) == name


@pytest.mark.parametrize("font, width", [("condensed", 985), ("serif", 940), ("heavy", 900), ("impact", 930), ("marker", 880)])
def test_the_longest_word_still_fits(font, width):
    from orchestrator.studio.looks.styles_type import ems, size_for

    for word in ("Antidisestablishmentarianism", "अंतर्राष्ट्रीयकरण", "₹1,00,00,000", "100%", "W" * 30):
        assert size_for(word, font, width, 500, 84) * ems(word, font) <= width
    assert ems("बनाओ", "impact") == pytest.approx(2.49, abs=0.05)  # measured in Kohinoor Devanagari Bold


def test_a_creators_headline_is_compared_by_whole_words():
    from orchestrator.studio.looks.styles_type import own_headline
    from orchestrator.studio.schemas import Scene

    ln = _line("We start with habits.")
    for head, own in (("art", "art"), ("start with", "")):
        ln.line.card = Scene(kind="point", headline=head)
        assert own_headline(ln) == own


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("layout", ["broll", "split"])
def test_the_creators_picture_is_shown_with_the_captions_shadow_on_top(style, layout):
    from orchestrator.studio.footage import build_footage_html
    from orchestrator.studio.schemas import Asset, Edit, Line, Reel, Word

    words = [Word(text=w, start=n * 0.4, end=n * 0.4 + 0.3) for n, w in enumerate("Leave the phone in another room tonight.".split())]
    source = Asset(id="s", kind="video", role="source", path="media/s.mp4", duration=4, width=1080, height=1920, has_audio=True, face=[.5, .4, .25], cutout="media/c.webm")
    reel = Reel(prompt="t", style=style, mode="talking_head", assets=[source, Asset(id="p", kind="image", role="broll", path="media/p.jpg", width=1080, height=1920)])
    reel.edit = Edit(source="s", words=words, lines=[Line(first=0, last=6, layout=layout, broll="p")], caption="style")
    page = build_footage_html(reel, source_duration=4)[0]
    assert "media/p.jpg" in page
    if style in ("clean-cut", "behind-you", "say-it-loud"):
        assert page.index("linear-gradient(180deg", page.index("media/p.jpg")) > 0
