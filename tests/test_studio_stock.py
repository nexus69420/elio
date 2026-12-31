"""The "Edit my video" previews: a stock clip of a real person, so what is put beside him matters."""
import re

import pytest

from orchestrator.studio import examples, media, stock
from orchestrator.studio.recipes import load_all


def test_every_edit_style_has_a_preview_that_fits_the_clip():
    assert set(stock.PREVIEWS) == {r.id for r in load_all().values() if r.section == "edit"}
    for preview in stock.PREVIEWS.values():
        words, total = stock.words(preview.script)
        assert [w.text for w in words] == preview.script.split()
        assert all(a.end <= b.start + 0.002 for a, b in zip(words, words[1:])) and words[-1].end < total
        cut = stock.turn(preview)
        assert 0 < cut < total
        for at, long in [(preview.start, cut), (preview.then, total - cut)] if preview.then else [(preview.start, total)]:
            assert at + long < 40.7  # the clip's length
            if preview.then:  # nor while he leans on the hat
                assert all(at + long <= a or at >= b for a, b in [(5, 6.5), (20.8, 22.7), (30.5, 31.7)])


def test_captions_never_speak_for_him_or_praise_elio():
    for style, preview in stock.PREVIEWS.items():
        assert not re.search(r"\b(I|I'm|my|me|we|our|us|Elio|recommend|love|best)\b", preview.script, re.I), style


def test_previews_of_him_are_labelled():
    assert examples.info("clean-cut")["footage"] == "Stock footage"
    assert examples.info("big-type")["footage"] == ""


def test_a_missing_clip_says_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setattr(stock, "CLIP", tmp_path / "gone.mp4")
    with pytest.raises(media.MediaError, match="stock clip is missing"):
        stock.take(stock.PREVIEWS["clean-cut"], 9, tmp_path / "out.mp4")
