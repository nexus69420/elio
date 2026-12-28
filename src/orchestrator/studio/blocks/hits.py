"""Hit blocks: short effects that land on one spoken word, layered over the line's frame (below captions)."""
from __future__ import annotations

from orchestrator.studio.blocks.base import Block, Ctx, Out, enter, esc, js, numbers


def _clip(hid: str, cls: str, at: float, length: float, body: str) -> str:
    return (f'<div id="{hid}" class="clip hit {cls}" data-start="{at:.3f}" data-duration="{length:.3f}" '
            f'data-track-index="5">{body}</div>')


class BigWord(Block):
    id, name, kind = "bigword", "Big word", "hit"
    hint = "The key word slams in huge behind the captions."
    needs = "one strong word"
    length = 0.9
    css = """
      .bigword { inset: auto; left: 100px; top: 380px; width: 780px; height: 460px; display: flex;
                 align-items: center; justify-content: center; }
      .bigword span { font-family: var(--font-display); font-weight: 900; line-height: 0.9; text-transform: uppercase;
                      letter-spacing: -0.03em; color: var(--accent); text-align: center;
                      -webkit-text-stroke: 4px rgba(0,0,0,0.55);
                      text-shadow: 0 10px 0 rgba(0,0,0,0.45), 0 0 60px rgba(0,0,0,0.55); }"""

    def fire(self, ctx: Ctx, out: Out, *, hid: str, at: float, until: float, text: str) -> None:
        word = text.strip(",.!?;:\"'") or "!"
        size = int(min(200, max(90, 780 / (0.82 * max(len(word), 1)))))
        length = min(self.length, until - at)
        out.over.append(_clip(hid, "bigword", at, length, f'<span style="font-size:{size}px">{esc(word)}</span>'))
        enter(out, f"#{hid} span", 'scale: 1.8, opacity: 0, filter: "blur(18px)"',
              'scale: 1, opacity: 1, filter: "blur(0px)", duration: 0.22, ease: "power4.out"', at)
        out.tweens.append(f'tl.to("#{hid} span", {{opacity: 0, scale: 0.92, duration: 0.18, ease: "power2.in"}}, '
                          f'{at + max(length - 0.18, 0.1):.3f});')
        out.sfx.append(("tick", at))


class Counter(Block):
    id, name, kind = "counter", "Counter", "hit"
    hint = "A number counts up from zero as you say it."
    needs = "a number in the line (48K, 300, 5x, 90%)"
    length = 1.8
    css = """
      .counter { inset: auto; left: 120px; top: 320px; width: 660px; height: 300px; display: flex;
                 align-items: center; justify-content: center; }
      .ctr-box { padding: 18px 44px; border-radius: 36px; background: rgba(15,16,22,0.78);
                 border: 2px solid rgba(255,255,255,0.14); box-shadow: 0 30px 80px rgba(0,0,0,0.45); }
      .ctr-num { font-family: var(--font-display); font-weight: 900; font-size: 170px; line-height: 1;
                 color: var(--accent); font-variant-numeric: tabular-nums; letter-spacing: -0.03em; }"""

    def usable(self, ctx: Ctx) -> bool:
        return bool(numbers(ctx.text()))

    @staticmethod
    def target(text: str) -> tuple[float, int, str, str] | None:
        """(count to, decimals, prefix, suffix): "48K" counts 0 -> 48 and shows K."""
        found = numbers(text)
        if not found:
            return None
        value, written, suffix = found[0]
        digits = written[:len(written) - len(suffix)] if suffix else written
        shown = float(digits.replace(",", "")) if suffix.lower() in ("k", "m", "b") else value
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        prefix = "$" if "$" in text else ""
        return shown, decimals, prefix, suffix.upper() if suffix in "kmb" else suffix

    def fire(self, ctx: Ctx, out: Out, *, hid: str, at: float, until: float, text: str) -> None:
        got = self.target(text) or self.target(ctx.text())
        if got is None:
            return
        value, decimals, prefix, suffix = got
        length = min(self.length, until - at)
        start = f"{prefix}{0:.{decimals}f}{suffix}"
        out.over.append(_clip(hid, "counter", at, length,
                              f'<div class="ctr-box"><span class="ctr-num" id="{hid}n">{esc(start)}</span></div>'))
        enter(out, f"#{hid} .ctr-box", "scale: 0.5, opacity: 0", 'scale: 1, opacity: 1, duration: 0.3, ease: "back.out(2)"',
              at)
        count = max(min(length - 0.45, 1.1), 0.3)
        fmt = ("o.v.toLocaleString('en-US', {minimumFractionDigits: %d, maximumFractionDigits: %d})"
               % (decimals, decimals))
        out.tweens.append(
            f'(function () {{ const el = document.getElementById("{hid}n"); const o = {{v: 0}}; '
            f'tl.to(o, {{v: {value}, duration: {count:.2f}, ease: "power2.out", onUpdate: function () {{ '
            f'el.textContent = {js(prefix)} + {fmt} + {js(suffix)}; }}}}, {at + 0.1:.3f}); }})();')
        out.tweens.append(f'tl.to("#{hid} .ctr-box", {{opacity: 0, y: -20, duration: 0.2, ease: "power2.in"}}, '
                          f'{at + max(length - 0.2, 0.3):.3f});')
        out.sfx.append(("pop", at))


class Flash(Block):
    id, name, kind = "flash", "Beat flash", "hit"
    hint = "A white flash and a jolt of zoom on the beat."
    needs = "nothing; use it sparingly"
    length = 0.35
    on_frames = ("face", "broll", "popin", "pip", "split")
    css = """
      .flash { background: #ffffff; z-index: 5; opacity: 0; }"""

    def fire(self, ctx: Ctx, out: Out, *, hid: str, at: float, until: float, text: str) -> None:
        length = min(self.length, until - at)
        out.over.append(_clip(hid, "flash", at, length, ""))
        out.tweens.append(f'tl.fromTo("#{hid}", {{opacity: 0.85}}, {{opacity: 0, duration: 0.2, ease: "power2.out", '
                          f'immediateRender: false}}, {at:.3f});')
        if ctx.has_face:
            out.tweens.append(f'tl.fromTo("#kick", {{scale: 1.14}}, {{scale: 1, duration: 0.35, ease: "power3.out", '
                              f'immediateRender: false}}, {at:.3f});')
        out.sfx.append(("tick", at))


class LowerThird(Block):
    id, name, kind = "lowerthird", "Lower third", "hit"
    hint = "Your name and what you do slide in above the captions."
    needs = 'a name, and optionally a title after "|" (e.g. "Asha Rao | Founder, Kiln")'
    length = 2.6
    on_frames = ("face",)
    css = """
      .lower { inset: auto; left: 120px; top: 840px; width: 660px; height: 150px; }
      .lower::before { content: ""; position: absolute; left: -120px; top: -30px; width: 900px; height: 210px;
                       background: linear-gradient(90deg, rgba(0,0,0,0.7), rgba(0,0,0,0.45) 55%, rgba(0,0,0,0)); }
      .lt-bar { position: absolute; left: 0; top: 0; width: 10px; height: 150px; background: var(--accent);
                border-radius: 6px; transform-origin: 50% 0%; }
      .lt-text { position: absolute; left: 34px; top: 10px; display: flex; flex-direction: column; gap: 6px; }
      .lt-text b { font: 900 54px/1.05 var(--font-display); color: #ffffff; text-shadow: 0 3px 18px rgba(0,0,0,0.7); }
      .lt-text span { font: 700 32px var(--font-body); color: rgba(255,255,255,0.85);
                      text-shadow: 0 2px 14px rgba(0,0,0,0.7); }"""

    def fire(self, ctx: Ctx, out: Out, *, hid: str, at: float, until: float, text: str) -> None:
        title, _, sub = (text or (ctx.card.kicker if ctx.card is not None else "") or "").partition("|")
        if not title.strip():
            return
        length = min(self.length, until - at)
        sub_html = f"<span>{esc(sub.strip())}</span>" if sub.strip() else ""
        out.over.append(_clip(hid, "lower", at, length,
                              f'<div class="lt-bar"></div><div class="lt-text"><b>{esc(title.strip())}</b>{sub_html}</div>'))
        enter(out, f"#{hid} .lt-bar", "scaleY: 0", 'scaleY: 1, duration: 0.3, ease: "power3.out"', at)
        enter(out, f"#{hid} .lt-text", "opacity: 0, x: -40", 'opacity: 1, x: 0, duration: 0.35, ease: "power3.out"',
              at + 0.12)
        out.tweens.append(f'tl.to("#{hid}", {{opacity: 0, duration: 0.25}}, {at + max(length - 0.25, 0.4):.3f});')
        out.sfx.append(("whoosh", at))


HITS = [BigWord(), Counter(), Flash(), LowerThird()]
