"""The six classic layouts (Face, Face + pop-in, Split, Screen + you, B-roll, Explainer) as frame blocks."""
from __future__ import annotations

from orchestrator.studio.blocks.base import WIDTH, Block, Ctx, Out, media_el


class Face(Block):
    id, name = "face", "Face"
    hint = "You, full screen, with bold captions."
    needs = "a speaker on camera"
    camera_moves = True

    def render(self, ctx: Ctx, out: Out) -> None:
        pass  # the speaker and captions carry it


class PopIn(Block):
    id, name = "popin", "Face + pop-in"
    hint = "You on screen, a card pops in."
    needs = "a speaker on camera and a card"
    uses_card = animates_card = camera_moves = True
    css = """
      .scrim-top { position: absolute; left: 0; right: 0; top: 0; height: 980px;
                   background: linear-gradient(180deg, rgba(0,0,0,0.6), rgba(0,0,0,0)); }
      .glass { position: absolute; left: 120px; top: 300px; width: 660px; padding: 34px 36px; border-radius: 34px;
               background: rgba(15,16,22,0.78); border: 2px solid rgba(255,255,255,0.14);
               box-shadow: 0 30px 80px rgba(0,0,0,0.45); backdrop-filter: blur(22px); }
      .glass .headline { font-size: 64px; color: #ffffff; }"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.card is not None

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        out.over.append(f'<div id="{oid}" class="clip ov popin" data-start="{ls:.3f}" data-duration="{ctx.dur:.3f}" '
                        f'data-track-index="4"><div class="scrim-top"></div><div class="glass">{ctx.inner}</div></div>')
        out.tweens.append(f'tl.fromTo("#{oid} .glass", {{y: -50, opacity: 0, scale: 0.94}}, {{y: 0, opacity: 1, '
                          f'scale: 1, duration: 0.45, ease: "back.out(1.7)", immediateRender: false}}, {ls + 0.05:.3f});')
        out.tweens.append(f'tl.to("#{oid} .glass", {{opacity: 0, y: -24, duration: 0.25, ease: "power2.in"}}, '
                          f'{ctx.out_at:.3f});')
        out.sfx.append(("pop", ls + 0.05))


class Split(Block):
    id, name = "split", "Split"
    hint = "A card on top, you below."
    needs = "a speaker on camera and a card"
    cam = "split"
    uses_card = animates_card = True
    css = f"""
      .panel-top {{ position: absolute; left: 0; top: 0; width: {WIDTH}px; height: 960px; overflow: hidden;
                    background: radial-gradient(120% 90% at 50% 30%, var(--bg2), var(--bg1));
                    border-bottom: 6px solid var(--accent); }}
      .split-inner {{ position: absolute; left: 120px; top: 300px; width: 768px; height: 600px;
                      display: flex; align-items: center; justify-content: center; }}"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.card is not None

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        out.over.append(f'<div id="{oid}" class="clip ov split" data-start="{ls:.3f}" data-duration="{ctx.dur:.3f}" '
                        f'data-track-index="4"><div class="panel-top"><div class="grid-lite"></div>'
                        f'<div class="split-inner">{ctx.inner}</div></div></div>')
        if ls > 0:  # the opening frame starts fully framed (it is also the thumbnail)
            out.tweens.append(f'tl.fromTo("#{oid} .panel-top", {{yPercent: -100}}, {{yPercent: 0, duration: 0.4, '
                              f'ease: "power3.out", immediateRender: false}}, {ls:.3f});')


class Pip(Block):
    id, name = "pip", "Screen + you"
    hint = "The visual fills the frame, you in the corner."
    needs = "a speaker on camera; a clip or photo looks best"
    cam = "pip"
    uses_card = animates_card = True
    css = """
      .pip-media { width: 100%; height: 100%; object-fit: cover; filter: var(--grade); z-index: 0; }
      .ov.pip { z-index: 1; background: radial-gradient(120% 80% at 30% 20%, var(--bg2), var(--bg1)); }
      .ov.pip.has-media { background: transparent; }
      .pip-scrim { position: absolute; inset: 0; background: linear-gradient(90deg, rgba(0,0,0,0.78), rgba(0,0,0,0.25)); }
      .pip-inner { position: absolute; left: 120px; top: 300px; width: 560px; height: 760px;
                   display: flex; align-items: center; }
      .pip-inner .stack { align-items: flex-start; text-align: left; }"""

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls, broll = ctx.oid, ctx.ls, ctx.broll
        if broll:  # the visual goes underneath the card text
            out.under.append(media_el(broll, ls, ctx.dur, "pip-media", f"{oid}m"))
        scrim = '<div class="pip-scrim"></div>' if broll else ""
        out.under.append(f'<div id="{oid}" class="clip ov pip{" has-media" if broll else ""}" data-start="{ls:.3f}" '
                         f'data-duration="{ctx.dur:.3f}" data-track-index="2"><div class="grid-lite"></div>{scrim}'
                         f'<div class="pip-inner">{ctx.inner}</div></div>')


class BRoll(Block):
    id, name = "broll", "B-roll"
    hint = "Cut away to your clip or photo; your voice keeps going."
    needs = "a clip or photo"
    faceless = True
    css = """
      .broll-media { width: 100%; height: 100%; object-fit: cover; filter: var(--grade); z-index: 3; }"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.broll is not None

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        out.over.append(media_el(ctx.broll, ls, ctx.dur, "broll-media", f"{oid}m"))
        if ctx.broll.kind == "image":
            out.tweens.append(f'tl.fromTo("#{oid}m", {{scale: 1.02}}, {{scale: 1.14, duration: {ctx.dur:.3f}, '
                              f'ease: "none", immediateRender: false}}, {ls:.3f});')


class Explainer(Block):
    id, name = "explainer", "Explainer"
    hint = "A full-screen animated card."
    needs = "a card"
    faceless = uses_card = animates_card = True
    css = """
      .ov.explainer { background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); }
      .ex-inner { position: absolute; left: 120px; top: 300px; width: 660px; height: 740px;
                  display: flex; align-items: center; justify-content: center; }"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.card is not None

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        out.over.append(f'<div id="{oid}" class="clip ov explainer" data-start="{ls:.3f}" data-duration="{ctx.dur:.3f}" '
                        f'data-track-index="4"><div class="grid-lite"></div><div class="glow"></div>'
                        f'<div class="ex-inner">{ctx.inner}</div></div>')
        out.tweens.append(f'tl.fromTo("#{oid} .glow", {{x: -120}}, {{x: 120, duration: {ctx.dur:.3f}, '
                          f'ease: "sine.inOut", immediateRender: false}}, {ls:.3f});')


CLASSIC = [Face(), PopIn(), Split(), Pip(), BRoll(), Explainer()]
