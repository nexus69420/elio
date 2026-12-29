"""Looks led by words: Clean Cut, Behind You, Say It Loud, One Colour, Marker Notes."""
from __future__ import annotations

import random

from orchestrator.studio import icons
from orchestrator.studio.blocks.base import esc
from orchestrator.studio.looks.stage import H, STOP, W, L, Look, Said, Shot, Stage, bare, clean, fit, weight


def loudest(words: list[Said], ln: L) -> int:
    """The word in this caption worth stressing, or -1: the line's key word, else a strong one."""
    for w in words:
        if w.i == ln.key.i:
            return w.i
    best = max(words, key=weight)
    return best.i if len(bare(best.text)) > 4 and bare(best.text) not in STOP else -1


class CleanCut(Look):
    id = "clean-cut"
    fonts = ("Avenir Next Heavy", "Avenir Next Bold")
    colors = {"bg": "#0d0e12", "ink": "#ffffff", "accent": "#ffd60a", "accent_ink": "#111111"}
    caption_words = 3
    css = """
      .cc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; font-size: 82px; line-height: 1.12; color: #fff;
            letter-spacing: -.02em; gap: 4px 8px; }
      .cc span { padding: 0 14px; position: relative; text-shadow: 0 3px 20px rgba(0,0,0,.65), 0 0 3px rgba(0,0,0,.6); }
      .cc i { position: absolute; inset: 6px 0 2px; border-radius: 18px; background: var(--accent); z-index: -1; opacity: 0; }
      .cc span { z-index: 0; } .cc.on-page { color: var(--accent-ink); } .cc.on-page span { text-shadow: none; opacity: .75; }
      .cc-tag { inset: auto; left: 60px; top: 230px; width: 960px; display: flex; justify-content: center; }
      .cc-tag .in { display: flex; align-items: center; gap: 24px; background: #fff; color: #111; border-radius: 34px; padding: 22px 38px 22px 26px;
            font: 58px/1 'Avenir Next Bold', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.02em; box-shadow: 0 24px 60px rgba(0,0,0,.35); }
      .cc-tag b { display: grid; place-items: center; width: 92px; height: 92px; border-radius: 24px; background: var(--accent); color: var(--accent-ink); }
      .cc-page { background: var(--accent); color: var(--accent-ink); display: grid; place-content: center; justify-items: center; gap: 40px;
            font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; text-align: center; letter-spacing: -.03em; line-height: 1; padding: 0 60px 260px; }"""

    def tag(self, st: Stage, ln: L, top: float = 230) -> None:
        name = ln.icon()
        at = max(ln.start + 0.1, ln.key.start - 0.1) if ln.start else ln.start
        mark = f"<b>{icons.svg(name, 58, 2.4)}</b>" if name else ""
        i = st.clip("over", "cc-tag", at, ln.end, f'<div class="in" style="{"" if name else "padding-left:38px;"}font-size:{fit(ln.phrase, 700, 58, 36)}px">'
                    f'{mark}{esc(ln.stat or ln.phrase)}</div>', f"top:{top:.0f}px")
        st.enter(f"#{i} .in", "y: -60, scale: .6, rotation: -5, opacity: 0", 'y: 0, scale: 1, rotation: 0, opacity: 1, duration: .38, ease: "back.out(2)"', at)
        st.leave(f"#{i} .in", "y: -30, opacity: 0", ln.end - 0.2)
        st.sound("pop", at)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        if ln.layout == "explainer":
            name = ln.icon()
            text = ln.stat or ln.phrase
            i = st.clip("over", "cc-page", ln.start, ln.end, (icons.svg(name, 300, 1.8) if name else "")
                        + "".join(f'<div class="in" style="font-size:{fit(w, 940, 210, 90, .62)}px">{esc(w)}</div>' for w in text.split()[:4]))
            st.enter(f"#{i} .in", "y: 120, opacity: 0", 'y: 0, opacity: 1, duration: .35, stagger: .09, ease: "power4.out"', ln.start + 0.02)
            st.enter(f"#{i} .ico", "scale: .3, rotation: -25", 'scale: 1, rotation: 0, duration: .5, ease: "back.out(2)"', ln.start + 0.02)
            st.sound("whoosh", ln.start)
            return Shot(cam=None, cap_y=1330)
        if ln.layout in ("split", "pip") and ln.image:
            i = st.clip("over", "full", ln.start, ln.end, st.picture(ln.image, ln.start, ln.end), "bottom:960px")
            st.enter(f"#{i}", "yPercent: -100", 'yPercent: 0, duration: .35, ease: "power3.out"', ln.start)
            rect = (0, 960, W, 960)
            return Shot(cam=st.put(540, 1330, 380, rect), rect=rect, cap_y=870)
        sh = self.face_shot(st, ln)
        if ln.layout != "face":
            self.tag(st, ln, max(150, min(sh.cam.crown - 160, 330)))
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        text = " ".join(w.text for w in words)
        page = ln.layout == "explainer"
        i = st.clip("over", f"cap-row row cc {'on-page' if page else ''}", words[0].start, end, "".join(f'<span id="c{w.i}"><i></i>{esc(w.text)}</span>' for w in words),
                    f"top:{y:.0f}px;font-size:{fit(text, 1500, 82, 60)}px")
        st.enter(f"#{i}", "scale: .92", 'scale: 1, duration: .14, ease: "power2.out"', words[0].start)
        for w in words:
            st.tw(f'tl.set("#c{w.i} i", {{opacity: 1}}, {w.start:.3f}); tl.set("#c{w.i}", {{color: "{self.colors["accent_ink"]}", textShadow: "none"}}, {w.start:.3f});' if not page else "")
            st.tw(f'tl.set("#c{w.i} i", {{opacity: 0}}, {w.end:.3f}); tl.set("#c{w.i}", {{color: "#fff", textShadow: "0 3px 20px rgba(0,0,0,.65)"}}, {w.end:.3f});' if not page else "")


class BehindYou(Look):
    id = "behind-you"
    needs_cut = True
    fonts = ("Impact", "Baskerville-SemiBoldItalic", "Avenir Next Heavy")
    colors = {"bg": "#07080c", "ink": "#ffffff", "accent": "#fff1b8"}
    caption_words = 3
    css = """
      .by-word { display: block; white-space: nowrap; text-align: center; inset: auto; left: -100px; width: 1280px; }
      .by-word .in { font-family: Impact, 'Kohinoor Devanagari Bold', sans-serif; line-height: 1; color: var(--accent); text-transform: uppercase;
            text-shadow: 0 0 70px color-mix(in srgb, var(--accent) 65%, transparent); }
      .by { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; font-size: 76px; line-height: 1.1; letter-spacing: -.02em; color: #fff;
            text-shadow: 0 2px 24px rgba(0,0,0,.85); }
      .by .soft { font-family: 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; font-weight: 400; letter-spacing: -.01em; opacity: .95; }
      .by-shade { background: linear-gradient(180deg, rgba(4,5,10,.62), rgba(4,5,10,.42) 45%, rgba(4,5,10,.1)); }"""

    def word(self, st: Stage, text: str, a: float, b: float, y: float, size: int) -> None:
        i = st.clip("mid", "by-word", a, b, f'<div class="in" style="font-size:{size}px">{esc(text)}</div>', f"top:{y:.0f}px")
        st.enter(f"#{i} .in", 'opacity: 0, scale: 1.25, filter: "blur(34px)"', 'opacity: 1, scale: 1, filter: "blur(0px)", duration: .35, ease: "power3.out"', a)
        st.drift(f"#{i}", "scale: 1", "scale: 1.06", a, b)
        st.sound("tick", a)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        fh = (500, 580, 540)[ln.n % 3]
        cut = st.stand(540, 900, fh) if st.has_cut else None
        st.clip("mid", "by-shade", ln.start, ln.end, "")
        back = st.put(540, 800, 620)
        sh = Shot(cam=back, cut=cut, blur=bool(cut), zoom=True)
        if ln.layout != "face":
            text = clean(ln.stat or ln.key.text)
            size = fit(text, 1010, 520, 170, .5)
            spot = cut or back
            y = max(130, spot.crown + 70 - size * .92) if cut else max(120, spot.crown - size - 20)
            at = max(ln.start, min(ln.key.start - 0.05, ln.end - 0.8))
            if ln.n == 0:
                at = 0.0
            self.word(st, text, at, ln.end, y, size)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        spans = "".join(f'<span class="{"" if w.i == loud else "soft"}" id="c{w.i}">{esc(w.text)}</span>' for w in words)
        st.clip("over", "cap-row row by", words[0].start, end, spans, f"top:{y:.0f}px")
        for n, w in enumerate(words):
            st.enter(f"#c{w.i}", f"x: {-70 if n % 2 == 0 else 70}, opacity: 0", 'x: 0, opacity: 1, duration: .18, ease: "power4.out"', max(w.start - 0.03, 0))


class SayItLoud(Look):
    id = "say-it-loud"
    fonts = ("Helvetica Neue Condensed Black", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#f3f0e8", "ink": "#121212", "accent": "#ff3d2e"}
    caption_words = 4
    css = """
      .sl { flex-direction: column; align-items: center; gap: 0; color: #fff; text-shadow: 0 4px 26px rgba(0,0,0,.6); }
      .sl .q { font: 74px/1.05 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.02em; }
      .sl .q span { margin: 0 9px; } .sl.page .q { font-size: 120px; }
      .sl .big { font-family: 'Helvetica Neue Condensed Black', 'Kohinoor Devanagari Bold', sans-serif; line-height: .92; letter-spacing: -.02em; text-transform: uppercase; }
      .sl .hot { color: var(--accent); }
      .sl-page { display: grid; place-content: center; justify-items: center; }
      .sl-page.dark { background: #121212; } .sl-page.light { background: var(--bg); } .sl-page.hot { background: var(--accent); }
      .sl.on-light { color: #121212; text-shadow: none; } .sl.on-hot { color: #fff; text-shadow: none; } .sl.on-hot .hot { color: #121212; }"""
    PAGES = ("dark", "light", "hot")

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        if ln.layout == "explainer":
            st.clip("over", f"sl-page {self.PAGES[ln.n % 3]}", ln.start, ln.end, "")
            st.sound("whoosh", ln.start)
            return Shot(cam=None, cap_y=690)
        sh = self.face_shot(st, ln, (430, 540, 660))
        if ln.key.start - ln.start > 0.5 and ln.end - ln.key.start > 0.4:  # the shot steps in on the loud word
            near = st.near(sh.cam, 1.16)
            st.tw(f'tl.set("#cam .fit", {{x: {near.x:.1f}, y: {near.y:.1f}, scale: {near.s:.4f}}}, {ln.key.start:.3f});')
            sh.zoom = False
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        page = {"light": "page on-light", "hot": "page on-hot", "dark": "page"}[self.PAGES[ln.n % 3]] if ln.layout == "explainer" else ""
        rows, quiet = [], []
        for w in words:
            if w.i == loud:
                if quiet:
                    rows.append(f'<div class="q">{"".join(quiet)}</div>')
                    quiet = []
                size = fit(clean(w.text), 940, 330 if page or ln.layout == "explainer" else 210, 96, .5)
                rows.append(f'<div class="big {"hot" if w.i == ln.key.i else ""}" id="c{w.i}" style="font-size:{size}px">{esc(clean(w.text))}</div>')
            else:
                quiet.append(f'<span id="c{w.i}">{esc(w.text)}</span>')
        if quiet:
            rows.append(f'<div class="q">{"".join(quiet)}</div>')
        st.clip("over", f"cap-row row sl {page}", words[0].start, end, "".join(rows), f"top:{min(y, 1240) if ln.layout != 'explainer' else y:.0f}px")
        for w in words:
            if w.i == loud:
                st.enter(f"#c{w.i}", "scale: 1.6, opacity: 0", 'scale: 1, opacity: 1, duration: .13, ease: "power4.in"', max(w.start - 0.06, 0))
                st.sound("tick", w.start)
            else:
                st.enter(f"#c{w.i}", "opacity: 0", "opacity: 1, duration: .06", w.start)


class OneColour(Look):
    id = "one-colour"
    fonts = ("Helvetica Neue Bold", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#2b50ff", "ink": "#ffffff", "accent": "#2b50ff"}
    caption_words = 3
    css = """
      #root { background: var(--accent); } .fit video, .pic { filter: grayscale(1) contrast(1.18) !important; }
      .oc { font-family: 'Helvetica Neue Bold', 'Kohinoor Devanagari Bold', sans-serif; font-weight: 700; font-size: 70px; line-height: 1; letter-spacing: -.045em; gap: 8px 16px; }
      .oc span { background: #fff; color: #0c0c0c; padding: 8px 16px 12px; } .oc .hot { background: var(--accent); color: #fff; }
      .oc-page { color: #fff; font-family: 'Helvetica Neue Bold', 'Kohinoor Devanagari Bold', sans-serif; font-weight: 700; letter-spacing: -.055em; line-height: .86; }
      .oc-stack { position: absolute; left: 60px; width: 960px; } .oc-stack div { white-space: nowrap; }
      .oc-stack .small { font: 84px/1.1 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.02em; }
      .oc-ico { position: absolute; right: 60px; top: 170px; color: #fff; }"""

    def stack(self, st: Stage, ln: L, top: int, room: int, layer: str = "over") -> str:
        """The line's words as one tight lock-up, each landing as it is said."""
        words = [w for w in ln.words if clean(w.text)]
        size_of = {w.i: 84 if bare(w.text) in STOP else fit(clean(w.text), 960, 300, 100, .64) for w in words}
        pages, y = [[]], 0
        for w in words:  # a full stack clears and a new one starts
            y += size_of[w.i] * 1.0
            if pages[-1] and (y > room or len(pages[-1]) == 5):
                pages.append([])
                y = size_of[w.i]
            pages[-1].append(w)
        if len(pages) > 1 and len(pages[-1]) == 1 and size_of[pages[-1][0].i] == 84:
            pages[-2] += pages.pop()
        for n, page in enumerate(pages):
            a = ln.start if n == 0 else page[0].start
            b = pages[n + 1][0].start if n + 1 < len(pages) else ln.end
            rows = "".join(f'<div class="{"small" if size_of[w.i] == 84 else "in"}" id="p{w.i}" style="font-size:{size_of[w.i]}px">{esc(clean(w.text))}</div>' for w in page)
            st.clip(layer, "oc-page", a, b, f'<div class="oc-stack" style="top:{top}px">{rows}</div>', "z-index:2")
            for w in page[1:]:
                st.enter(f"#p{w.i}", "yPercent: 40, opacity: 0", 'yPercent: 0, opacity: 1, duration: .12, ease: "power3.out"', w.start)
        return ""

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        if ln.layout == "explainer":
            name = ln.icon()
            self.stack(st, ln, 480, 1000)
            st.clip("over", "oc-page", ln.start, ln.end, (f'<div class="oc-ico">{icons.svg(name, 230, 1.6)}</div>' if name else ""), "background:var(--accent)")
            st.sound("whoosh", ln.start)
            return Shot(cam=None, cap_y=9999)
        if ln.layout in ("split", "pip"):
            rect = (60, 860, 960, 900)
            inner = st.picture(ln.image, ln.start, ln.end) if ln.image else self.stack(st, ln, 170, 620)
            if ln.image:
                st.clip("under", "oc-page", ln.start, ln.end, inner, "bottom:1090px;top:130px;overflow:hidden")
            return Shot(cam=st.put(540, 1230, 400, rect), rect=rect, cap_y=1590 if ln.image else 9999)
        sh = self.face_shot(st, ln, (440, 620, 520))
        if ln.layout == "popin":
            name = ln.icon()
            if name:
                i = st.clip("over", "oc-pop", ln.when(name), ln.end, icons.svg(name, 190, 1.8), "inset:auto;right:70px;top:190px;width:270px;height:270px;"
                            "background:var(--accent);color:#fff;display:grid;place-items:center")
                st.enter(f"#{i}", "scale: 0", 'scale: 1, duration: .16, ease: "power4.out"', ln.when(name))
                st.sound("pop", ln.when(name))
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if y > H:  # the page already spells the line out
            return
        loud = loudest(words, ln)
        st.clip("over", "cap-row row oc", words[0].start, end, "".join(
            f'<span id="c{w.i}" class="{"hot" if w.i == loud else ""}">{esc(clean(w.text))}</span>' for w in words), f"top:{y:.0f}px")
        for w in words:
            st.enter(f"#c{w.i}", "opacity: 0", "opacity: 1, duration: .04", w.start)


class MarkerNotes(Look):
    id = "marker-notes"
    fonts = ("Marker Felt Wide", "Marker Felt Thin")
    colors = {"bg": "#f6f1e4", "ink": "#ffffff", "accent": "#ffe14d"}
    caption_words = 3
    css = """
      .mn { font-family: 'Marker Felt Wide', 'Kohinoor Devanagari Bold', sans-serif; font-size: 84px; line-height: 1.08; color: #fff; -webkit-text-stroke: 12px rgba(18,18,22,.9);
            paint-order: stroke fill; gap: 2px 18px; }
      .mn .hot { color: var(--accent); }
      .mn-ink path, .mn-ink ellipse, .doodle * { stroke-dasharray: 1; }
      .mn-ink { position: absolute; inset: 0; overflow: visible; }
      .doodle { position: absolute; overflow: visible; }
      .mn-page { background: #f6f1e4 radial-gradient(#cfc6ad 2.4px, transparent 3px) 0 0/54px 54px; color: #23242c; }
      .mn-page .t { position: absolute; left: 60px; width: 960px; text-align: center; font-family: 'Marker Felt Wide', 'Kohinoor Devanagari Bold', sans-serif; line-height: 1; }
      .mn-page .doodle { color: #23242c; }
      .mn-label { position: absolute; font: 58px/1 'Marker Felt Wide', 'Kohinoor Devanagari Bold', sans-serif; color: var(--accent); white-space: nowrap; -webkit-text-stroke: 9px rgba(18,18,22,.85); paint-order: stroke fill; }"""

    def boil(self, st: Stage, sel: str, a: float, b: float, seed: int) -> None:
        """Hand-drawn lines shiver a little, redrawn about seven times a second."""
        rnd = random.Random(seed)
        frames = ", ".join(f"{{rotation: {rnd.uniform(-1.3, 1.3):.2f}, x: {rnd.uniform(-2, 2):.1f}, y: {rnd.uniform(-2, 2):.1f}, duration: .14, ease: 'steps(1)'}}"
                           for _ in range(max(2, int((b - a) / 0.14))))
        st.tw(f'tl.to("{sel}", {{keyframes: [{frames}]}}, {a:.3f});')

    def draw(self, st: Stage, sel: str, at: float, secs: float = 0.4) -> None:
        st.tw(f'gsap.set("{sel}", {{strokeDashoffset: 1}});' if at > 0.25 else "")
        if at > 0.25:
            st.tw(f'tl.to("{sel}", {{strokeDashoffset: 0, duration: {secs}, stagger: .06, ease: "power1.inOut"}}, {at:.3f});')

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        name = ln.icon()
        if ln.layout == "explainer":
            i = st.clip("over", "mn-page", ln.start, ln.end,
                        (icons.svg(name, 520, 1.3, "doodle", 'style="left:280px;top:300px"') if name else "")
                        + f'<div class="t" style="top:{930 if name else 620}px;font-size:{fit(ln.phrase, 960, 190, 80, .52)}px">{esc(ln.stat or ln.phrase)}</div>'
                        '<svg class="mn-ink" viewBox="0 0 1080 1920" fill="none" stroke="var(--accent)" stroke-width="34" stroke-linecap="round" style="z-index:-1">'
                        f'<path pathLength="1" d="M190 {1130 if name else 850} q 180 -34 370 -12 t 340 -16"/></svg>')
            self.draw(st, f"#{i} .doodle *", ln.start + 0.3 if ln.start else 0)
            self.draw(st, f"#{i} .mn-ink path", max(ln.key.start, ln.start + 0.3))
            self.boil(st, f"#{i} .doodle", ln.start + 0.02, ln.end, ln.n)
            st.sound("whoosh", ln.start)
            return Shot(cam=None, cap_y=1290)
        sh = self.face_shot(st, ln, (400, 470, 430))
        if ln.layout == "face":
            return sh
        spot, right = sh.cam, ln.n % 2 == 0
        side = min(max(spot.cx + spot.fh * (.62 if right else -.62) + (0 if right else -230), 40), 810)
        top = max(150, spot.crown - 60)
        at = ln.when(name) if name else ln.key.start
        at = max(ln.start + 0.05, min(at - .1, ln.end - .9)) if ln.start else 0
        if name:
            i = st.clip("over", "", at, ln.end, "".join(icons.svg(name, 230, w, "doodle", f'style="left:{side:.0f}px;top:{top:.0f}px;color:{c}"') for w, c in ((3.6, "#15161b"), (1.7, "var(--accent)"))))
            self.draw(st, f"#{i} .doodle *", at)
            self.boil(st, f"#{i} .doodle", at + 0.02, ln.end, ln.n)
        else:  # nothing to draw: ring the speaker's head and label it
            i = st.clip("over", "", at, ln.end, f'<svg class="mn-ink" viewBox="0 0 {W} {H}" fill="none" stroke="var(--accent)" stroke-width="13" stroke-linecap="round">'
                        f'<path pathLength="1" d="M{spot.cx - spot.fh * .55:.0f} {spot.cy:.0f} C {spot.cx - spot.fh * .6:.0f} {spot.crown - 90:.0f} {spot.cx + spot.fh * .62:.0f} {spot.crown - 110:.0f} '
                        f'{spot.cx + spot.fh * .58:.0f} {spot.cy:.0f} S {spot.cx - spot.fh * .4:.0f} {spot.chin + 90:.0f} {spot.cx - spot.fh * .58:.0f} {spot.cy - 60:.0f}"/></svg>')
            self.draw(st, f"#{i} path", at, .5)
            self.boil(st, f"#{i} .mn-ink", at + 0.02, ln.end, ln.n)
        st.sound("pop", at)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        loud = loudest(words, ln)
        light = ln.layout == "explainer"
        i = st.clip("over", "cap-row row mn", words[0].start, end, "".join(
            f'<span id="c{w.i}" class="{"hot" if w.i == loud else ""}">{esc(w.text)}</span>' for w in words),
            f"top:{y:.0f}px;" + ("color:#23242c;-webkit-text-stroke:0;" if light else ""))
        if light:
            st.tw(f'gsap.set("#{i} .hot", {{color: "#d3382c"}});')
        for n, w in enumerate(words):
            st.enter(f"#c{w.i}", f"scale: .5, rotation: {-8 if n % 2 else 8}, opacity: 0", 'scale: 1, rotation: 0, opacity: 1, duration: .16, ease: "back.out(2.5)"', w.start)


TYPE_LOOKS = [CleanCut(), BehindYou(), SayItLoud(), OneColour(), MarkerNotes()]
