"""The page a look draws on: speaker framing around the real face, a cut-out layer, graphics and captions.

Layers, bottom to top: backdrop, `under`, the footage (#cam), `mid`, the cut-out speaker (#cut), `over`, captions.
Text can therefore sit behind the speaker's head. Without a cut-out (not a Mac, or a very long video) a look gets
the plain footage and keeps text clear of the head instead.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from orchestrator.studio import icons
from orchestrator.studio.blocks import get_block
from orchestrator.studio.blocks.base import Block, Ctx, Out, enter, esc, js, media_el
from orchestrator.studio.schemas import Asset, Edit, Line, Reel, Scene

W, H = 1080, 1920
LAYOUTS = ("face", "popin", "split", "pip", "broll", "explainer")
LOWEST = 1600  # captions end above the platform's own buttons and text
FULL = (0, 0, W, H)
STOP = frozenset("a an the and or but so if of to in on at by for from with as is am are was were be been i im ive you your we our he she "
                 "it its they them this that these those there here my me us his her do does did have has had not very really just "
                 "also too then than when what who how why which while about into over all some any can could will would should "
                 "going know get got go up out off him their yeah okay ok know because every each at by "
                 "youre weve theyre theres thats dont didnt cant wont isnt lets were hes shes whats ive ill id one two way thing things "
                 "three four five six seven eight nine ten "
                 "hai hain ka ki ke ko se mein main aur ye yeh wo woh bhi toh to ne par pe kya".split())
LIMP = frozenset("gets getting got keep keeps kept make makes made take takes took comes goes went puts lets works needs wants becomes says means seems uses acts "
                 "holds stays gives like only never always even still".split())  # weak at the end of a headline
_ORDINAL = ("first second third fourth fifth sixth firstly secondly thirdly next finally lastly last "
                    "pehla pehli pehle doosra doosri dusra teesra teesri tisra chautha aakhri पहला पहली पहले दूसरा दूसरी तीसरा तीसरी चौथा आखिरी")


def bare(text: str) -> str:
    return re.sub(r"[^\w]", "", text).lower()


ORDINAL = frozenset(bare(w) for w in _ORDINAL.split())  # bare() drops Devanagari vowel signs, so both sides go through it


def clean(text: str) -> str:
    return text.strip(" ,.;:!?\"“”…।")


def fit(text: str, width: float, most: int, least: int = 40, wide: float = 0.6) -> int:
    """The largest font size at which `text` fits on one line of `width` (`wide`: average letter width in ems)."""
    return int(max(least, min(most, width / (wide * max(len(text), 1)))))


@dataclass
class Said:
    i: int
    text: str
    start: float
    end: float


@dataclass
class Spot:
    """The speaker placed on the frame."""
    x: float
    y: float
    s: float
    cx: float
    cy: float
    fh: float  # face height in px

    @property
    def chin(self) -> float:
        return self.cy + self.fh * 0.6

    @property
    def crown(self) -> float:  # top of the hair
        return self.cy - self.fh * 0.86


@dataclass
class Shot:
    cam: Optional[Spot] = None  # the footage; None = hidden
    cut: Optional[Spot] = None  # the cut-out speaker; None = hidden
    rect: tuple = FULL  # what of the footage shows: left, top, width, height
    radius: int = 0
    cut_rect: tuple = FULL
    move: float = 0.0  # seconds to glide here; 0 = a hard cut
    cap_y: Optional[float] = None  # top of the captions; None = under the chin
    spelled: bool = False  # the picture already writes out every word, so no captions
    blur: bool = False  # footage as a soft dark backdrop
    zoom: bool = True  # the line's camera move applies


@dataclass
class L:
    """One storyboard line as a look sees it."""
    n: int
    start: float
    end: float
    words: list[Said]
    line: Line
    key: Said  # the word that matters most
    phrase: str  # that word with the words that belong to it
    layout: str
    image: Optional[Asset]
    items: list[str]
    stat: str
    who: int = 0  # which character says it

    @property
    def dur(self) -> float:
        return self.end - self.start

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    def icon(self) -> str:
        """The icon for what is being said, near the key word first."""
        counts = len(self.words) > 1 and (bare(self.words[0].text) in ORDINAL or bare(self.words[0].text) == "then")  # "First, move it": not a medal
        near = sorted(self.words[counts:], key=lambda w: abs(w.i - self.key.i))
        return next((name for w in near if (name := icons.find(w.text))), "")

    def when(self, name: str) -> float:
        """When the word an icon stands for is said."""
        return next((w.start for w in self.words if icons.find(w.text) == name), self.key.start)


def weight(word: Said) -> tuple:
    b = bare(word.text)
    long = len(clean(word.text)) > 2  # not of b: bare() drops the vowel signs that make up much of a Hindi word
    return bool(re.search(r"\d", b)), b not in STOP and b not in ORDINAL and long, bool(icons.find(b)), len(b)


def key_word(words: list[Said]) -> Said:
    return max(words, key=weight)


def phrase_around(words: list[Said], key: Said, most: int = 3) -> str:
    """The key word plus its neighbours in the same clause: "global perspective", not a cut-off sentence."""
    at = words.index(key)
    lo = hi = at
    while hi - lo + 1 < most and hi + 1 < len(words) and not re.search(r"[,.;:!?।]$", words[hi].text) \
            and bare(words[hi + 1].text) not in STOP:
        hi += 1
    while hi - lo + 1 < most and lo > 0 and not re.search(r"[,.;:!?।]$", words[lo - 1].text) \
            and bare(words[lo - 1].text) not in STOP:
        lo -= 1
    while hi > at and bare(words[hi].text) in LIMP:  # "idea gets" says no more than "idea"
        hi -= 1
    for k in range(lo - 1, max(lo - 4, -1), -1):  # "not the problem": without its "not" it would say the opposite
        if re.search(r"[,.;:!?।]$", words[k].text):
            break
        if re.search(r"^(not|no|never|without|cannot)$|n['’]t$", clean(words[k].text).lower()):
            lo = k
            break
    if hi + 1 < len(words) and not re.search(r"[,.;:!?।]$", words[hi].text) and clean(words[hi + 1].text).lower() in ("nahi", "nahin", "नहीं"):
        hi += 1
    return clean(" ".join(w.text for w in words[lo:hi + 1]))


def spoken(words: list, line: Line) -> list[Said]:
    return [Said(i, words[i].text, words[i].start, words[i].end) for i in range(line.first, line.last + 1) if not words[i].filler] \
        or [Said(line.first, words[line.first].text, words[line.first].start, words[line.first].end)]


def numbered(said: list[Said]) -> list[Said]:
    """The point itself when a line counts one off: "First, open every tap and test it" gives "open every tap"."""
    if len(said) < 3 or bare(said[0].text) not in ORDINAL:
        return []
    point: list[Said] = []
    for w in said[1:5]:
        point.append(w)
        if re.search(r"[,.;:!?।]$", w.text):
            break
    while point and bare(point[-1].text) in STOP:
        point.pop()
    return point


def look_card(words: list, line: Line) -> Scene:
    """What a look writes for a line: its key phrase, plus the figure or the list when one is spoken."""
    from orchestrator.studio.edit import make_card

    said = spoken(words, line)
    full = make_card(" ".join(w.text for w in said), 1)
    point = numbered(said)
    key = key_word(point or said)
    return Scene(kind=full.kind if full.items or full.stat else "point", headline=clean(" ".join(w.text for w in point)) or phrase_around(said, key), highlight=clean(key.text),
                 items=full.items, stat=full.stat, voiceover=full.voiceover)


@dataclass
class Stage:
    edit: Edit
    ratio: float  # footage width / height
    face: list[float]
    has_cut: bool
    total: float
    accent: str
    seated: bool = False  # a 3D character behind a desk: the cut-out stops short of the frame's bottom
    lines: list[L] = field(default_factory=list)
    under: list[str] = field(default_factory=list)
    mid: list[str] = field(default_factory=list)
    out: Out = field(default_factory=Out)
    _n: int = 0

    # ---------------------------------------------------------------- the speaker

    def put(self, cx: float, cy: float, fh: float, rect: tuple = FULL, *, cut: bool = False) -> Spot:
        """Place the footage so the face lands at (cx, cy) with height fh, as nearly as the footage allows."""
        fx, fy, share = self.face
        s = fh / (share * H)
        left, top, w, h = rect
        if not cut:
            s = max(s, w / (H * self.ratio), h / H)
        vw, vh = H * self.ratio * s, H * s
        x, y = cx - fx * vw, cy - fy * vh
        if cut:
            y = max(y, top + h - vh)  # the body never ends in mid-air
            if vw >= w:
                x = min(max(x, left + w - vw), left)
        else:
            x, y = min(max(x, left + w - vw), left), min(max(y, top + h - vh), top)
        return Spot(x, y, s, x + fx * vw, y + fy * vh, share * vh)

    def stand(self, cx: float, cy: float, fh: float) -> Spot:
        """The cut-out speaker, big enough that captions fit on their chest below the chin."""
        spot = self.put(cx, cy, fh, cut=True)
        while spot.chin > 1470 and fh < 900:
            fh *= 1.05
            spot = self.put(cx, cy, fh, cut=True)
        return spot

    def near(self, spot: Spot, grow: float, rect: tuple = FULL, *, cut: bool = False) -> Spot:
        return self.put(spot.cx, spot.cy, spot.fh * grow, rect, cut=cut)

    # ---------------------------------------------------------------- drawing

    def uid(self) -> str:
        self._n += 1
        return f"k{self._n}"

    def clip(self, layer: str, cls: str, start: float, end: float, inner: str, style: str = "") -> str:
        """Put markup on a layer (under | mid | over) for a stretch of time; returns its id."""
        i = self.uid()
        html = (f'<div id="{i}" class="clip {cls}" style="{style}" data-start="{start:.3f}" '
                f'data-duration="{max(end - start, 0.1):.3f}" data-track-index="{ {"under": 1, "mid": 3, "over": 5}[layer] }">{inner}</div>')
        {"under": self.under, "mid": self.mid, "over": self.out.over}[layer].append(html)
        return i

    def tw(self, code: str) -> None:
        self.out.tweens.append(code)

    def enter(self, sel: str, start: str, end: str, at: float) -> None:
        enter(self.out, sel, start, end, at)

    def drift(self, sel: str, start: str, end: str, a: float, b: float) -> None:
        self.tw(f'tl.fromTo("{sel}", {{{start}}}, {{{end}, duration: {max(b - a, 0.1):.3f}, ease: "none", immediateRender: false}}, {a:.3f});')

    def leave(self, sel: str, to: str, at: float) -> None:
        self.tw(f'tl.to("{sel}", {{{to}, duration: 0.2, ease: "power2.in"}}, {at:.3f});')

    def sound(self, name: str, at: float) -> None:
        self.out.sfx.append((name, at))

    def picture(self, asset: Asset, start: float, end: float, extra: str = "") -> str:
        """A creator's clip or photo filling its parent."""
        i = self.uid()
        if asset.kind == "image":
            self.drift(f"#{i}", "scale: 1.02", "scale: 1.1", start, end)
        return media_el(asset, start, end - start, "pic", i, extra)


class Look:
    id = ""
    fonts: tuple = ()
    colors: dict = {}
    css = ""
    caption_words = 3
    needs_cut = False

    def backdrop(self, st: Stage) -> str:
        return ""

    def shot(self, st: Stage, ln: L) -> Shot:
        raise NotImplementedError

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        raise NotImplementedError

    # shared pieces ------------------------------------------------------------

    def face_shot(self, st: Stage, ln: L, sizes: tuple = (430, 520, 470)) -> Shot:
        """Full-frame speaker; the framing steps closer or wider from line to line, like a second camera."""
        spot = st.put(540, 760, sizes[ln.n % len(sizes)])
        return Shot(cam=spot)

    def full_picture(self, st: Stage, ln: L) -> Shot:
        st.clip("over", "full", ln.start, ln.end, st.picture(ln.image, ln.start, ln.end))
        return Shot(cam=st.put(540, 760, 470), cap_y=1180, zoom=False)


def _shot_js(st: Stage, sh: Shot, ln: L) -> None:
    left, top, w, h = sh.rect
    at, d = ln.start, sh.move if ln.start > 0 else 0.0
    ease = f'duration: {d:.2f}, ease: "power3.inOut"'
    for name, spot, rect in (("cam", sh.cam, sh.rect), ("cut", sh.cut, sh.cut_rect)):
        if name == "cut" and not st.has_cut:
            continue
        st.tw(f'tl.set("#{name}", {{autoAlpha: {1 if spot else 0}}}, {at:.3f});')
        if not spot:
            continue
        l, t, rw, rh = rect
        radius = sh.radius if name == "cam" else 0
        st.tw(f'tl.to("#{name}", {{clipPath: "inset({t}px {W - l - rw}px {H - t - rh}px {l}px round {radius}px)", {ease}}}, {at:.3f});')
        st.tw(f'tl.to("#{name} .fit", {{x: {spot.x:.1f}, y: {spot.y:.1f}, scale: {spot.s:.4f}, {ease}}}, {at:.3f});')
        if name == "cam":
            st.tw(f'tl.set("#kick", {{filter: "{"blur(60px) brightness(0.42)" if sh.blur else "none"}", scale: {1.35 if sh.blur else 1}}}, {at:.3f});')
        if not sh.zoom or (name == "cam" and sh.blur):
            continue
        a, b = at + d, ln.end
        move, is_cut = ln.line.camera, name == "cut"

        def to(target: Spot, when: float, secs: float, how: str) -> None:
            st.tw(f'tl.to("#{name} .fit", {{x: {target.x:.1f}, y: {target.y:.1f}, scale: {target.s:.4f}, '
                  f'duration: {secs:.3f}, ease: "{how}"}}, {when:.3f});')

        if move in ("push", "pull") and b - a > 0.4:
            far = st.near(spot, 1.07, rect, cut=is_cut)
            if move == "pull":
                st.tw(f'tl.set("#{name} .fit", {{x: {far.x:.1f}, y: {far.y:.1f}, scale: {far.s:.4f}}}, {a:.3f});')
            to(far if move == "push" else spot, a + 0.01, b - a - 0.02, "none")
        elif move == "punch":
            word = next((w for w in ln.words if w.i == ln.line.zoom_word), ln.key)
            if b - word.start > 0.35:
                to(st.near(spot, 1.13, rect, cut=is_cut), max(word.start, a + 0.02), 0.1, "power3.out")
                if name == "cam" or not sh.cam:
                    st.sound("tick", word.start)


def build_look_html(reel: Reel, look: Look, *, source_duration: float, preview: bool = False):
    from orchestrator.studio import footage
    from orchestrator.studio.composition import FPS, GSAP_SRC, MIN_CAPTION_SEC
    from orchestrator.studio.edit import build_timeline, meet_turns
    from orchestrator.studio.media import SFX
    from orchestrator.studio.music import tags as music_tags
    from orchestrator.studio.recipes import get_recipe

    edit = reel.edit
    if edit is None:
        raise ValueError("This video has no edit yet")
    tl = build_timeline(edit, source_duration)
    if tl.total <= 0:
        raise ValueError("Everything is cut. Restore some words in Trim.")
    source = next((a for a in reel.assets if a.id == edit.source), None)
    if source is None:
        raise ValueError("The video this edit was made from is missing.")
    if source.role == "take":
        meet_turns(edit, tl)
    colors = {**look.colors, **({"accent": edit.accent} if edit.accent else {})}
    st = Stage(edit=edit, ratio=(source.width or 1080) / (source.height or 1920), face=source.face or [0.5, 0.38, 0.27],
               has_cut=bool(source.cutout), seated=source.role == "take" and bool(source.face) and source.face[2] > 0.26, total=tl.total, accent=colors["accent"])
    by_id = {a.id: a for a in reel.assets}

    for line, span in zip(edit.lines, tl.line_spans):
        words = [Said(i, edit.words[i].text, *tl.word_times[i]) for i in range(line.first, line.last + 1) if i in tl.word_times]
        if span is None or not words:
            continue
        key = key_word(words)
        card = line.card
        image = footage.clip_for(by_id.get(line.broll), line)
        layout = line.layout if line.layout in LAYOUTS else ("broll" if line.layout == "wall" else "explainer")
        if layout == "broll" and image is None:
            layout = "face"
        phrase = clean(card.headline) if card and card.headline else phrase_around(words, key)
        st.lines.append(L(n=len(st.lines), start=span[0], end=span[1], words=words, line=line, key=key, phrase=phrase,
                          layout=layout, image=image, items=list(card.items) if card else [], stat=card.stat if card else "", who=card.speaker if card else 0))
    for a, b in zip(st.lines, st.lines[1:]):
        a.end = max(a.end, b.start)  # a line's picture holds until the next line starts
    if st.lines:
        st.lines[-1].end = tl.total

    back = look.backdrop(st)
    shots: list[Shot] = []
    used_hits: list[str] = []
    for ln in st.lines:
        sh = look.shot(st, ln)
        shots.append(sh)
        _shot_js(st, sh, ln)
        ctx = Ctx(oid=f"o{ln.n}", ls=ln.start, le=ln.end, line=ln.line, card=ln.line.card, inner="", has_face=True, broll=ln.image,
                  media=[], motion="", words=edit.words, word_times=tl.word_times)
        for h, hit in enumerate(ln.line.hits):  # effects the creator put on a word
            word = next((w for w in ln.words if w.i == hit.word), ln.words[0] if hit.word < 0 else None)
            block = get_block(hit.block)
            if word is None or ln.end - word.start < 0.3 or (block.usable.__func__ is not Block.usable and not block.usable(ctx)):
                continue
            block.fire(ctx, st.out, hid=f"h{ln.n}_{h}", at=word.start, until=ln.end, text=hit.text or word.text)
            if hit.block not in used_hits:
                used_hits.append(hit.block)

    # captions
    if edit.caption != "none":
        groups = footage._caption_groups(edit, tl)
        n = 0
        for g, (group, line_end) in enumerate(groups):
            start, end = group[0][1], group[-1][2]
            limit = groups[g + 1][0][0][1] if g + 1 < len(groups) else tl.total
            end = min(max(end + 0.12, start + MIN_CAPTION_SEC), limit)
            while n + 1 < len(st.lines) and st.lines[n + 1].start <= start + 0.01:
                n += 1
            ln, sh = st.lines[n], shots[n]
            if sh.spelled and edit.caption != "style":  # the style's own captions handle this themselves
                continue
            first = min(ln.words, key=lambda w: abs(w.start - start))
            words = [Said(first.i + k, t, a if g else 0.0, b) for k, (t, a, b) in enumerate(group)]  # the first frame has its words
            y = sh.cap_y
            if edit.caption_place:
                y = footage.CAPTION_Y[edit.caption_place]
            elif y is None:
                spot = sh.cut or sh.cam
                y = spot.chin + 40 if spot else 1180
                if y > LOWEST - 90:
                    y = LOWEST - 90 if not spot or spot.chin < LOWEST - 100 else max(spot.crown - 220, 200)
            if edit.caption == "style":
                look.caption(st, ln, words, end, y)
            else:
                _plain_caption(st, edit.caption, words, end, y)

    # the footage, once per layer
    media, cuts = [], []
    for n, seg in enumerate(tl.segments):
        attrs = (f'class="clip" data-start="{seg.start:.3f}" data-duration="{seg.duration:.3f}" '
                 f'data-media-start="{seg.media_start:.3f}" data-track-index=')
        media.append(f'<video id="seg{n}" {attrs}"0" src="{esc(source.path)}" data-has-audio="true" playsinline></video>')
        if st.has_cut and any(s.cut for s in shots):
            cuts.append(f'<video id="cut{n}" {attrs}"4" src="{esc(source.cutout)}" muted playsinline></video>')

    # sound
    audio: list[str] = []
    sound = get_recipe(reel.style).sound
    swap = {"whoosh": sound.layout_change, "pop": sound.card, "tick": sound.punch}
    if edit.sfx:
        seen: list[float] = []
        for name, at in sorted(((swap.get(a, a), t) for a, t in st.out.sfx), key=lambda s: s[1]):
            if name == "none" or at < 0.3 or any(abs(at - s) < 0.35 for s in seen) or at >= tl.total - 0.1:
                continue
            seen.append(at)
            audio.append(f'<audio id="sfx{len(seen)}" src="sfx/{name}.wav" data-start="{at:.3f}" '
                         f'data-duration="{min(SFX[name][1], tl.total - at):.3f}" '
                         f'data-volume="{ {"whoosh": 0.3, "pop": 0.4, "tick": 0.3, "riser": 0.35}[name] }" data-track-index="8"></audio>')
    music = by_id.get(edit.music)
    audio.append(music_tags(music, tl.total, edit.music_volume, 9))

    names = dict.fromkeys([*look.fonts, "Helvetica Neue Bold", "Avenir Next Heavy", "Kohinoor Devanagari Bold"])
    faces = "\n      ".join(f"@font-face {{ font-family: '{n}'; src: local('{n}'); }}" for n in names)
    grade = footage.GRADE_FILTERS.get(edit.grade, "none")
    vw = H * st.ratio
    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <title>{esc(reel.prompt[:80])}</title>
    <script src="{GSAP_SRC}"></script>
    <style>
      {faces}
      :root {{ {" ".join(f"--{k.replace('_', '-')}: {v};" for k, v in colors.items())} --grade: {grade};
        --font-display: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; --font-body: 'Helvetica Neue Bold', 'Kohinoor Devanagari Bold', sans-serif; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: var(--bg); color: var(--ink); }}
      .clip {{ position: absolute; inset: 0; }}
      .layer {{ position: absolute; inset: 0; overflow: hidden; }}
      #cam {{ z-index: 2; }} #mid {{ z-index: 3; }} #cut {{ z-index: 4; }} #over {{ z-index: 5; }} #caps {{ z-index: 6; }}
      #under {{ z-index: 1; }} #kick {{ position: absolute; inset: 0; transform-origin: 50% 40%; }}
      .fit {{ position: absolute; left: 0; top: 0; width: {vw:.1f}px; height: {H}px; transform-origin: 0 0; }}
      .fit video {{ width: 100%; height: 100%; filter: {grade}; }}
      .pic {{ width: 100%; height: 100%; object-fit: cover; filter: {grade}; }}
      .full {{ overflow: hidden; }}
      .row {{ inset: auto; left: 60px; width: 960px; display: flex; flex-wrap: wrap; justify-content: center; align-items: baseline;
              gap: 6px 20px; text-align: center; }}
      .row span, .in {{ display: inline-block; }}
      .plain {{ font-family: var(--font-display); font-size: 70px; line-height: 1.12; color: #fff;
                text-shadow: 0 4px 0 rgba(0,0,0,.8), 0 0 26px rgba(0,0,0,.6); }}
      .plain.boxed {{ font-size: 54px; text-shadow: none; }}
      .plain.boxed .in {{ background: rgba(10,10,14,.82); padding: 12px 26px; border-radius: 20px; }}
      .plain.minimal {{ font: 46px/1.2 var(--font-body); text-shadow: 0 2px 14px rgba(0,0,0,.9); }}
      {"".join(get_block(h).css for h in used_hits)}
      {look.css}
      {f".cap-row > * {{ zoom: {edit.caption_size:g}; }}" if edit.caption_size != 1 else ""}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{tl.total:.3f}" data-width="{W}" data-height="{H}" data-fps="{FPS}">
      <div id="back" class="layer">{back}</div>
      <div id="under" class="layer">{"".join(st.under + st.out.under)}</div>
      <div id="cam" class="layer"><div id="kick"><div class="fit">{"".join(media)}</div></div></div>
      <div id="mid" class="layer">{"".join(st.mid)}</div>
      {f'<div id="cut" class="layer"><div class="fit">{"".join(cuts)}</div></div>' if cuts else ""}
      <div id="over" class="layer">{"".join(x for x in st.out.over if "cap-row" not in x)}</div>
      <div id="caps" class="layer">{"".join(x for x in st.out.over if "cap-row" in x)}</div>
      {"".join(audio)}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + t for t in st.out.tweens if cuts or '"#cut' not in t).lstrip()}
      tl.set({{}}, {{}}, {tl.total:.3f});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>{footage.PREVIEW_SHIM if preview else ""}
  </body>
</html>
"""
    return page, tl


def _plain_caption(st: Stage, preset: str, words: list[Said], end: float, y: float) -> None:
    """The caption looks that work on any style (Design & sound): bold, boxed, minimal, karaoke."""
    inner = "".join(f'<span id="c{w.i}">{esc(w.text)}</span> ' for w in words)
    if preset == "boxed":
        inner = f'<div class="in">{inner}</div>'
    st.clip("over", f"cap-row row plain {preset}", words[0].start, end, inner, f"top:{y:.0f}px")
    for w in words:
        if preset == "karaoke":
            st.enter(f"#c{w.i}", "opacity: 0, y: 16", "opacity: 1, y: 0, duration: 0.12", w.start)
        if preset != "minimal":
            st.tw(f'tl.set("#c{w.i}", {{color: {js(st.accent)}}}, {w.start:.3f});')
            st.tw(f'tl.set("#c{w.i}", {{color: "#ffffff"}}, {w.end:.3f});')
