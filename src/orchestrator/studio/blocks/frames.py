"""New full-frame blocks: picture wall, chat reveal, bar chart, stack push, quote card, terminal typer.

All are laid out for 1080x1920 with text inside the safe box (x 120-780, y 300-1000), so captions, the
platform buttons and the top bar never cover them. Each also works without a speaker on camera.
"""
from __future__ import annotations

import re

from orchestrator.studio.blocks.base import Block, Ctx, Out, enter, esc, media_el, numbers


def _frame(ctx: Ctx, cls: str, body: str, track: int = 4) -> str:
    return (f'<div id="{ctx.oid}" class="clip ov {cls}" data-start="{ctx.ls:.3f}" data-duration="{ctx.dur:.3f}" '
            f'data-track-index="{track}">{body}</div>')


BG = "background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1));"


class Wall(Block):
    id, name = "wall", "Picture wall"
    hint = "Your photos and clips land as a wall of proof, then the wall pushes in."
    needs = "two to four clips or photos"
    faceless = True
    TILES = {  # (left, top, width, height) per tile, by how many there are
        2: [(90, 230, 430, 780), (540, 230, 430, 780)],
        3: [(90, 230, 880, 380), (90, 630, 430, 380), (540, 630, 430, 380)],
        4: [(90, 230, 430, 380), (540, 230, 430, 380), (90, 630, 430, 380), (540, 630, 430, 380)],
    }
    css = f"""
      .ov.wall {{ {BG} }}
      .wall-grid {{ position: absolute; inset: 0; transform-origin: 50% 32%; }}
      .tile {{ position: absolute; overflow: hidden; border-radius: 26px; border: 4px solid rgba(255,255,255,0.9);
               box-shadow: 0 24px 60px rgba(0,0,0,0.5); background: var(--card); }}
      .tile-media {{ object-fit: cover; width: 100%; height: 100%; filter: var(--grade); }}
      .wall .kicker {{ position: absolute; left: 90px; top: 1040px; }}"""

    def usable(self, ctx: Ctx) -> bool:
        return len(ctx.media) >= 2

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        items = ctx.media[:4]
        tiles = []
        for n, (asset, (x, y, w, h)) in enumerate(zip(items, self.TILES[len(items)])):
            el = media_el(asset, ls, ctx.dur, "tile-media", f"{oid}t{n}m")
            tiles.append(f'<div class="tile" id="{oid}t{n}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                         f'{el}</div>')
        out.over.append(_frame(ctx, "wall", f'<div class="wall-grid">{"".join(tiles)}</div>'))
        for n in range(len(items)):
            turn = (-5, 4, 3, -4)[n]
            enter(out, f'#{oid}t{n}', f'opacity: 0, scale: 0.6, rotation: {turn}, y: 80',
                  'opacity: 1, scale: 1, rotation: 0, y: 0, duration: 0.45, ease: "back.out(1.4)"', ls + 0.05 + n * 0.12)
        out.sfx.append(("pop", ls + 0.05))
        enter(out, f'#{oid} .wall-grid', 'scale: 1',
              f'scale: 1.06, duration: {ctx.dur:.3f}, ease: "none"', ls)


class Chat(Block):
    id, name = "chat", "Chat reveal"
    hint = "The line plays out as messages appearing one by one."
    needs = "two to four short messages (the card's list, or the spoken line)"
    faceless = uses_card = True
    css = f"""
      .ov.chat {{ {BG} }}
      .chat-win {{ position: absolute; left: 120px; top: 300px; width: 660px; height: 700px; border-radius: 36px;
                   background: var(--card); border: 3px solid var(--card-edge); overflow: hidden;
                   box-shadow: 0 30px 80px rgba(0,0,0,0.35); }}
      .chat-head {{ display: flex; align-items: center; gap: 18px; padding: 26px 30px;
                    border-bottom: 2px solid var(--card-edge); font: 800 32px var(--font-body); color: var(--card-ink); }}
      .chat-av {{ width: 54px; height: 54px; border-radius: 50%; background: var(--accent); }}
      .chat-body {{ display: flex; flex-direction: column; gap: 18px; padding: 30px; }}
      .bub {{ max-width: 80%; padding: 20px 26px; border-radius: 30px; font: 700 34px/1.25 var(--font-body); }}
      .bub.them {{ align-self: flex-start; background: rgba(127,127,127,0.18); color: var(--card-ink);
                   border-bottom-left-radius: 8px; transform-origin: 0% 100%; }}
      .bub.me {{ align-self: flex-end; background: var(--accent); color: var(--accent-ink);
                 border-bottom-right-radius: 8px; transform-origin: 100% 100%; }}"""

    def usable(self, ctx: Ctx) -> bool:
        return len(ctx.items()) >= 2

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        msgs = ctx.items(4)
        who = esc((ctx.card.kicker if ctx.card is not None else "") or "Chat")
        bubbles = "".join(f'<div id="{oid}b{n}" class="bub {"me" if n % 2 else "them"}">{esc(m)}</div>'
                          for n, m in enumerate(msgs))
        out.over.append(_frame(ctx, "chat", '<div class="chat-win"><div class="chat-head"><span class="chat-av">'
                                            f'</span>{who}</div><div class="chat-body">{bubbles}</div></div>'))
        step = max(0.35, (ctx.dur - 0.6) / len(msgs))
        for n in range(len(msgs)):
            at = ls + 0.15 + n * step
            enter(out, f'#{oid}b{n}', 'opacity: 0, scale: 0.6, y: 20',
                  'opacity: 1, scale: 1, y: 0, duration: 0.3, ease: "back.out(2)"', at)
            out.sfx.append(("pop", at))


_NOT_A_LABEL = frozenset("a an and are at but by for from had has have hours i in is it just more now of on only or so that "
                         "the then they this to was we went were will with you your".split())


def _spoken_rows(text: str) -> list[tuple[str, float, str]]:
    """Bars from a spoken line, each labelled with the line's own words: "Sleep takes 8 hours and work takes 8 more"
    gives Sleep 8, Work 8. "From X to Y" reads as Before and After; with nothing to go on a bar has no label."""
    found = numbers(text)[:4]
    if len(found) == 2 and re.search(r"\bfrom\s+\$?" + re.escape(found[0][1]) + r".*\bto\s+\$?" + re.escape(found[1][1]), text, re.I):
        return [("Before", *found[0][:2]), ("After", *found[1][:2])]
    rows, at = [], 0
    for value, written, _ in found:
        here = text.index(written, at)
        clause = [c for c in re.split(r"[,.;:!?]|\band\b|\bbut\b", text[at:here]) if c.strip()]
        words = [w for w in (clause[-1].split() if clause else []) if w.lower().strip("$") not in _NOT_A_LABEL]
        rows.append((words[0].capitalize() if words else "", value, written))
        at = here + len(written)
    return rows


class Bars(Block):
    id, name = "bars", "Bar chart"
    hint = "Numbers become bars that grow, biggest last."
    needs = "two or more numbers (in the card's list or the spoken line)"
    faceless = uses_card = True
    css = f"""
      .ov.bars {{ {BG} }}
      .bars .kicker {{ position: absolute; left: 120px; top: 300px; }}
      .bars-in {{ position: absolute; inset: 0; transform-origin: 450px 700px; }}
      .bars-title {{ position: absolute; left: 120px; top: 350px; width: 660px; font: 900 60px/1.05 var(--font-display);
                     color: var(--ink); letter-spacing: -0.02em; }}
      .bar {{ position: absolute; bottom: 980px; border-radius: 18px 18px 6px 6px; background: var(--accent);
              transform-origin: 50% 100%; }}
      .bar.dim {{ background: var(--muted); opacity: 0.55; }}
      .bar-val {{ position: absolute; text-align: center; font: 900 44px var(--font-display); color: var(--ink); }}
      .bar-lab {{ position: absolute; top: 950px; text-align: center; font: 700 28px var(--font-body); color: var(--muted); }}"""

    @staticmethod
    def data(ctx: Ctx) -> list[tuple[str, float, str]]:
        """(label, value, as written)."""
        rows = []
        if ctx.card is not None:
            for item in ctx.card.items:
                found = numbers(item)
                if found:
                    value, written, _ = found[0]
                    label = item.replace(written, "").strip(" :-–") or written
                    rows.append((label, value, written))
        if len(rows) < 2:
            rows = _spoken_rows(ctx.text())
        return rows[:4]

    def usable(self, ctx: Ctx) -> bool:
        rows = self.data(ctx)
        return len(rows) >= 2 and max(v for _, v, _ in rows) > 0

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        rows = self.data(ctx)
        top = max(v for _, v, _ in rows)
        n = len(rows)
        gap, area_h = 28, 430
        width = (660 - gap * (n - 1)) / n
        title = esc(ctx.card.headline) if ctx.card is not None else ""
        kicker = f'<div class="kicker">{esc(ctx.card.kicker)}</div>' if ctx.card is not None and ctx.card.kicker else ""
        parts = [kicker, f'<div class="bars-title">{title}</div>' if title else ""]
        for k, (label, value, written) in enumerate(rows):
            h = max(24.0, area_h * value / top)
            x = 120 + k * (width + gap)
            dim = "" if value == top else " dim"
            parts.append(f'<div id="{oid}r{k}" class="bar{dim}" style="left:{x:.0f}px;width:{width:.0f}px;'
                         f'height:{h:.0f}px;top:{940 - h:.0f}px;bottom:auto"></div>')
            parts.append(f'<div id="{oid}v{k}" class="bar-val" style="left:{x:.0f}px;width:{width:.0f}px;'
                         f'top:{940 - h - 60:.0f}px">{esc(written)}</div>')
            parts.append(f'<div class="bar-lab" style="left:{x:.0f}px;width:{width:.0f}px">{esc(label[:18])}</div>')
        out.over.append(_frame(ctx, "bars", f'<div class="bars-in">{"".join(parts)}</div>'))
        order = sorted(range(n), key=lambda k: rows[k][1])  # biggest grows last
        for rank, k in enumerate(order):
            at = ls + 0.25 + rank * 0.2
            enter(out, f'#{oid}r{k}', 'scaleY: 0',
                  'scaleY: 1, duration: 0.6, ease: "power3.out"', at)
            enter(out, f'#{oid}v{k}', 'opacity: 0, y: 30',
                  'opacity: 1, y: 0, duration: 0.3', at + 0.4)
        out.sfx.append(("tick", ls + 0.25 + (n - 1) * 0.2 + 0.4))


class Stack(Block):
    id, name = "stack", "Stack push"
    hint = "Each point slides up from below and pushes the last one up."
    needs = "two to four points (the card's list, or the spoken line)"
    faceless = uses_card = True
    CARD_TOP, PUSH = 470, 168
    css = f"""
      .ov.stack-push {{ {BG} }}
      .stk {{ position: absolute; left: 120px; top: 260px; width: 660px; height: 760px; overflow: hidden;
              -webkit-mask-image: linear-gradient(180deg, transparent 0, #000 140px);
                      mask-image: linear-gradient(180deg, transparent 0, #000 140px); }}
      .stk-card {{ position: absolute; left: 0; width: 660px; top: {CARD_TOP}px; display: flex; align-items: center;
                   gap: 24px; padding: 30px 34px; border-radius: 30px; background: var(--card);
                   border: 3px solid var(--card-edge); font: 800 40px/1.15 var(--font-body); color: var(--card-ink);
                   transform-origin: 50% 0%; }}
      .stk-card .num {{ flex: none; }}"""

    def usable(self, ctx: Ctx) -> bool:
        return len(ctx.items()) >= 2

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls = ctx.oid, ctx.ls
        items = ctx.items(4)
        cards = "".join(f'<div id="{oid}s{n}" class="stk-card"><span class="num">{n + 1}</span>'
                        f'<span>{esc(text)}</span></div>' for n, text in enumerate(items))
        out.over.append(_frame(ctx, "stack-push", f'<div class="stk">{cards}</div>'))
        step = max(0.45, (ctx.dur - 0.5) / len(items))
        for j in range(len(items)):
            at = ls + 0.1 + j * step
            enter(out, f'#{oid}s{j}', 'y: 420, opacity: 0',
                  'y: 0, opacity: 1, duration: 0.42, ease: "power3.out"', at)
            for i in range(j):
                back = j - i
                out.tweens.append(f'tl.to("#{oid}s{i}", {{y: {-back * self.PUSH}, scale: {1 - 0.05 * back:.2f}, '
                                  f'opacity: {max(0.25, 1 - 0.28 * back):.2f}, duration: 0.42, ease: "power3.out"}}, '
                                  f'{at:.3f});')
            out.sfx.append(("whoosh" if j else "pop", at))


class Quote(Block):
    id, name = "quote", "Quote card"
    hint = "One line as a quote, a marker sweeps under the key word."
    needs = "a card (its headline is the quote, its kicker who said it)"
    faceless = uses_card = True
    css = f"""
      .ov.quote {{ {BG} }}
      .q-inner {{ position: absolute; left: 120px; top: 300px; width: 660px; height: 700px; display: flex;
                  flex-direction: column; justify-content: center; gap: 24px; }}
      .q-mark {{ font: 900 200px/0.6 Georgia, serif; color: var(--accent); height: 110px; }}
      .q-text {{ font-family: var(--font-display); font-weight: 800; font-size: 70px; line-height: 1.12;
                 letter-spacing: -0.02em; color: var(--ink); }}
      .q-text .qw {{ display: inline-block; }}
      .q-hl {{ background-image: linear-gradient(var(--accent), var(--accent)); background-repeat: no-repeat;
               background-position: 0 88%; background-size: 0% 36%; padding: 0 4px; }}
      .q-by {{ font: 700 32px var(--font-body); color: var(--muted); }}"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.card is not None and bool(ctx.card.headline.strip())

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls, card = ctx.oid, ctx.ls, ctx.card
        hl = (card.highlight or "").lower().strip()
        words = []
        for w in card.headline.split():
            cls = "qw q-hl" if hl and w.lower().strip(",.!?;:\"'") in hl.split() else "qw"
            words.append(f'<span class="{cls}">{esc(w)}</span>')
        by = f'<div class="q-by">— {esc(card.kicker)}</div>' if card.kicker else ""
        out.over.append(_frame(ctx, "quote", '<div class="q-inner"><div class="q-mark">&ldquo;</div>'
                                             f'<div class="q-text">{" ".join(words)}</div>{by}</div>'))
        enter(out, f'#{oid} .q-mark', 'opacity: 0, y: 40',
              'opacity: 1, y: 0, duration: 0.35', ls + 0.05)
        enter(out, f'#{oid} .qw', 'opacity: 0, y: 24',
              'opacity: 1, y: 0, duration: 0.35, stagger: 0.05, ease: "power2.out"', ls + 0.15)
        if any("q-hl" in w for w in words):
            sweep = min(ls + 0.3 + 0.05 * len(words), ctx.le - 0.6)
            enter(out, f'#{oid} .q-hl', 'backgroundSize: "0% 36%"',
                  'backgroundSize: "100% 36%", duration: 0.45, ease: "power2.inOut"', sweep)
        if card.kicker:
            enter(out, f'#{oid} .q-by', 'opacity: 0',
                  'opacity: 1, duration: 0.3', ls + 0.5)


class Typer(Block):
    id, name = "typer", "Terminal typer"
    hint = "A terminal types the command, then prints the result."
    needs = "a card (headline is the command, body or list is the output)"
    faceless = uses_card = True
    css = """
      .ov.typer { background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); }
      .term { position: absolute; left: 120px; top: 300px; width: 660px; height: 660px; border-radius: 24px;
              background: #0d1016; border: 2px solid rgba(255,255,255,0.12); overflow: hidden;
              box-shadow: 0 30px 80px rgba(0,0,0,0.5); }
      .term-bar { display: flex; gap: 12px; padding: 22px 24px; background: rgba(255,255,255,0.06); }
      .term-bar i { width: 18px; height: 18px; border-radius: 50%; background: #5c6370; }
      .term-bar i:first-child { background: #ff5f57; } .term-bar i:nth-child(2) { background: #febc2e; }
      .term-bar i:nth-child(3) { background: #28c840; }
      .term-body { padding: 30px 32px; font: 600 34px/1.45 "JetBrains Mono", "SF Mono", Menlo, Consolas, monospace;
                   color: #e6edf3; white-space: pre-wrap; word-break: break-word; }
      .term-body .pr { color: var(--accent); }
      .term-out { color: #9da7b3; }
      .term-out.ok { color: #7ee787; }
      .term-cur { display: inline-block; width: 18px; height: 36px; background: var(--accent); vertical-align: -6px; }"""

    def usable(self, ctx: Ctx) -> bool:
        return ctx.card is not None and bool(ctx.card.headline.strip())

    def render(self, ctx: Ctx, out: Out) -> None:
        oid, ls, card = ctx.oid, ctx.ls, ctx.card
        command = card.headline.strip()[:60]
        chars = "".join(f'<span class="ch">{esc(c)}</span>' for c in command)
        lines = [card.body] if card.body else []
        lines += [f"✓ {i}" for i in card.items[:4]]
        outs = "".join(f'<div class="term-out{" ok" if line.startswith("✓") else ""}">{esc(line)}</div>'
                       for line in lines)
        out.over.append(_frame(ctx, "typer", '<div class="term"><div class="term-bar"><i></i><i></i><i></i></div>'
                                             f'<div class="term-body"><span class="pr">$ </span>{chars}'
                                             f'<span class="term-cur"></span>{outs}</div></div>'))
        per = min(0.05, max(0.02, ctx.dur * 0.45 / max(len(command), 1)))
        start = ls + 0.2
        enter(out, f'#{oid} .ch', 'opacity: 0',
              f'opacity: 1, duration: 0.01, stagger: {per:.3f}, ease: "none"', start)
        done = start + per * len(command) + 0.15
        if lines:
            enter(out, f'#{oid} .term-out', 'opacity: 0',
                  'opacity: 1, duration: 0.01, stagger: 0.25, ease: "none"', min(done, ctx.le - 0.5))
        out.sfx.append(("tick", start))


FRAMES = [Wall(), Chat(), Bars(), Stack(), Quote(), Typer()]
