"""Sample reels that exercise every block, for snapshot tests and the block gallery.

Media is generated with ffmpeg (test patterns, a sine tone), so nothing here comes from a real creator.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from orchestrator.studio.schemas import Asset, Edit, Line, Reel, Scene, Word

SPEECH = ("Here is the thing nobody tells you about growth. Most people post every day and still stay at zero. "
          "I went from 300 to 48000 followers in 90 days. Three things changed: hooks, pace and proof. "
          "First, open with the result, not the backstory. Second, cut every pause you would skip yourself. "
          "Third, show the receipts on screen. This is the bit everyone gets wrong. "
          "Comment GROWTH and I will send you the checklist.")


def words(text: str = SPEECH, rate: float = 0.34) -> list[Word]:
    out, t = [], 0.2
    for token in text.split():
        dur = rate * (0.7 + min(len(token), 10) / 14)
        out.append(Word(text=token, start=round(t, 3), end=round(t + dur, 3)))
        t += dur + (0.45 if token.endswith((".", ":")) else 0.06)
    return out


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def make_media(project: Path, seconds: float, write: bool = True) -> dict[str, Asset]:
    """A speaker stand-in (moving test pattern + tone), four stills and one clip for B-roll.

    With write=False only the asset records are made (enough to build the HTML).
    """
    media = project / "media"
    if write:
        media.mkdir(parents=True, exist_ok=True)
        if not shutil.which("ffmpeg"):
            raise RuntimeError("ffmpeg is needed for block fixtures")
    src = media / "source.mp4"
    if write and not src.exists():
        _ff("-f", "lavfi", "-i", f"testsrc2=size=1080x1920:rate=30:duration={seconds:.2f}",
            "-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds:.2f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-c:a", "aac", "-shortest", str(src))
    assets = {"source": Asset(id="as_src", kind="video", role="source", name="source.mp4", path="media/source.mp4",
                              duration=seconds, width=1080, height=1920, has_audio=True)}
    colours = ["0x2a6f97", "0xc8553d", "0x588157", "0x8e7dbe"]
    for n, colour in enumerate(colours):
        img = media / f"still{n}.jpg"
        if write and not img.exists():
            _ff("-f", "lavfi", "-i", f"color=c={colour}:size=1080x1350", "-f", "lavfi", "-i",
                "testsrc=size=540x540:rate=1", "-filter_complex", "[0][1]overlay=270:405", "-frames:v", "1", str(img))
        assets[f"still{n}"] = Asset(id=f"as_img{n}", kind="image", role="broll", name=img.name,
                                    path=f"media/{img.name}", width=1080, height=1350)
    clip = media / "clip.mp4"
    if write and not clip.exists():
        _ff("-f", "lavfi", "-i", "mandelbrot=size=1080x1920:rate=30", "-t", "4", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(clip))
    assets["clip"] = Asset(id="as_clip", kind="video", role="broll", name="clip.mp4", path="media/clip.mp4",
                           duration=4.0, width=1080, height=1920)
    return assets


def sentence_spans(ws: list[Word], ends: tuple[str, ...] = (".", ":")) -> list[tuple[int, int]]:
    spans, start = [], 0
    for i, w in enumerate(ws):
        if w.text.endswith(ends) or i == len(ws) - 1:
            spans.append((start, i))
            start = i + 1
    return spans


def classic_reel(project: Path, *, face: bool = True, write: bool = True) -> Reel:
    """One line per sentence, walking through the six classic layouts (and every camera move)."""
    ws = words()
    secs = ws[-1].end + 0.5
    a = make_media(project, secs, write)
    spans = sentence_spans(ws)
    plan = (["face", "popin", "split", "pip", "broll", "explainer", "popin", "face", "split"] if face else
            ["explainer", "broll", "explainer", "broll", "explainer", "explainer", "broll", "explainer", "explainer"])
    cams = ["push", "punch", "hold", "hold", "hold", "hold", "pull", "punch", "hold"]
    cards = [
        None,
        Scene(kind="stat", kicker="In 90 days", headline="300 to 48000 followers", highlight="48000", stat="48K"),
        Scene(kind="list", kicker="What changed", headline="Three things", items=["Hooks", "Pace", "Proof"]),
        Scene(kind="point", kicker="Step 1", headline="Open with the result", highlight="result"),
        None,
        Scene(kind="point", kicker="Step 3", headline="Show the receipts", highlight="receipts",
              body="Numbers on screen beat claims."),
        Scene(kind="hook", headline="Everyone gets this wrong", highlight="wrong"),
        None,
        Scene(kind="cta", headline="Comment GROWTH", highlight="GROWTH"),
    ]
    broll = {3: "as_img1", 4: "as_clip" if face else "as_img0", 1: "as_img2" if not face else ""}
    lines = []
    for k, (first, last) in enumerate(spans):
        layout = plan[k % len(plan)]
        card = cards[k % len(cards)]
        if layout in ("popin", "split", "pip", "explainer") and card is None:
            card = Scene(kind="point", headline=" ".join(w.text for w in ws[first:first + 5]))
        if layout in ("face", "broll"):
            card = None
        cam = cams[k % len(cams)] if face else "hold"
        zoom = max(range(first, last + 1), key=lambda i: len(ws[i].text)) if cam == "punch" else -1
        lines.append(Line(id=f"ln_{k}", first=first, last=last, layout=layout, camera=cam, card=card,
                          broll=broll.get(k, "") if layout in ("broll", "pip") else "", zoom_word=zoom))
    assets = [a["still0"], a["still1"], a["still2"], a["still3"], a["clip"]]
    if face:
        assets.insert(0, a["source"])
    edit = Edit(source="as_src" if face else "", words=ws, lines=lines, caption="bold", grade="clean", sfx=True)
    return Reel(id="reel_fixture" + ("face" if face else "noface"), prompt="Block fixture", style="kinetic",
                mode="talking_head" if face else "broll", edit=edit, assets=assets)


GALLERY = [  # (sentence, frame with a speaker, frame without, card, hit block, hit word, hit text)
    ("Hi, I am Asha and I grow small brands.", "face", "quote",
     Scene(kind="point", kicker="Asha Rao, growth coach", headline="I grow small brands", highlight="grow"),
     "lowerthird", "Hi,", "Asha Rao | Growth coach"),
    ("Here is what that looks like.", "wall", "wall", None, "", "", ""),
    ("We went from 300 to 48000 followers.", "face", "broll", None, "counter", "48000", ""),
    ("Before and after: 300 then 48000.", "bars", "bars",
     Scene(kind="stat", kicker="Followers", headline="90 days of hooks", items=["Before: 300", "After: 48000"]),
     "", "", ""),
    ("Three things changed: hooks, pace and proof.", "stack", "stack",
     Scene(kind="list", headline="Three things", items=["Hooks that open with the result", "Pace with no dead air",
                                                         "Proof on screen"]), "", "", ""),
    ("My friend asked me why nobody watches.", "chat", "chat",
     Scene(kind="point", kicker="Sam", headline="Why nobody watches",
           items=["why does nobody watch my reels?", "you open with the backstory", "so what do I open with?",
                  "the result. always."]), "", "", ""),
    ("Most people never cut the pauses.", "face", "broll", None, "bigword", "pauses.", ""),
    ("Run the numbers and it adds up.", "typer", "typer",
     Scene(kind="list", headline="elio stats --last-90-days", items=["48,000 followers", "2.1M views", "31 reels"]),
     "", "", ""),
    ("Everyone gets this wrong.", "quote", "quote",
     Scene(kind="point", kicker="every creator, at first", headline="Everyone gets this wrong", highlight="wrong"),
     "", "", ""),
    ("Comment GROWTH and I will send it.", "face", "explainer",
     Scene(kind="cta", headline="Comment GROWTH", highlight="GROWTH"), "flash", "GROWTH", ""),
]


def gallery_reel(project: Path, *, face: bool = True, write: bool = True) -> Reel:
    """One line per new block (six frames, four hits), in both talking-head and faceless form."""
    ws = words(" ".join(g[0] for g in GALLERY), rate=0.36)
    a = make_media(project, ws[-1].end + 0.5, write)
    lines = []
    for k, ((first, last), (_, with_face, without, card, hit, hit_word, hit_text)) in enumerate(
            zip(sentence_spans(ws, (".",)), GALLERY)):
        layout = with_face if face else without
        broll, media = "", []
        if layout == "wall":
            broll, media = "as_img0", ["as_img1", "as_img2", "as_img3"]
        elif layout == "broll":
            broll = "as_img2" if k == 2 else "as_clip"
        hits = []
        if hit:
            idx = next(i for i in range(first, last + 1) if ws[i].text == hit_word)
            hits.append({"block": hit, "word": idx, "text": hit_text})
        lines.append(Line(id=f"g_{k}", first=first, last=last, layout=layout, camera="push" if face else "hold",
                          card=card if layout not in ("face", "broll") else None, broll=broll, media=media,
                          hits=hits))
    assets = [a["still0"], a["still1"], a["still2"], a["still3"], a["clip"]]
    if face:
        assets.insert(0, a["source"])
    edit = Edit(source="as_src" if face else "", words=ws, lines=lines, caption="bold", grade="clean", sfx=True)
    return Reel(id="reel_gallery" + ("face" if face else "noface"), prompt="Block gallery", style="kinetic",
                mode="talking_head" if face else "broll", edit=edit, assets=assets)


def moments(reel: Reel, tl) -> list[tuple[str, float]]:
    """The instant that shows each block at its best: a hit just after it lands, a frame once it has built."""
    out = []
    for line, span in zip(reel.edit.lines, tl.line_spans):
        if span is None:
            continue
        ls, le = span
        for hit in line.hits:
            if hit.word in tl.word_times:
                at = tl.word_times[hit.word][0]
                out.append((hit.block, round(min(at + {"flash": 0.03, "bigword": 0.3}.get(hit.block, 0.6), le - 0.05), 2)))
        if not line.hits or line.layout != "face":
            out.append((line.layout, round(le - 0.3, 2)))
    return out
