"""The styles that build a scene around the speaker: what they pick out of a line, and that their acts always draw."""
from __future__ import annotations

import re

import pytest

from tests.test_studio import _studio_env  # noqa: F401
from tests.test_studio_catalogue import _timed

SCENE = ["top-stage", "paper-cut", "live-checklist", "glass-cards", "podcast-film"]
SCRIPTS = {
    "long words": "Internationalization is responsibility. No. Rent went from 18000 to 24500 rupees in 3 months. It was 40% more than last year.",
    "hindi": "आज हम पैसे की बात करेंगे। पहला, हर महीने का खर्चा लिखो। दूसरा, 500 रुपये अलग रखो।",
    "hinglish": "Yeh phone lena chahiye ya nahi? Battery do din chalti hai. Price 15000 se kam ho toh le lo.",
    "points": "Five checks before a road trip. First, check the tyre pressure. Second, fill the water. Third, download the maps. "
              "Fourth, charge everything. Fifth, tell somebody your route. Sixth, clean the glass. Then drive.",
}


def _reel(style: str, script: str, *, cut: bool = True, face=(0.5, 0.42, 0.17), caption: str = "style"):
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Asset, Edit, Reel

    words, recipe = _timed(script), get_recipe(style)
    source = Asset(id="s", kind="video", role="source", path="media/s.mp4", duration=words[-1].end + 0.5, width=1080, height=1920,
                   has_audio=True, face=list(face), cutout="media/s_cut.webm" if cut else "")
    reel = Reel(prompt="t", style=style, mode="talking_head", assets=[source])
    reel.edit = Edit(source="s", words=words, lines=plan_lines(words, "talking_head", [], recipe), caption=caption, caption_words=recipe.captions.words)
    return reel


def _page(reel) -> str:
    from orchestrator.studio.footage import build_footage_html

    return build_footage_html(reel, source_duration=60)[0]


def _stage(reel):
    """The lines as the looks see them."""
    from orchestrator.studio.edit import build_timeline
    from orchestrator.studio.looks.stage import L, Said, Stage, key_word, phrase_around

    tl = build_timeline(reel.edit, 60)
    st = Stage(edit=reel.edit, ratio=9 / 16, face=reel.assets[0].face, has_cut=True, total=tl.total, accent="#ff0000")
    for line, span in zip(reel.edit.lines, tl.line_spans):
        words = [Said(i, reel.edit.words[i].text, *tl.word_times[i]) for i in range(line.first, line.last + 1)]
        key = key_word(words)
        st.lines.append(L(n=len(st.lines), start=span[0], end=span[1], words=words, line=line, key=key, layout=line.layout, image=None,
                          phrase=line.card.headline if line.card else phrase_around(words, key), items=[], stat=""))
    return st


def _check(page: str) -> None:
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids)) and "Math.random" not in page and "undefined" not in page and "nan" not in re.findall(r"duration: (\w+)", page)
    assert set(re.findall(r'tl\.\w+\("#([\w-]+)', page)) <= set(ids)
    assert not re.search(r'duration: -', page)


@pytest.mark.parametrize("style", SCENE)
@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS.keys())
def test_any_text_draws(style, script):
    for cut, face, caption in ((True, (0.5, 0.42, 0.17), "style"), (False, (0.3, 0.3, 0.3), "bold"), (True, (0.5, 0.42, 0.27), "none")):
        _check(_page(_reel(style, script, cut=cut, face=face, caption=caption)))


def test_every_act_draws():
    from orchestrator.studio import icons
    from orchestrator.studio.looks.stage import Stage
    from orchestrator.studio.looks.styles_scene import ACTS, NAMED, Play, act_number, act_prop

    known = icons._load()[0]
    assert set(ACTS) | set(NAMED) <= set(known), "an act for a picture that does not exist"
    reel = _reel("top-stage", SCRIPTS["hinglish"])
    for start, end in ((0.0, 1.4), (3.0, 8.0)):
        for name in known:
            st = Stage(edit=reel.edit, ratio=9 / 16, face=[0.5, 0.4, 0.2], has_cut=True, total=10, accent="#ff0000")
            play = Play(st, start, end, start + 0.1)
            ACTS[name](play) if name in ACTS else NAMED.get(name, act_prop)(play, name)
            assert play.parts and all(start - 0.2 <= float(at) <= end + 1 for at in re.findall(r"\}, ([\d.]+)\);", "\n".join(st.out.tweens))), name
        for stat in ("3", "7 months", "40%", "18000", "₹2,500", "0"):
            play = Play(Stage(edit=reel.edit, ratio=9 / 16, face=[0.5, 0.4, 0.2], has_cut=True, total=10, accent="#ff0000"), start, end, start + 0.1)
            act_number(play, stat)
            assert play.parts


def test_headlines_and_highlights_skip_filler():
    from orchestrator.studio.looks.styles_scene import stress, title

    st = _stage(_reel("paper-cut", "This style works like a scrapbook. Each photo gets a letter and a date. It is for a list."))
    assert title(st, st.lines[0])[0] == "scrapbook" and title(st, st.lines[1])[0] == "photo"
    for ln in st.lines:
        for n in range(len(ln.words)):
            loud = stress(ln.words[n:n + 3], ln)
            assert loud == -1 or not {next(w.text for w in ln.words if w.i == loud).strip(".").lower()} & {"a", "for", "it", "gets", "works", "like", "each"}


def test_a_headline_the_creator_wrote_is_kept():
    from orchestrator.studio.looks.styles_scene import title

    reel = _reel("paper-cut", "This style works like a scrapbook. Each photo gets a letter and a date.")
    reel.edit.lines[0].card.headline = "My own words"
    st = _stage(reel)
    assert title(st, st.lines[0])[0] == "My own words" and "My own words" in _page(reel)


def test_the_list_waits_from_the_first_frame():
    page = _page(_reel("live-checklist", "Three things to check before you rent a house. First, open every tap and test the water. "
                       "Second, visit at night and listen. Third, ask the neighbours about the owner. Then sign the papers."))
    first = [m for m in re.findall(r'class="clip lc" style="[^"]*" data-start="([\d.]+)"', page) if float(m) == 0]
    assert len(first) == 3 and page.count("filter:blur(13px)") == 3 + 2 + 1


def test_a_quote_panel_replaces_its_captions():
    reel = _reel("podcast-film", "Warm film grain sets the mood. The camera moves slowly and stays close. A quote panel waits for the line that deserves it.")
    said = [ln for ln in reel.edit.lines if ln.layout == "split"]
    assert said
    words = {w.text for w in reel.edit.words[said[0].first:said[0].last + 1]}
    captions = " ".join(re.findall(r'cap-row row pf.*?</div>', _page(reel)))
    assert "deserves" in words and "deserves" not in captions
    reel.edit.caption = "bold"  # with another caption look the panel shows only the strong words
    assert "deserves" in " ".join(re.findall(r'cap-row row plain.*?</div>', _page(reel)))


def test_without_a_cut_out_no_light_crosses_the_face():
    script = SCRIPTS["long words"]
    assert '<svg class="gl-rib"' in _page(_reel("glass-cards", script)) and '<svg class="gl-rib"' not in _page(_reel("glass-cards", script, cut=False))


HABITS = "Your phone is not the problem. The problem is three small habits. First, move it out of the bedroom. Then turn off every badge that is not a person."


@pytest.mark.parametrize("script, wanted", [
    ("Your phone is not the problem.", "not"), ("I didn't save money yesterday.", "didn't"), ("You can live without sugar.", "without"),
    ("This costs nothing at all.", "nothing"), ("Paisa bachana mushkil nahi hai.", "nahi"), ("Battery do din nahi chalti.", "nahi"),
    ("Paisa mat kharcho.", "mat kharcho"), ("पैसा बचाना मुश्किल नहीं है।", "नहीं"), ("अपना पैसा मत खर्चो।", "मत")])
def test_a_headline_never_loses_its_not(script, wanted):
    from orchestrator.studio.looks.styles_scene import title

    st = _stage(_reel("glass-cards", script))
    assert wanted in title(st, st.lines[0])[0]


def test_a_mat_and_a_question_deny_nothing():
    from orchestrator.studio.looks.styles_scene import denies

    for script in ("Roll your yoga mat out.", "Yeh phone lena chahiye ya nahi?", "Yeh sahi hai na?"):
        words = _stage(_reel("glass-cards", script)).lines[0].words
        assert not any(denies(words, n) for n in range(len(words))), script


def test_the_list_is_the_counted_lines_and_ends_after_the_last():
    from orchestrator.studio.looks.styles_scene import LiveChecklist

    look, st = LiveChecklist(), _stage(_reel("live-checklist", HABITS + " Your evenings come back to you after a week."))
    assert [look.point(st, p, 42) for p in look.points(st)] == ["Move it out of the bedroom", "Turn off every badge that is not a person"]
    assert [look.rows(st, ln)[3] for ln in st.lines] == ["wait", "wait", "now", "now", "end"]


@pytest.mark.parametrize("script, wanted", [
    ("Pehle har kharcha likho. Phir 500 rupaye alag rakho.", ["Har kharcha likho", "500 rupaye alag rakho"]),
    ("पहले हर खर्चा लिखो। फिर 500 रुपये अलग रखो।", ["हर खर्चा लिखो", "500 रुपये अलग रखो"]),
    ("Leave the phone in another room and open the window. Unfortunately, misunderstanding customers costs everything.",
     ["Leave the phone in another room", "Misunderstanding customers costs everything"])])
def test_points_read_from_their_first_word(script, wanted):
    from orchestrator.studio.looks.styles_scene import LiveChecklist

    look, st = LiveChecklist(), _stage(_reel("live-checklist", script))
    assert [look.point(st, p, 42) for p in look.points(st)] == wanted


@pytest.mark.parametrize("text", ["misunderstanding customers costs", "Antidisestablishmentarianism", "Go", "", "पैसा बचाना मुश्किल नहीं"])
def test_type_always_fits_its_box(text):
    from orchestrator.studio.looks.styles_scene import ems, typeset

    size, lines = typeset(text, 800, 170, 84, .66, 2, 220)
    assert " ".join(lines) == text and len(lines) <= 2 and size * len(lines) * 1.1 <= 220
    assert all(size * .66 * ems(t) <= 801 for t in lines)


def test_the_quote_panel_takes_the_strongest_line():
    from orchestrator.studio.looks.styles_scene import PodcastFilm

    look, st = PodcastFilm(), _stage(_reel("podcast-film", HABITS))
    assert [ln.n for ln in st.lines if look.panel(st, ln)] == [3]


def test_the_stage_shows_what_is_named():
    from orchestrator.studio.looks.styles_scene import TopStage

    st = _stage(_reel("top-stage", HABITS))
    assert TopStage().kind(st, st.lines[0]) == "smartphone"
    assert all(TopStage().kind(st, ln) not in ("", "words") for ln in st.lines if ln.layout != "face")


@pytest.mark.parametrize("style", SCENE)
def test_blank_list_items_are_left_out(style):
    from orchestrator.studio.schemas import Scene

    reel = _reel(style, HABITS)
    for line in reel.edit.lines:
        line.card = Scene(kind="list", headline="Habits", items=["", " ", "Move it", "!"])
    _check(_page(reel))
