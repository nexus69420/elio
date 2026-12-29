"""Looks that build a scene around the speaker: Top Stage, Paper Cut, Live Checklist, Glass Cards, Podcast Film."""
from __future__ import annotations

import random

from orchestrator.studio import icons
from orchestrator.studio.blocks.base import esc
from orchestrator.studio.looks.stage import FULL, H, STOP, W, L, Look, Said, Shot, Stage, bare, clean, fit
from orchestrator.studio.looks.styles_type import loudest


class TopStage(Look):
    id = "top-stage"
    fonts = ("Avenir Next Heavy", "Avenir Next Bold")
    colors = {"bg": "#fff4dc", "ink": "#1c1b22", "accent": "#ff5b2e", "second": "#2f6bff", "third": "#ffc52e"}
    caption_words = 3
    SEAM = 900
    css = """
      .ts { bottom: 1020px; overflow: hidden; background: var(--bg); color: var(--ink); font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.03em; }
      .ts.b { background: #dfe9ff; } .ts.c { background: #ffe0d2; }
      .ts::after { content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 12px; background: var(--ink); z-index: 9; }
      .ts .floor { position: absolute; left: 0; right: 0; bottom: 0; height: 200px; background: rgba(28,27,34,.08); }
      .ts .a { position: absolute; display: grid; place-items: center; }
      .ts .bar { position: absolute; bottom: 200px; width: 150px; border-radius: 22px 22px 0 0; transform-origin: 50% 100%; }
      .ts .t { position: absolute; left: 50px; width: 980px; text-align: center; white-space: nowrap; line-height: 1; }
      .ts .shadow { position: absolute; height: 36px; border-radius: 50%; background: rgba(28,27,34,.16); }
      .tsc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; font-size: 74px; line-height: 1; letter-spacing: -.02em; }
      .tsc .in { background: #15141a; color: #fff; padding: 22px 38px 26px; border-radius: 26px; box-shadow: 0 16px 0 rgba(0,0,0,.25); }
      .tsc .hot { color: var(--third); }"""

    def scene(self, st: Stage, ln: L) -> None:
        """Simple shapes act out the line: numbers grow bars, lists fill up, things said walk on and collide."""
        rnd = random.Random(ln.n * 7 + len(ln.text))
        a, b = ln.start, ln.end
        tint = ("", "b", "c")[ln.n % 3]
        named = [(ln.words[n].start, name) for n, name in icons.find_all([w.text for w in ln.words], 3)]
        parts, moves = ['<div class="floor"></div>'], []
        colours = ["var(--accent)", "var(--second)", "var(--third)"]
        if ln.image:
            parts = [f'<div class="a" style="inset:0">{st.picture(ln.image, a, b)}</div>']
        elif ln.stat:
            heights = [150, 210, 290, 400, 520]
            for n, h in enumerate(heights):
                parts.append(f'<div class="bar b{n}" style="left:{90 + n * 185}px;height:{h}px;background:{colours[0] if n == 4 else "rgba(28,27,34,.18)"}"></div>')
                moves.append((f".b{n}", "scaleY: 0", 'scaleY: 1, duration: .4, ease: "back.out(1.6)"', a + 0.05 + n * 0.08))
            parts.append(f'<div class="t num" style="top:180px;left:40px;text-align:left;font-size:{fit(ln.stat, 640, 290, 110, .62)}px;color:var(--ink)">{esc(ln.stat)}</div>')
            moves.append((".num", "scale: .2, opacity: 0", 'scale: 1, opacity: 1, duration: .3, ease: "back.out(2)"', max(a + .05, ln.key.start)))
        elif len(ln.items) >= 2:
            for n, item in enumerate(ln.items[:4]):
                said = next((w.start for w in ln.words if bare(w.text) == bare(item.split()[0])), a + n * ln.dur / 5)
                parts.append(f'<div class="a i{n}" style="left:70px;width:940px;top:{120 + n * 165}px;height:140px;border-radius:30px;background:#fff;justify-content:start;'
                             f'grid-auto-flow:column;gap:30px;padding:0 30px;font-size:{fit(item, 740, 68, 40)}px;box-shadow:0 12px 0 rgba(28,27,34,.12)">'
                             f'<span style="display:grid;place-items:center;width:84px;height:84px;border-radius:50%;background:{colours[n % 3]};color:#fff">{icons.svg("check", 54, 3.4)}</span>{esc(item)}</div>')
                moves.append((f".i{n}", "x: 1100, rotation: 6", 'x: 0, rotation: 0, duration: .4, ease: "back.out(1.3)"', max(a + .03, said - .05)))
        elif named:
            slots = {1: [(350, 380)], 2: [(120, 350), (610, 350)], 3: [(60, 300), (390, 300), (720, 300)]}[len(named)]
            for n, ((at, name), (x, size)) in enumerate(zip(named, slots)):
                y = 690 - size
                parts.append(f'<div class="shadow s{n}" style="left:{x + size * .1:.0f}px;width:{size * .8:.0f}px;top:{y + size - 14}px"></div>'
                             f'<div class="a o{n}" style="left:{x}px;top:{y}px;width:{size}px;height:{size}px;border-radius:{size * (.5 if n % 2 else .28):.0f}px;background:{colours[(n + ln.n) % 3]};color:#fff">'
                             f'{icons.svg(name, int(size * .58), 1.9)}</div>')
                at = max(a + 0.03, at - 0.08) if n else a
                moves.append((f".s{n}", "opacity: 0", "opacity: 1, duration: .2", at + .15 if a or n else 0))
                moves.append((f".o{n}", f"y: -900, rotation: {rnd.choice((-40, 40))}", 'y: 0, rotation: 0, duration: .55, ease: "bounce.out"', at))
                st.sound("pop", at + 0.2)
                if n:  # the newcomer lands and the one before hops aside
                    st.tw(f'tl.to("#LAST .o{n - 1}", {{y: -70, rotation: -8, duration: .14, yoyo: true, repeat: 1, ease: "power2.out"}}, {at + .2:.3f});')
            size = fit(ln.phrase, 960, 130, 56, .62)
            parts.append(f'<div class="t cap" style="top:{190 - size // 2}px;font-size:{size}px">{esc(ln.phrase)}</div>')
            moves.append((".cap", "scale: .7, opacity: 0", 'scale: 1, opacity: 1, duration: .25, ease: "back.out(2)"', max(a + .02, ln.key.start - .1) if a else 0))
        else:  # no picture for it: the words themselves are the objects
            y, words = 0, [w for w in ln.phrase.split()][:3]
            sizes = [fit(w, 960, 300 if len(words) == 1 else 250 if len(words) == 2 else 190, 90, .62) for w in words]
            y = (800 - sum(sizes)) / 2
            for n, (word, size) in enumerate(zip(words, sizes)):
                key = bare(word) == bare(ln.key.text)
                parts.append(f'<div class="t o{n}" style="top:{y:.0f}px;font-size:{size}px;color:{"var(--accent)" if key else "var(--ink)"}">{esc(word)}</div>')
                said = next((w.start for w in ln.words if bare(w.text) == bare(word)), a)
                moves.append((f".o{n}", f"y: {rnd.choice((-700, 700))}, rotation: {rnd.choice((-12, 12))}", 'y: 0, rotation: 0, duration: .4, ease: "back.out(1.4)"',
                              max(a + .02, said - .08) if a else 0))
                y += size
        i = st.clip("over", f"ts {tint}", a, b, "".join(parts))
        st.out.tweens[:] = [t.replace("#LAST", f"#{i}") for t in st.out.tweens]
        for sel, start, end, at in moves:
            st.enter(f"#{i} {sel}", start, end, at)
        st.sound("whoosh", a)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "face":
            return self.face_shot(st, ln)
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        self.scene(st, ln)
        rect = (0, self.SEAM, W, H - self.SEAM)
        return Shot(cam=st.put(540, 1370, (390, 440)[ln.n % 2], rect), rect=rect, cap_y=self.SEAM - 60)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        text = " ".join(f'<span class="{"hot" if w.i == loud else ""}">{esc(w.text)}</span>' for w in words)
        size = fit(" ".join(w.text for w in words), 880, 74, 44)
        i = st.clip("over", "cap-row row tsc", words[0].start, end, f'<div class="in" style="font-size:{size}px">{text}</div>', f"top:{y:.0f}px")
        st.enter(f"#{i} .in", "scale: 1.25", 'scale: 1, duration: .12, ease: "power3.out"', words[0].start)


def torn(seed: int, w: int, h: int, rough: float = 9) -> str:
    """A torn-paper outline as an SVG path."""
    rnd = random.Random(seed)
    points = []
    for x0, y0, x1, y1 in ((0, 0, w, 0), (w, 0, w, h), (w, h, 0, h), (0, h, 0, 0)):
        steps = max(4, int((abs(x1 - x0) + abs(y1 - y0)) / 26))
        points += [(x0 + (x1 - x0) * k / steps + rnd.uniform(-rough, rough), y0 + (y1 - y0) * k / steps + rnd.uniform(-rough, rough)) for k in range(steps)]
    return "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in points) + "Z"


def scrap(seed: int, w: int, h: int, fill: str) -> str:
    """A scrap of paper with a white torn edge and a hard shadow."""
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="position:absolute;inset:0;overflow:visible;filter:drop-shadow(8px 12px 0 rgba(0,0,0,.28))">'
            f'<path d="{torn(seed, w, h)}" fill="#fbf8f0"/><path d="{torn(seed + 1, w, h, 6)}" fill="{fill}" transform="translate({w * .02:.0f} {h * .02:.0f}) scale(.96)"/></svg>')


class PaperCut(Look):
    id = "paper-cut"
    needs_cut = True
    fonts = ("Rockwell Extra Bold", "Rockwell Bold", "American Typewriter Bold")
    colors = {"bg": "#e9dfc8", "ink": "#161412", "accent": "#e8412c", "second": "#ffd23c", "third": "#2f6f8f"}
    caption_words = 3
    css = """
      #back { background: #e9dfc8; }
      #back .grain { position: absolute; inset: 0; background: repeating-linear-gradient(13deg, rgba(120,90,50,.06) 0 2px, transparent 2px 7px), repeating-linear-gradient(97deg, rgba(120,90,50,.05) 0 1px, transparent 1px 9px); }
      .pc-dots { position: absolute; background: radial-gradient(circle, var(--ink) 32%, transparent 36%) 0 0/26px 26px; opacity: .2; }
      #cut .fit video { filter: grayscale(1) contrast(1.22) brightness(1.06); }
      #cut .fit { filter: drop-shadow(9px 0 0 #fff) drop-shadow(-9px 0 0 #fff) drop-shadow(0 -9px 0 #fff) drop-shadow(12px 14px 0 rgba(0,0,0,.25)); }
      .pc { inset: auto; } .pc > .in { position: relative; width: 100%; height: 100%; display: grid; place-items: center; }
      .pc .ico, .pc b { position: relative; z-index: 1; } .pc b { font-family: 'Rockwell Extra Bold', 'Rockwell Bold', 'Kohinoor Devanagari Bold', serif; line-height: 1; letter-spacing: -.02em; white-space: nowrap; }
      .pcc { font-family: 'American Typewriter Bold', 'Kohinoor Devanagari Bold', serif; font-size: 68px; line-height: 1.05; gap: 8px 12px; }
      .pcc span { background: #fdfbf4; color: #161412; padding: 8px 20px 12px; box-shadow: 5px 7px 0 rgba(0,0,0,.3); }
      .pcc .hot { background: var(--second); }"""

    def backdrop(self, st: Stage) -> str:
        return ('<div class="grain"></div><div class="pc-dots" style="left:-60px;top:80px;width:520px;height:620px"></div>'
                '<div class="pc-dots" style="right:-80px;top:900px;width:480px;height:700px"></div>')

    def piece(self, st: Stage, layer: str, box: tuple, inner: str, fill: str, at: float, end: float, turn: float, seed: int) -> None:
        x, y, w, h = box
        i = st.clip(layer, "pc", at, end, f'<div class="in" style="transform:rotate({turn}deg)">{scrap(seed, w, h, fill)}{inner}</div>',
                    f"left:{x}px;top:{y}px;width:{w}px;height:{h}px")
        # stop-motion: it drops in and then twitches, never glides
        st.enter(f"#{i}", f"y: -260, rotation: {turn * 3:.0f}, opacity: 0", 'y: 0, rotation: 0, opacity: 1, duration: .34, ease: "steps(4)"', at)
        rnd = random.Random(seed)
        frames = ", ".join(f"{{rotation: {rnd.uniform(-.9, .9):.2f}, duration: .25, ease: 'steps(1)'}}" for _ in range(max(1, int((end - at - .4) / .25))))
        st.tw(f'tl.to("#{i} .in", {{keyframes: [{frames.replace("rotation: ", "rotation: " + str(turn) + " + ")}]}}, {at + .4:.3f});')
        st.sound("pop", at)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            self.piece(st, "over", (70, 260, 940, 1000), f'<div style="position:relative;width:850px;height:900px;overflow:hidden">{st.picture(ln.image, ln.start, ln.end)}</div>',
                       "#fbf8f0", ln.start, ln.end, -1.5, ln.n * 9)
            return Shot(cam=None, cap_y=1340)
        fh = (400, 470, 430)[ln.n % 3]
        cut = st.stand((540, 470, 610)[ln.n % 3], 1000, fh) if st.has_cut else None
        rect = (90, 700, 900, 1000)
        spot = cut or st.put(540, 1080, 380, rect)
        fills = ["var(--accent)", "var(--third)", "var(--second)"]
        ink = ["#fff", "#fff", "#161412"]
        k = ln.n % 3
        # one big colour shape behind the head, always
        self.piece(st, "under", (120, max(150, int(spot.crown) - 130), 840, 980), "", fills[k], ln.start, ln.end, (-4, 3, -2)[k], ln.n * 11 + 1)
        if ln.layout != "face":
            text = ln.stat or ln.phrase
            size = fit(text, 860, 150, 58, .68)
            self.piece(st, "over", (70, 150, 940, size + 90), f'<b style="font-size:{size}px">{esc(text)}</b>', "#fbf8f0",
                       max(ln.start, ln.key.start - .1) if ln.n else 0, ln.end, (-2, 2, -1.2)[k], ln.n * 11 + 3)
            spots = [(40, 420), (740, 400), (770, 760)]
            for n, (at, name) in enumerate(icons.find_all([w.text for w in ln.words], 2)):
                x, y = spots[(n + ln.n) % 2]
                self.piece(st, "over", (x, y, 290, 290), f'<span style="color:{ink[(k + n + 1) % 3]};position:relative;z-index:1">{icons.svg(name, 180, 2.1)}</span>',
                           fills[(k + n + 1) % 3], max(ln.start + .05, ln.words[at].start - .1), ln.end, (-7, 8)[n % 2], ln.n * 11 + 5 + n * 2)
        return Shot(cam=None if cut else spot, cut=cut, rect=rect, radius=10)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        st.clip("over", "cap-row row pcc", words[0].start, end, "".join(
            f'<span id="c{w.i}" class="{"hot" if w.i == loud else ""}">{esc(w.text)}</span>' for w in words), f"top:{y:.0f}px")
        for n, w in enumerate(words):
            st.tw(f'gsap.set("#c{w.i}", {{rotation: {(-2.5, 1.8, -1.2, 2.4)[(n + w.i) % 4]}}});')
            st.enter(f"#c{w.i}", "opacity: 0, y: 26", 'opacity: 1, y: 0, duration: .12, ease: "steps(2)"', w.start)


class LiveChecklist(Look):
    id = "live-checklist"
    needs_cut = True
    fonts = ("Avenir Next Heavy", "Avenir Next Demi Bold")
    colors = {"bg": "#101a3a", "ink": "#ffffff", "accent": "#ff6a55"}
    caption_words = 3
    ROWS = 4
    css = """
      #root { background: radial-gradient(90% 60% at 50% 0, #22347a, #101a3a 70%); }
      .lc { inset: auto; left: 60px; width: 960px; height: 138px; }
      .lc .in { position: absolute; inset: 0; border-radius: 34px; background: rgba(255,255,255,.09); display: flex; align-items: center; gap: 28px; padding: 0 30px; overflow: hidden;
                font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.02em; }
      .lc .fill { position: absolute; inset: 0; background: var(--accent); transform-origin: 0 50%; }
      .lc .dot { position: relative; flex: none; display: grid; place-items: center; width: 82px; height: 82px; border-radius: 26px; background: rgba(255,255,255,.16); font-size: 44px; }
      .lc .txt { position: relative; white-space: nowrap; } .lc .tick { position: absolute; inset: 0; display: grid; place-items: center; background: #fff; color: var(--accent); border-radius: 26px; }
      .lc-bar { inset: auto; left: 60px; top: 170px; width: 960px; height: 14px; border-radius: 9px; background: rgba(255,255,255,.14); overflow: hidden; }
      .lc-bar div { height: 100%; background: var(--accent); transform-origin: 0 50%; }
      .lcc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; font-size: 86px; line-height: 1.05; color: #fff; letter-spacing: -.02em; text-shadow: 0 4px 26px rgba(0,0,0,.75), 0 0 4px rgba(0,0,0,.5); }"""

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        if ln.layout == "face":
            return self.face_shot(st, ln)
        rows = [x for x in st.lines if x.layout not in ("face", "broll")]
        at = rows.index(ln)
        page = rows[at // self.ROWS * self.ROWS:][:self.ROWS]
        top = 220
        bar = st.clip("over", "lc-bar", ln.start, ln.end, "<div></div>")
        st.drift(f"#{bar} div", f"scaleX: {ln.start / st.total:.3f}", f"scaleX: {ln.end / st.total:.3f}", ln.start, ln.end)
        for n, row in enumerate(page):
            done, now = row.n < ln.n, row is ln
            text = clean(row.stat or row.phrase)
            i = st.clip("under", "lc", ln.start, ln.end,
                        f'<div class="in" style="font-size:{fit(text, 720, 66, 40)}px"><div class="fill" style="{"" if now or done else "display:none"};{"opacity:.32" if done else ""}"></div>'
                        f'<div class="dot">{rows.index(row) + 1}{f"""<div class="tick">{icons.svg("check", 56, 3.6)}</div>""" if done or now else ""}</div>'
                        f'<div class="txt" style="{"" if done or now else "filter:blur(12px);opacity:.5"}">{esc(text)}</div></div>', f"top:{top + n * 158}px")
            if now:
                said = max(ln.start + .05, min(ln.key.start - .05, ln.end - .5)) if ln.n else 0
                st.enter(f"#{i} .fill", "scaleX: 0", 'scaleX: 1, duration: .38, ease: "power3.out"', said)
                st.enter(f"#{i} .tick", "scale: 0", 'scale: 1, duration: .3, ease: "back.out(2.4)"', said + .2)
                st.enter(f"#{i} .txt", 'filter: "blur(12px)", opacity: .5', 'filter: "blur(0px)", opacity: 1, duration: .22', said)
                st.sound("pop", said)
        rect = (60, 1040, 960, 800)
        cam = st.put(540, 1290, 430, rect)
        cut = cam if st.has_cut else None  # the same framing twice: the cut-out lets the head break out of the card
        return Shot(cam=cam, cut=cut, rect=rect, radius=56, cut_rect=(60, 860, 960, 980), cap_y=min(cam.chin + 24, 1560), zoom=False)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        size = fit(" ".join(w.text for w in words), 900, 86, 54)
        i = st.clip("over", "cap-row row lcc", words[0].start, end, "".join(f'<span id="c{w.i}">{esc(w.text)}</span>' for w in words), f"top:{y:.0f}px;font-size:{size}px")
        st.enter(f"#{i}", "y: 24, opacity: 0", 'y: 0, opacity: 1, duration: .13, ease: "power2.out"', words[0].start)
        for w in words:
            st.tw(f'tl.set("#c{w.i}", {{color: "{st.accent}"}}, {w.start:.3f}); tl.set("#c{w.i}", {{color: "#fff"}}, {w.end:.3f});')


class GlassCards(Look):
    id = "glass-cards"
    needs_cut = True
    fonts = ("Avenir Next Demi Bold", "Avenir Next Heavy", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#05070c", "ink": "#ffffff", "accent": "#4de1ff"}
    caption_words = 4
    css = """
      .gl-dim { background: radial-gradient(70% 42% at 50% 30%, color-mix(in srgb, var(--accent) 34%, transparent), transparent), linear-gradient(180deg, rgba(3,5,12,.5), rgba(3,5,12,.25)); }
      .gl-rib { position: absolute; left: -200px; width: 1500px; height: 900px; overflow: visible; filter: drop-shadow(0 0 26px var(--accent)); }
      .gl { inset: auto; } .gl > .in { width: 100%; height: 100%; border-radius: 44px; background: linear-gradient(150deg, rgba(255,255,255,.3), rgba(255,255,255,.08) 45%, rgba(255,255,255,.14));
            border: 2px solid rgba(255,255,255,.45); backdrop-filter: blur(26px); box-shadow: 0 40px 90px rgba(0,0,0,.45), inset 0 2px 0 rgba(255,255,255,.5); color: #fff;
            display: flex; flex-direction: column; justify-content: space-between; padding: 32px; font-family: 'Avenir Next Demi Bold', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.02em; line-height: 1.02; }
      .gl .no { font: 34px/1 'Avenir Next Demi Bold', sans-serif; opacity: .8; } .gl .ico { filter: drop-shadow(0 0 14px var(--accent)); }
      .gl.bar > .in { flex-direction: row; align-items: center; justify-content: flex-start; gap: 26px; padding: 0 36px; }
      .glc { flex-direction: column; align-items: center; gap: 8px; color: #fff; }
      .glc .s { font: 46px/1.15 'Avenir Next Demi Bold', 'Kohinoor Devanagari Bold', sans-serif; background: rgba(255,255,255,.94); color: #0a0d14; border-radius: 99px; padding: 10px 30px 12px; }
      .glc .m { font: 92px/1.02 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.03em; text-shadow: 0 4px 34px rgba(0,0,0,.8); }
      .glc .m.it { font-family: 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.01em; }"""

    def card(self, st: Stage, layer: str, box: tuple, inner: str, at: float, end: float, turn: str, cls: str = "") -> None:
        x, y, w, h = box
        i = st.clip(layer, f"gl {cls}", at, end, f'<div class="in" style="transform:perspective(1400px) {turn}">{inner}</div>', f"left:{x}px;top:{y}px;width:{w}px;height:{h}px")
        st.enter(f"#{i}", "y: 90, opacity: 0, scale: .86", 'y: 0, opacity: 1, scale: 1, duration: .5, ease: "power3.out"', at)
        st.drift(f"#{i} .in", "y: 10", "y: -14", at, end)
        st.sound("pop", at)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        k = ln.n % 2
        fh = (450, 500)[k]
        cut = st.stand(540, 960, fh) if st.has_cut else None
        back = st.put(540, 780, 560)
        spot = cut or back
        rib = st.clip("mid", "gl-dim", ln.start, ln.end,
                      f'<svg class="gl-rib" style="top:{spot.crown - 140:.0f}px" viewBox="0 0 1500 900" fill="none" stroke="var(--accent)" stroke-width="{26 if k else 34}" stroke-linecap="round">'
                      f'<path pathLength="1" stroke-dasharray="1.2" d="{("M0 700 C 420 -120 640 760 900 260 S 1320 120 1500 420", "M0 180 C 380 620 560 -160 880 340 S 1240 760 1500 260")[k]}"/>'
                      f'<path stroke="#fff" stroke-width="7" opacity=".85" d="{("M0 700 C 420 -120 640 760 900 260 S 1320 120 1500 420", "M0 180 C 380 620 560 -160 880 340 S 1240 760 1500 260")[k]}"/></svg>')
        st.drift(f"#{rib} svg", "x: -60", "x: 60", ln.start, ln.end)
        text = ln.stat or ln.phrase
        at = max(ln.start + .05, min(ln.key.start - .2, ln.end - .9)) if ln.n else 0
        name = ln.icon() or "sparkles"
        if ln.layout == "explainer" and len(ln.items) >= 2:
            for n, item in enumerate(ln.items[:3]):
                self.card(st, "mid", (110, 200 + n * 150, 860, 130), f'<span style="font-size:{fit(item, 640, 58, 36)}px">{esc(item)}</span>', at + n * .25, ln.end, "rotateX(8deg)", "bar")
        elif ln.layout in ("split", "explainer"):
            self.card(st, "mid", (90, max(150, int(spot.crown) - 390), 900, 430),
                      f'<span class="no">{ln.n + 1:02d}</span><span style="display:flex;align-items:center;gap:36px;font-size:{fit(text, 600, 110, 54)}px">{icons.svg(name, 150, 1.6)}{esc(text)}</span><span></span>'
                      if not ln.image else f'<div style="position:absolute;inset:14px;border-radius:32px;overflow:hidden">{st.picture(ln.image, ln.start, ln.end)}</div>',
                      at, ln.end, "rotateX(10deg)")
        elif ln.layout != "face":
            left = k == 0
            y = int(max(150, spot.crown - 390))
            self.card(st, "mid", (40 if left else 640, y, 400, 480), f'<span class="no">{ln.n + 1:02d}</span>{icons.svg(name, 170, 1.6)}'
                      f'<span style="font-size:{max(38, min(62, int(560 / max(len(w) for w in text.split()))))}px">{esc(text)}</span>', at, ln.end, f"rotateY({22 if left else -22}deg)")
            more = [(p, i) for p, i in icons.find_all([w.text for w in ln.words], 3) if i != name][:1]
            for p, other in more:
                self.card(st, "over", (800 if left else 60, y + 150, 220, 220), f'<span style="margin:auto">{icons.svg(other, 110, 1.8)}</span>',
                          max(ln.words[p].start - .1, ln.start + .1), ln.end, f"rotateY({-18 if left else 18}deg)")
        return Shot(cam=back, cut=cut, blur=bool(cut))

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        soft = " ".join(esc(w.text) for w in words if w.i != loud)
        main = next((w for w in words if w.i == loud), None)
        html = (f'<div class="s">{soft}</div>' if soft else "") + (
            f'<div class="m {"it" if main.i % 2 else ""}" id="c{main.i}" style="font-size:{fit(clean(main.text), 900, 104, 60)}px">{esc(clean(main.text))}</div>' if main else "")
        i = st.clip("over", "cap-row row glc", words[0].start, end, html, f"top:{min(y - 20, 1450):.0f}px")
        st.enter(f"#{i} .s", "opacity: 0, y: 14", 'opacity: 1, y: 0, duration: .2', words[0].start)
        if main:
            st.enter(f"#c{main.i}", 'opacity: 0, y: 30, filter: "blur(12px)"', 'opacity: 1, y: 0, filter: "blur(0px)", duration: .26, ease: "power3.out"', main.start - .04)


class PodcastFilm(Look):
    id = "podcast-film"
    fonts = ("Futura Medium", "Futura Bold", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#1d120b", "ink": "#f7ead2", "accent": "#c4552d"}
    caption_words = 4
    css = """
      #root { background: #1d120b; } .fit video { filter: sepia(.32) saturate(1.12) contrast(1.08) brightness(.9); } .pic { filter: sepia(.25) saturate(1.05) contrast(1.05); }
      .pf-film { background: radial-gradient(80% 62% at 50% 42%, transparent 55%, rgba(12,5,0,.62)), linear-gradient(0deg, rgba(20,8,0,.45), transparent 40%); }
      .pf-grain { inset: -200px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='300'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' seed='4'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 .9 0 0 0 0 .75 0 0 0 .9 -.35'/%3E%3C/filter%3E%3Crect width='300' height='300' filter='url(%23n)'/%3E%3C/svg%3E"); opacity: .2; mix-blend-mode: overlay; }
      .pf-panel { border-radius: 40px; overflow: hidden; background: #ead9b8; color: #2a170c; }
      .pf-panel .q { position: absolute; inset: 0; display: grid; align-content: center; padding: 60px; font: 100px/1.02 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.02em; }
      .pf-panel .ico { position: absolute; right: 50px; top: 50px; color: var(--accent); }
      .pf-panel .rule { position: absolute; left: 60px; bottom: 60px; width: 300px; height: 8px; background: var(--accent); transform-origin: 0 50%; }
      .pfc { font: 60px/1.25 'Futura Medium', 'Kohinoor Devanagari Bold', sans-serif; text-transform: uppercase; letter-spacing: .02em; color: #f7ead2; gap: 4px 16px; text-shadow: 0 2px 16px rgba(0,0,0,.7); }
      .pfc .hot { font-family: 'Futura Bold', 'Kohinoor Devanagari Bold', sans-serif; background: var(--accent); padding: 2px 24px; border-radius: 99px; text-shadow: none; }"""

    def shot(self, st: Stage, ln: L) -> Shot:
        grain = st.clip("over", "pf-grain", ln.start, ln.end, "")
        steps = max(2, int(ln.dur * 12))
        rnd = random.Random(ln.n)
        st.tw(f'tl.to("#{grain}", {{keyframes: [{", ".join(f"{{x: {rnd.randint(-150, 150)}, y: {rnd.randint(-150, 150)}, duration: {ln.dur / steps:.3f}, ease: {chr(39)}steps(1){chr(39)}}}" for _ in range(steps))}]}}, {ln.start:.3f});')
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        st.clip("over", "pf-film", ln.start, ln.end, "")
        if ln.layout in ("face",):
            return self.face_shot(st, ln, (390, 480, 430))
        rect = (50, 960, 980, 760)
        name = ln.icon()
        inner = st.picture(ln.image, ln.start, ln.end) if ln.image else (
            f'<div class="q" style="font-size:{fit(max(ln.phrase.split(), key=len), 800, 170, 84, .5)}px">{esc(ln.stat or ln.phrase)}</div><div class="rule"></div>'
            + (icons.svg(name, 170, 1.5) if name else ""))
        i = st.clip("under", "pf-panel", ln.start, ln.end, inner, "inset:150px 50px 990px 50px")
        st.enter(f"#{i} .q", "opacity: 0, x: -40", 'opacity: 1, x: 0, duration: .5, ease: "power2.out"', ln.start + .1)
        st.enter(f"#{i} .rule", "scaleX: 0", 'scaleX: 1, duration: .6, ease: "power3.inOut"', max(ln.start + .1, ln.key.start - .1))
        return Shot(cam=st.put(540, 1290, 350, rect), rect=rect, radius=40, cap_y=1540)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        text = " ".join(w.text for w in words)
        i = st.clip("over", "cap-row row pfc", words[0].start, end, "".join(
            f'<span class="{"hot" if w.i == loud else ""}">{esc(clean(w.text) if w.i == loud else w.text)}</span>' for w in words),
            f"top:{y:.0f}px;font-size:{fit(text, 1500, 60, 44)}px")
        st.enter(f"#{i}", "opacity: 0", "opacity: 1, duration: .18", words[0].start)


SCENE_LOOKS = [TopStage(), PaperCut(), LiveChecklist(), GlassCards(), PodcastFilm()]
