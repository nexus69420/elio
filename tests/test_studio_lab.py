"""Style Lab: scan a reference reel -> contact sheet -> draft recipe -> try -> match -> save."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from orchestrator.studio.schemas import Word

FAST = {"seconds": 44.4, "cuts": [1.0] * 29, "cuts_per_10s": 6.53, "typical_shot": 1.21, "longest_shot": 4.0,
        "still_share": 0.32, "longest_still": 1.4, "motion": 3.47}
TALKING = {"seconds": 125.2, "cuts": [1.0] * 24, "cuts_per_10s": 1.92, "typical_shot": 4.0, "longest_shot": 15.0,
           "still_share": 0.0, "longest_still": 0.2, "motion": 11.6}
STORY = {"seconds": 30.0, "cuts": [1.0] * 10, "cuts_per_10s": 3.5, "typical_shot": 2.0, "longest_shot": 6.0,
         "still_share": 0.68, "longest_still": 4.0, "motion": 2.0}
TUTORIAL = {"seconds": 84.0, "cuts": [1.0] * 3, "cuts_per_10s": 0.24, "typical_shot": 27.9, "longest_shot": 29.8,
            "still_share": 0.69, "longest_still": 12.0, "motion": 2.0}
LOOK = {"brightness": 0.28, "saturation": 0.16, "warmth": 0.09, "palette": ["#202020"], "accent": "#e06020",
        "caption_band": "lower", "caption_y": 0.8, "text_share": 0.5}


def _words(text: str, rate: float = 3.0, gap: float = 0.3) -> list[Word]:
    out, t = [], 0.0
    for w in text.split():
        out.append(Word(text=w, start=round(t, 3), end=round(t + 1 / rate * 0.85, 3)))
        t += 1 / rate + (gap if w.endswith(".") else 0)
    return out


SHORT_SENTENCES = ("Here is the fix. Start with the result. Not the setup. Then show three things. Keep it short. "
                   "Cut on the word. Not on a timer. That is the trick. Try it today. Watch the numbers move.")


# ------------------------------------------------------------------ drafting

@pytest.mark.parametrize("scan,section", [(FAST, "promo"), (TALKING, "talking_head"), (STORY, "story"),
                                          (TUTORIAL, "tutorial")])
def test_rules_draft_is_a_valid_recipe_for_every_kind_of_reel(scan, section):
    from orchestrator.studio import lab
    from orchestrator.studio.recipes import Recipe

    data, ev = lab.rules_draft(scan, LOOK, {"has_voice": True, "words_per_sec": 2.8}, style_id="my-abcd1234")
    recipe = Recipe.model_validate(data)
    assert recipe.section == section and recipe.id == "my-abcd1234"
    lo, hi = recipe.pace.shot
    assert lo <= scan["typical_shot"] <= hi or hi == 20.0           # the measured pace sits inside the range
    assert recipe.shots.opener != recipe.shots.cycle[0]               # never opens on the same layout twice
    sources = {e["field"]: e["source"] for e in ev}
    assert sources["pace.shot"] == "measured" and sources["section"] == "guessed"
    assert sources["speaking rate"] == "measured" and sources["skin"] == "estimated"
    assert "Elio Style Lab" in recipe.credits


def test_draft_pace_follows_the_reference():
    from orchestrator.studio import lab

    fast, _ = lab.rules_draft(FAST, LOOK, {"words_per_sec": 2.85}, style_id="my-abcd1234")
    calm, _ = lab.rules_draft(TALKING, LOOK, {"words_per_sec": 2.85}, style_id="my-abcd1234")
    assert fast["pace"]["line_words"] < calm["pace"]["line_words"]
    assert fast["pace"]["min_line"] < calm["pace"]["min_line"]
    assert fast["captions"]["words"] < calm["captions"]["words"]
    assert fast["name"] == "My hyper promo" and calm["name"] == "My calm talking head"
    no_voice, ev = lab.rules_draft(FAST, LOOK, {"has_voice": False}, style_id="my-abcd1234")
    assert {e["field"]: e["source"] for e in ev}["speaking rate"] == "guessed"


def test_nearest_skin_reads_brightness_then_accent():
    from orchestrator.studio.lab import nearest_skin

    assert nearest_skin({"brightness": 0.95, "accent": "#ffe14d"}) == "notebook"
    assert nearest_skin({"brightness": 0.03, "accent": "#39ff88"}) == "terminal"
    assert nearest_skin({"brightness": 0.03}) in {"kinetic", "terminal", "documentary"}  # no accent: brightness only


@pytest.mark.asyncio
async def test_model_reader_keeps_measured_pace_and_drops_bad_parts(tmp_path, monkeypatch):
    from orchestrator.llm import client as llm_mod
    from orchestrator.studio import lab

    draft, _ = lab.rules_draft(FAST, LOOK, {"words_per_sec": 2.8}, style_id="my-abcd1234")
    sheet = tmp_path / "sheet.jpg"
    sheet.write_bytes(b"\xff\xd8fake")
    seen = {}

    class Fake:
        stub = False

        async def chat_json(self, *, system, user, images=None, **kw):
            seen.update(system=system, images=images)
            return {"recipe": {**draft, "name": "Snap cut promo", "rule": "Cut on every beat; the word lands first.",
                               "pace": {"shot": [5, 9], "longest_shot": 9},           # must be ignored
                               "grade": "rainbow",                                     # invalid: dropped
                               "id": "kinetic"},                                       # must be ignored
                    "evidence": [{"field": "shot order", "source": "seen", "why": "cards alternate with the face"}]}, None

    monkeypatch.setattr(llm_mod, "llm_client", Fake())
    merged, ev = await lab.model_draft(draft, FAST, LOOK, {}, sheet)
    assert seen["images"] and "never copy content" in seen["system"].lower()
    assert merged["name"] == "Snap cut promo" and merged["pace"] == draft["pace"] and merged["id"] == "my-abcd1234"
    assert merged["grade"] == draft["grade"]
    assert ev == [{"field": "shot order", "value": "", "why": "cards alternate with the face", "source": "seen"}]


# ------------------------------------------------------------------ scanning

def test_look_finds_colour_and_caption_band():
    from orchestrator.studio import scan

    frames = np.zeros((24, scan.H, scan.W, 3), np.float32)
    frames[..., 2] = 200  # blue frame
    frames[:, 100:108, 10:62:2, :] = 255  # a band of text-like stripes low in the frame
    look = scan.look(frames)
    assert look.caption_band == "lower" and look.caption_y > 0.7 and look.text_share > 0.9
    assert look.warmth < 0 and look.palette


def test_moments_cover_every_cut_and_long_shots():
    from orchestrator.studio import scan

    gray = np.zeros((scan.FPS * 12, scan.H, scan.W), np.float32)
    gray[scan.FPS * 3:] = 200          # a cut at 3 s, then a 9 s shot
    gray[scan.FPS * 8, :40] = 120      # a move inside the long shot
    found = scan.fingerprint(gray)
    picks = scan.moments(gray, found)
    kinds = [m["kind"] for m in picks]
    assert picks[0]["kind"] == "open" and "cut" in kinds and "move" in kinds
    assert all(0 < m["t"] < found.seconds for m in picks)
    assert len(scan.moments(gray, found, most=3)) == 3


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
@pytest.mark.asyncio
async def test_learn_scans_drafts_and_deletes_the_video(tmp_path, monkeypatch):
    from orchestrator.studio import lab

    video = tmp_path / "ref.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:d=4:r=24",
                    "-f", "lavfi", "-i", "color=c=red:s=360x640:d=4:r=24",
                    "-filter_complex", "[0][1][0]concat=n=3:v=1:a=0", "-pix_fmt", "yuv420p", str(video)], check=True)
    monkeypatch.setattr(lab, "speech_rate", lambda v: {"has_voice": True, "words_per_sec": 3.0})
    item = lab.lab_store.save(lab.LabStyle(rights=True))
    done = await lab.learn(item.id, video)
    assert done.status == "drafted", done.error
    assert not video.exists()                                  # the reference is never kept
    assert done.scan["cuts_per_10s"] > 0 and len(done.moments) >= 3
    assert (lab.lab_dir(done.id) / done.sheet).is_file() and done.reader == "rules"
    assert done.reference["speech"]["words_per_sec"] == 3.0 and "thirds" in done.reference
    from orchestrator.studio.recipes import get_recipe

    assert get_recipe(done.style_id).id == done.style_id      # drafts resolve, so they can be tried
    lab.lab_store.delete(done.id)
    assert not lab.lab_dir(done.id, create=False).exists()


# ------------------------------------------------------------------ the planner follows the measured pace

def test_short_sentences_do_not_chain_into_one_line():
    from orchestrator.studio.edit import split_lines

    ws = _words(SHORT_SENTENCES)
    spans = split_lines(ws)
    longest = max(ws[b].end - ws[a].start for a, b in spans)
    assert len(spans) >= 5 and longest < 4.0                  # was one 10 s line before the fix


def test_recipe_pace_sets_line_length():
    from orchestrator.studio import edit as E
    from orchestrator.studio import lab
    from orchestrator.studio.recipes import Recipe, get_recipe

    ws = _words("One channel went from two thousand to forty eight thousand views in a single month by cutting "
                "every line on the word that matters most and never on a timer at all.")
    fast = Recipe.model_validate(lab.rules_draft(FAST, LOOK, {"words_per_sec": 3.0}, style_id="my-abcd1234")[0])
    default = E.plan_lines(ws, "voiceover", [], get_recipe("kinetic"))
    quick = E.plan_lines(ws, "voiceover", [], fast)
    assert len(quick) > len(default) >= 1
    assert max(ln.last - ln.first + 1 for ln in quick) <= fast.pace.line_words


def test_split_numbers_are_joined_in_transcripts():
    from orchestrator.studio.transcribe import _number_tail

    assert _number_tail("2", ",000") and _number_tail("1", ".5")
    assert not _number_tail("end", ",000") and not _number_tail("3", ",")


# ------------------------------------------------------------------ match and revise

def _recipe(scan=FAST):
    from orchestrator.studio import lab
    from orchestrator.studio.recipes import Recipe

    return Recipe.model_validate(lab.rules_draft(scan, LOOK, {"words_per_sec": 2.8}, style_id="my-abcd1234")[0])


def test_match_scores_pace_first():
    from orchestrator.studio.lab import match

    recipe = _recipe()
    same = match(FAST, LOOK, FAST, LOOK, recipe)
    assert same["score"] == 100 and same["within_pace"] and not same["notes"]
    slow = match(FAST, LOOK, {**FAST, "typical_shot": 3.0, "cuts_per_10s": 2.5}, LOOK, recipe, [1, 1, 1], [1, 4, 1])
    assert not slow["within_pace"] and slow["pace_score"] < 50
    assert any("long" in n for n in slow["notes"]) and any("middle" in n for n in slow["notes"])
    footage = match(FAST, LOOK, {**FAST, "still_share": 0.9, "motion": 0.5}, LOOK, recipe)
    assert footage["pace_score"] == 100 and footage["score"] >= 80  # footage alone doesn't sink a style


def test_revise_moves_toward_the_reference_but_not_past_it():
    from orchestrator.studio.lab import MAX_STEP, revise

    recipe = _recipe(STORY)
    slower, changes = revise(recipe, {}, STORY, {**STORY, "typical_shot": STORY["typical_shot"] * 3.4})
    assert changes and slower.pace.line_words < recipe.pace.line_words
    assert slower.pace.line_words >= round(recipe.pace.line_words / MAX_STEP)   # damped: one pass, one step
    assert slower.shots.hits_every <= recipe.shots.hits_every
    faster, changes = revise(recipe, {}, STORY, {**STORY, "typical_shot": STORY["typical_shot"] * 0.5})
    assert changes and faster.pace.line_words > recipe.pace.line_words
    same, changes = revise(recipe, {}, STORY, STORY)
    assert same is recipe and changes == []


@pytest.mark.asyncio
async def test_try_style_revises_once_when_off_pace(monkeypatch):
    from orchestrator.studio import lab
    from orchestrator.studio import scan as scan_mod
    from orchestrator.studio import store as store_mod
    from orchestrator.studio.schemas import Asset, Edit, Reel

    words = _words(SHORT_SENTENCES)
    src = store_mod.reel_store.save(Reel(prompt="my take", mode="voiceover", edit=Edit(source="as_v", words=words),
                                         assets=[Asset(id="as_v", kind="audio", role="source", path="media/v.m4a")]))
    data, _ = lab.rules_draft(FAST, LOOK, {"words_per_sec": 3.0}, style_id=f"my-{src.id[-8:]}")
    item = lab.lab_store.save(lab.LabStyle(rights=True, recipe=lab.to_yaml(data), scan=FAST, look=LOOK,
                                           style_id=data["id"], status="drafted"))
    renders = iter([{**FAST, "typical_shot": 2.4, "cuts_per_10s": 3.0}, FAST])
    planned = []

    async def fake_render(reel, lab_item, recipe, label):
        planned.append((len(reel.edit.lines), recipe.pace.line_words))
        project = store_mod.project_dir(reel.id)
        (project / "renders").mkdir(exist_ok=True)
        reel.video_path = str(project / "renders" / "x.mp4")
        Path(reel.video_path).write_bytes(b"mp4")
        store_mod.reel_store.save(reel)  # like the real render step
        found = scan_mod.Scan(**{**next(renders), "shots": [1.2] * 10})
        return reel, found, LOOK

    monkeypatch.setattr(lab, "_render_and_scan", fake_render)
    done = await lab.try_style(item.id, src.id)
    assert done.status == "ready", done.error
    assert len(done.tries) == 2 and done.tries[1]["revision"]
    assert planned[1][1] < planned[0][1]                       # the revision shortened the lines
    assert done.tries[0]["video"] != done.tries[1]["video"]    # each try keeps its own render
    assert done.tries[1]["match"]["within_pace"]
    hidden = store_mod.reel_store.get(done.tries[0]["reel_id"])
    assert hidden.lab == item.id and hidden.style == item.style_id
    from orchestrator.studio.api import list_reels

    assert all(r.id != hidden.id for r in await list_reels(limit=200))
    lab.lab_store.delete(item.id)


# ------------------------------------------------------------------ saving and the API

def test_saved_style_joins_the_pickers_with_its_skin():
    from orchestrator.studio import lab
    from orchestrator.studio.styles import STYLES, get_style, is_style, list_styles

    data, _ = lab.rules_draft(FAST, LOOK, {}, style_id="my-save0001")
    item = lab.lab_store.save(lab.LabStyle(rights=True, recipe=lab.to_yaml(data), style_id="my-save0001",
                                           status="ready"))
    assert is_style("my-save0001") and not is_style("my-nothere1")
    assert "my-save0001" not in [s["id"] for s in list_styles()]          # drafts are not in the pickers
    saved = lab.save_style(item, "Night shift")
    first = list_styles()[0]
    assert first["id"] == "my-save0001" and first["mine"] and first["name"] == "Night shift"
    assert get_style("my-save0001")["colors"] == STYLES[data["skin"]]["colors"]
    assert saved.status == "saved"
    lab.lab_store.delete(item.id)


def test_hand_edits_are_validated_and_keep_the_id():
    from orchestrator.studio import lab
    from orchestrator.studio.recipes import RecipeError

    data, _ = lab.rules_draft(FAST, LOOK, {}, style_id="my-edit0001")
    item = lab.lab_store.save(lab.LabStyle(rights=True, recipe=lab.to_yaml(data), style_id="my-edit0001"))
    edited = lab.set_recipe(item, lab.to_yaml({**data, "id": "kinetic", "name": "Mine now"}))
    assert edited.name == "Mine now" and "id: my-edit0001" in edited.recipe
    with pytest.raises(RecipeError):
        lab.set_recipe(item, lab.to_yaml({**data, "grade": "rainbow"}))
    lab.lab_store.delete(item.id)


def test_lab_api_needs_rights_and_serves_only_signed_images(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from orchestrator import worker
    from orchestrator.main import app
    from orchestrator.studio.lab import lab_dir, lab_store

    queued = []
    monkeypatch.setattr(worker.lab_learn_job, "delay", lambda *a: queued.append(a))
    client = TestClient(app)
    files = {"file": ("ref.mp4", b"\x00" * 64, "video/mp4")}
    assert client.post("/v1/studio/lab", files=files, data={"rights": "false"}).status_code == 422
    r = client.post("/v1/studio/lab", files=files, data={"rights": "true", "name": "Mine"})
    assert r.status_code == 200 and queued and Path(queued[0][1]).is_file()
    item = r.json()
    assert item["name"] == "Mine" and item["status"] == "scanning" and item["info"] is None
    sheet = lab_dir(item["id"]) / "sheet.jpg"
    sheet.write_bytes(b"\xff\xd8jpg")
    (lab_dir(item["id"]) / "notes.json").write_text("{}")
    base = f"/studio-media/lab/{item['id']}"
    assert client.get(f"{base}/{item['media_token']}/sheet.jpg").status_code == 200
    assert client.get(f"{base}/wrong/sheet.jpg").status_code == 404
    assert client.get(f"{base}/{item['media_token']}/notes.json").status_code == 404
    assert client.get(f"{base}/{item['media_token']}/../../x.jpg").status_code == 404
    assert client.post(f"/v1/studio/lab/{item['id']}/try", json={}).status_code == 409   # still scanning
    lab_store.delete(item["id"])
    assert client.get(f"/v1/studio/lab/{item['id']}").status_code == 404
