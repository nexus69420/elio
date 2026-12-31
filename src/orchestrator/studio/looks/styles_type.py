"""Looks led by words: Clean Cut, Behind You, Say It Loud, One Colour, Marker Notes."""
from __future__ import annotations

import math
import random
import re
import unicodedata
from typing import Optional

from orchestrator.studio import icons
from orchestrator.studio.blocks.base import esc
from orchestrator.studio.looks.stage import LOWEST, ORDINAL, STOP, H, L, Look, Said, Shot, Spot, Stage, W, bare, clean

# Letter widths in hundredths of the type size (A-Z, then 0-9, then a-z), so a word can be set to fill a width exactly.
WIDTHS = {
    "heavy": "786970796058768037577655997986688671626078749980746770707070707070707070" "5969536963427067343567349867666969445142666497686456",
    "neue": "687074746559767430567259917478677872656174639467676556565656565656565656" "5761576157336159262857269159616161395435595281545252",
    "condensed": "565754575048565726485646765956545657544656527854524852525252525252525252",
    "impact": "515555554240555629335438725455505554524655528148474054385053505454395454",
    "marker": "665554544848586024515748946263526160515757598867656465656565656565656565" "5150455345384650242651237950485350404140505070565651",
}
WIDTHS["serif"] = "626369746555757938387259957379657972556669639269636250505050505050505050" "5354465747304957313156319558535756444633585381555349"
SIGNS = {  # the same for signs that are far from the usual 0.3
    "heavy": {"%": .94, "₹": .55, "$": .7, "&": .84, "+": .67, "?": .59, "—": .6, "#": .62, "@": .8, "…": 1},
    "neue": {"%": 1, "₹": .55, "$": .56, "&": .69, "+": .6, "?": .56, "—": 1, "#": .56, "@": .8, "…": 1},
    "condensed": {"%": .78, "₹": .5, "$": .52, "&": .61, "+": .6, "?": .5, "—": 1, "#": .52, "@": .8, "…": 1},
    "impact": {"%": .69, "₹": .55, "$": .55, "&": .58, "+": .53, "?": .52, "—": 1, "#": .63, "@": .77, "…": .55},
    "marker": {"%": .63, "₹": .57, "$": .43, "&": .63, "+": .54, "?": .48, "—": 1, "#": .75, "@": .86, "…": .66},
    "serif": {"%": .8, "₹": .58, "$": .47, "&": .75, "+": .67, "?": .46, "—": 1, "#": .67, "@": .79, "…": 1},
}
# Hindi is set in Kohinoor Devanagari in every style: the letters from U+0904.
KOHINOOR = [76, 76, 106, 55, 55, 51, 74, 91, 74, 58, 58, 58, 58, 106, 106, 106, 105, 80, 84, 60, 67, 65, 68, 70, 77, 80, 76, 54, 61, 57, 57, 79, 59, 71, 56, 65,
            55, 55, 59, 83, 59, 63, 61, 63, 44, 47, 74, 73, 73, 57, 78, 60, 72, 54]
HINDI = re.compile("[\u0900-\u0963]")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF][\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]*")
STRONG = frozenset("never nobody nothing stop zero free kabhi कभी".split())  # small words that carry the whole sentence
DULL = frozenset("है हैं हूँ हूं हो था थी थे का की के को से में और या ये यह वो वह भी तो ने पर क्या हर फिर एक कि जो इस उस अपने अपना अपनी आप हम मैं मुझे तुम कर रहा रही रहे "
                 "tum aap hum kar har phir raha rahi rahe apna apni apne ek agar jab tab".split())  # Hindi and Hinglish words that say nothing on their own
NOT = frozenset("not no nahi nahin nahii नहीं नही मत cannot without".split())
LEAVE = frozenset("in on at by for from with to of into about as when while because which who that every".split())  # a clause can end before these
END = re.compile(r"[.!?।…][\"”’)]*$")


def ems(text: str, font: str) -> float:
    """How wide `text` is, in ems."""
    table, total = WIDTHS[font], 0.0
    text = "".join(ch if HINDI.match(ch) else unicodedata.normalize("NFD", ch) for ch in text)
    for n, ch in enumerate(text if len(table) > 72 else text.upper()):
        at, code = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789abcdefghijklmnopqrstuvwxyz".find(ch), ord(ch)
        if at >= 0:
            total += int(table[at * 2:at * 2 + 2]) / 100
        elif 0x0904 <= code <= 0x0939:
            joined = text[n + 1:n + 2] == "\u094d"  # half a letter before the next one; a half "r" sits on top of it
            total += KOHINOOR[code - 0x0904] / 100 * (0 if ch == "र" and (joined or text[n - 1:n] == "\u094d") else 0.65 if joined else 1)
        elif 0x0966 <= code <= 0x096F:
            total += 0.54
        elif ch in "ािीॉॊोौ":
            total += 0.29
        elif not unicodedata.category(ch).startswith("M") and ch not in "\u200d\u200c":
            total += SIGNS[font].get(ch, 0.54 if ch == "।" else 0.32 if code < 256 or ch in "’‘“”–" else 1.0)
    return total


def size_for(text: str, font: str, width: float, most: float, least: float = 40) -> int:
    """The type size that sets `text` across `width`. `least` lets a row wrap, but its longest word always fits."""
    longest = max((ems(w, font) for w in text.split()), default=0.3)
    return int(min(most, max(least, width / max(ems(text, font), 0.3)), width / max(longest, 0.3)))


def refuses(words: list[Said], n: int) -> bool:
    """Is this the word that says no: not, never mind how it is spelt."""
    word = clean(words[n].text).lower().replace("’", "'")
    if word == "mat":  # "mat karo" is "don't"; a yoga mat is not
        return n + 1 < len(words) and bare(words[n + 1].text).endswith("o")
    return word in NOT or word.endswith("n't")


def turned(words: list[Said]) -> dict[int, tuple[int, int]]:
    """Words a "not" turns around: {position: (from, to)}, the stretch that says it truthfully ("not the problem", "mushkil nahi").
    On its own such a word would say the opposite."""
    out: dict[int, tuple[int, int]] = {}
    for n in range(len(words)):
        if not refuses(words, n) or n + 1 < len(words) and bare(words[n + 1].text) in ("only", "just"):
            continue
        said = clean(words[n].text).lower()
        hindi = said in ("nahi", "nahin", "nahii", "mat") or bool(HINDI.search(said))
        if hindi and n and telling(words[n - 1]) and not re.search(r"[,.;:!?।]$", words[n - 1].text):
            out[n - 1] = (n - 1, n)
            continue
        found = 0
        for k in range(n + 1, len(words)):
            if re.search(r"[,.;:!?।]$", words[k - 1].text) or found and (hindi or found > 2 or not telling(words[k])):
                break
            if telling(words[k]):
                found += 1
                out[k] = (n, k)
    return out


def telling(w: Said) -> bool:
    """Does this word mean something on its own?"""
    text = clean(w.text).lower()
    return bool(re.search(r"\d", text)) or text in STRONG or len(text) > 2 and bool(bare(text)) and bare(text) not in STOP | ORDINAL and text not in DULL


def pick(words: list[Said], but: str = "") -> Said:
    """The word to blow up: a number, else a strong word that is short enough to be set big. Never one that a "not" turns
    around, if there is another, and rather not `but`, the last one shown. With nothing else to say, the "not" itself."""
    from orchestrator.studio.edit import FILLER

    no = turned(words)

    def rank(n: int) -> tuple:
        w = words[n]
        b, size = bare(w.text), len(clean(w.text))
        return (telling(w), n not in no, clean(w.text).lower() != but, bool(re.search(r"\d", b)), clean(w.text).lower() in STRONG,
                b not in FILLER, size < 11, size, w.i)
    best = max(range(len(words)), key=rank)
    return words[no[best][0] if refuses(words, no[best][0]) else no[best][1]] if best in no else words[best]


def loudest(words: list[Said], ln: L) -> int:
    """The word in this caption worth stressing, or -1: the line's key word, else a strong one."""
    no = turned(ln.words)
    fair = [w for w in words if telling(w) and next((n for n, x in enumerate(ln.words) if x.i == w.i), -1) not in no]
    if any(w.i == ln.key.i for w in words) and (ln.key in fair or any(w.i == ln.key.i and refuses(ln.words, n) for n, w in enumerate(ln.words))):
        return ln.key.i
    if says_no := next((w.i for n, w in enumerate(ln.words) if refuses(ln.words, n) and any(x.i == w.i for x in words)), None):
        return says_no
    return pick(fair).i if fair else -1


def chunks(st: Stage, ln: L, size: int = 0) -> list[tuple[list[Said], float, float]]:
    """The line's words as captions, (words, from, to), broken where a reader would breathe: never across a full stop,
    rarely after "the" or "of", and holding through short pauses instead of blinking off."""
    words, size = ln.words, size or max(st.edit.caption_words, 1)
    best: list[tuple[float, int]] = [(0.0, 0)]
    for j in range(1, len(words) + 1):
        options = []
        for i in range(max(0, j - size - 1), j):
            part = words[i:j]
            if any(END.search(w.text) for w in part[:-1]) and i < j - 1:
                continue
            stops = bool(re.search(r"[.,!?;:।…]$", part[-1].text)) or j == len(words)
            cost = (len(part) - size) ** 2 * 0.5 + 1.5 * any(re.search(r"[,;:]$", w.text) for w in part[:-1])
            cost += 2.0 * (len(part) == 1 and not (stops and (i == 0 or END.search(words[i - 1].text))))
            cost += 1.5 * (bare(part[-1].text) in STOP and not stops) + 2.5 * (part[-1].end - part[0].start < 0.5)
            long = len(" ".join(w.text for w in part)) - 22
            cost += (1.5 + 0.3 * long) * (long > 0 and len(part) > 1)
            options.append((best[i][0] + cost, i))
        best.append(min(options))
    parts, j = [], len(words)
    while j:
        parts.insert(0, words[best[j][1]:j])
        j = best[j][1]
    out = []
    for n, part in enumerate(parts):
        a = ln.start if n == 0 else part[0].start
        b = parts[n + 1][0].start if n + 1 < len(parts) else ln.end
        out.append((part, a, b if b - part[-1].end < 0.7 else part[-1].end + 0.4))
    return out


def sentences(ln: L) -> list[tuple[list[Said], float, float]]:
    """The line's sentences, (words, from, to); one that is over in a moment stays with its neighbour."""
    parts: list[list[Said]] = [[]]
    for n, w in enumerate(ln.words):
        parts[-1].append(w)
        left = ln.words[n + 1:]
        if left and END.search(w.text) and left[0].start - parts[-1][0].start > 1 and ln.end - left[0].start > 1:
            parts.append([])
    return [(p, p[0].start if n else ln.start, parts[n + 1][0].start if n + 1 < len(parts) else ln.end) for n, p in enumerate(parts)]


def opened(part: list[Said], a: float) -> list[Said]:
    """The first caption is complete on the first frame, which is also the thumbnail."""
    return [Said(w.i, w.text, 0.0, w.end) for w in part] if a <= 0.01 else part


def para(words: list[Said], font: str, width: float, room: float, most: int, leading: float, least: int = 56) -> tuple[int, list[list[Said]]]:
    """A whole sentence set as one even block: the biggest type size that fits, and its rows."""
    def wrap(size: float, wide: float) -> list[list[Said]]:
        rows: list[list[Said]] = [[]]
        for w in words:
            if rows[-1] and ems(" ".join(x.text for x in [*rows[-1], w]), font) * size > wide:
                rows.append([])
            rows[-1].append(w)
        return rows
    size = most
    usual = [e for w in words if (e := ems(w.text, font)) * 110 <= width] or [0.0]  # a giant word gets a row and a size of its own
    while size > least and (len(wrap(size, width)) * size * leading > room or max(usual) * size > width):
        size -= 4
    rows, wide = wrap(size, width), width
    while wide > width * 0.4 and len(wrap(size, wide - 20)) == len(rows) and max(usual) * size <= wide - 20:
        wide -= 20  # even rows, no lonely last word
    return size, wrap(size, wide)


def row_size(row: list[Said], font: str, width: float, size: int) -> str:
    """The style for a row that is one word too long for the block's size."""
    own = int(width / max(ems(" ".join(w.text for w in row), font), 0.3))
    return f"font-size:{own}px" if own < size else ""


def own_headline(ln: L) -> str:
    """The headline when the creator wrote their own, "" when it is just the line's words."""
    head = clean(ln.line.card.headline) if ln.line.card else ""
    a, b = [bare(w) for w in head.split()], [bare(w.text) for w in ln.words]
    return "" if any(b[k:k + len(a)] == a for k in range(len(b) - len(a) + 1)) else head


def as_words(text: str, ln: L) -> list[Said]:
    return [Said(-100 * ln.n - k - 1, t, ln.start, ln.end) for k, t in enumerate(text.split())]


def label(ln: L) -> str:
    """What the line says, short enough to read at a glance: the creator's headline, its number with the unit, or the clause
    around the key word ("Put the charger"). Half a thought names nothing, so then there is no label."""
    if own := own_headline(ln):
        return own
    if ln.stat:
        return clean(ln.stat)
    lo = hi = next((n for n, w in enumerate(ln.words) if w.i == ln.key.i), 0)
    while lo and not re.search(r"[,.;:!?।]$", ln.words[lo - 1].text):
        lo -= 1
    while hi + 1 < len(ln.words) and not re.search(r"[,.;:!?।]$", ln.words[hi].text):
        hi += 1
    words = ln.words[lo:hi + 1]
    while words and bare(words[0].text) in {"and", "but", "so", "or", "then", "phir", "aur"} | ORDINAL or words and clean(words[0].text) in ("फिर", "और"):
        words = words[1:]

    def fits(part: list[Said]) -> bool:
        return 1 < len(part) < 8 and len(clean(" ".join(w.text for w in part))) < 34 and any(map(telling, part))
    whole = words
    while words and not fits(words):  # leave off where, when and how, from the end, but never a condition or a "not"
        cut = next((n for n in range(len(words) - 1, 0, -1) if bare(words[n].text) in LEAVE), 0)
        words = words[:cut]
    left = whole[len(words):]
    if not words or bare(words[0].text) in ("if", "when", "while", "because", "unless", "until", "agar", "jab") or any(bare(w.text) in ("if", "unless", "until", "without", "agar") or refuses(left, n) for n, w in enumerate(left)):
        return ""
    text = clean(EMOJI.sub("", " ".join(w.text for w in words)))
    return text[:1].upper() + text[1:]


def last_key(st: Stage, ln: L) -> str:
    return clean(st.lines[ln.n - 1].key.text).lower() if ln.n and ln.n <= len(st.lines) else ""


def settle(st: Stage, ln: L) -> L:
    """The line's strong word: not "first", not the last line's word again, and not "problem" when it is not the problem."""
    at = next((n for n, w in enumerate(ln.words) if w.i == ln.key.i), 0)
    if not telling(ln.key) or at in turned(ln.words) or clean(ln.key.text).lower() == last_key(st, ln):
        ln.key = pick(ln.words, last_key(st, ln))
    return ln


def drawing(ln: L) -> str:
    """The icon for the line. "First," and "Then" only count the point off, so they never pick it."""
    words = [w for n, w in enumerate(ln.words) if n or bare(w.text) not in ORDINAL and bare(w.text) != "then"]
    return next((name for w in sorted(words, key=lambda w: abs(w.i - ln.key.i)) if (name := icons.find(w.text))), "")


def ink_on(color: str) -> str:
    """Black or white, whichever reads on this colour."""
    h = color.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return "#ffffff"
    r, g, b = (int(h[k:k + 2], 16) for k in (0, 2, 4))
    return "#0c0c0c" if (r * 299 + g * 587 + b * 114) / 1000 > 150 else "#ffffff"


def under_chin(st: Stage, ln: L, spot: Spot, floor: float = 1180, grow: float = 0, cut: bool = False) -> Optional[float]:
    """One steady caption height for every shot, lower only when the camera move brings the chin down to it."""
    grow = grow or {"push": 1.07, "pull": 1.07, "punch": 1.13}.get(ln.line.camera, 1.0)
    y = max(floor, st.near(spot, grow, cut=cut).chin + 36)
    return y if y <= 1440 else None


def shade(st: Stage, ln: L, y: Optional[float], dark: float = 0.45) -> None:
    """A soft shadow behind the captions only, so white type reads on a white shirt too."""
    top = min(y or 1300, 1500)
    stops = ", ".join(f"rgba(6,7,12,{dark * much:.3f}) {top + at:.0f}px" for at, much in ((-300, 0), (-170, .2), (-50, .7), (60, 1), (200, .95), (360, .6), (530, .3), (720, .18)))
    st.clip("over", "", ln.start, ln.end, "", f"background:linear-gradient(180deg, {stops})")


def picture(look: Look, st: Stage, ln: L, dark: float = 0.7) -> Shot:
    """The creator's picture with the captions' shadow on top of it, whatever its colours."""
    sh = look.full_picture(st, ln)
    if dark:
        shade(st, ln, sh.cap_y, dark)
    return sh


def lifted(st: Stage, fh: float, cy: float, low: float = 1130) -> Spot:
    """The speaker placed so there is room for big type under the chin: a little closer in, a big head can move up."""
    spot = st.put(540, cy, fh)
    while spot.chin > low and spot.fh < 620:
        spot = st.put(540, cy, spot.fh * 1.04)
    return spot


def arrive(st: Stage, ln: L, layers: str = "#cam", much: float = 1.09) -> None:
    """The first shot lands instead of just being there."""
    if ln.n == 0:
        st.tw(f'gsap.set("{layers}", {{transformOrigin: "50% 38%"}});')
        st.tw(f'tl.fromTo("{layers}", {{scale: {much}}}, {{scale: 1, duration: .7, ease: "power3.out"}}, 0);')


class CleanCut(Look):
    id = "clean-cut"
    fonts = ("Avenir Next Heavy", "Avenir Next Bold")
    colors = {"bg": "#0d0e12", "ink": "#ffffff", "accent": "#ffd60a", "accent_ink": "#111111"}
    caption_words = 3
    SHADOW = "0 3px 18px rgba(0,0,0,.5)"
    css = """
      .cc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; line-height: 1.12; color: #fff; letter-spacing: -.02em; gap: 6px 2px; }
      .cc span { padding: 0 15px; position: relative; z-index: 0; text-shadow: 0 3px 18px rgba(0,0,0,.5); }
      .cc i { position: absolute; inset: 3px 0 0; border-radius: 20px; background: var(--accent); z-index: -1; opacity: 0; transform-origin: 0 50%; }
      .cc-tag { inset: auto; left: 60px; width: 960px; display: flex; justify-content: center; }
      .cc-tag .in { display: flex; align-items: center; gap: 24px; background: #fff; color: #111; border-radius: 34px; padding: 20px 40px 20px 20px; white-space: nowrap;
            line-height: 1.08; font-family: 'Avenir Next Bold', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.025em; box-shadow: 0 20px 50px rgba(0,0,0,.3); }
      .cc-tag .in { position: relative; overflow: hidden; } .cc-tag u { position: absolute; left: 0; bottom: 0; width: 100%; height: 8px; background: var(--accent); transform-origin: 0 50%; }
      .cc-shot { position: absolute; inset: 0; }
      .cc-tag b { display: grid; place-items: center; width: 96px; height: 96px; border-radius: 22px; background: var(--accent); color: var(--accent-ink); }
      .cc-tag b.bar { width: 14px; height: 74px; border-radius: 7px; margin: 11px 0 11px 14px; }
      .cc-page { background: var(--accent); color: var(--accent-ink); display: grid; place-content: center; justify-items: center; gap: 56px; padding-bottom: 300px; }
      .cc-page .cc { display: grid; justify-items: center; color: var(--accent-ink); } .cc-page .cc div { white-space: nowrap; letter-spacing: -.02em; }
      .cc-page .cc span { text-shadow: none; opacity: .32; display: inline-block; } .cc-page .cc i { background: var(--accent-ink); }"""

    def light(self, st: Stage, words: list[Said], end: float, ids: str, on: str, off: str) -> None:
        """A block of colour slides under each word as it is said and waits there for the next one."""
        for n, w in enumerate(words):
            a, b = 0.0 if w.start <= 0.25 else w.start, words[n + 1].start if n + 1 < len(words) else end
            sel = f"#{ids}{w.i}"
            st.tw(f'tl.set("{sel} i", {{opacity: 1, scaleX: .55}}, {a:.3f}); tl.to("{sel} i", {{scaleX: 1, duration: .14, ease: "power3.out"}}, {a:.3f});' if a
                  else f'gsap.set("{sel} i", {{opacity: 1}});')
            st.tw(f'gsap.set("{sel}", {{color: "{on}", opacity: 1, textShadow: "none"}});' if not a
                  else f'tl.set("{sel}", {{color: "{on}", opacity: 1, textShadow: "none"}}, {a:.3f});')
            if b < end - 0.02:
                st.tw(f'tl.set("{sel} i", {{opacity: 0}}, {b:.3f}); tl.set("{sel}", {{color: "{off}"{f', textShadow: "{self.SHADOW}"' if off == "#fff" else ""}}}, {b:.3f});')

    def tag(self, st: Stage, ln: L, top: float) -> None:
        name, text = drawing(ln), label(ln)
        if not text:
            return
        cuts = [n for n, ch in enumerate(text) if ch == " "] if len(text) > 18 else []
        cut = min(cuts, key=lambda n: abs(2 * n - len(text)), default=len(text))
        rows = [r for r in (text[:cut], text[cut + 1:]) if r]  # a long one takes two rows instead of small type
        at = max(ln.start + 0.12, min(ln.key.start - 0.1, ln.start + 1, ln.end - 1.2)) if ln.start else ln.start
        i = st.clip("over", "cc-tag", at, ln.end, f'<div class="in" style="font-size:{min(size_for(r, "heavy", 720, 68, 30) for r in rows)}px">'
                    f'{f"<b>{icons.svg(name, 60, 2.4)}</b>" if name else "<b class=bar></b>"}<span class="t">{" <br>".join(map(esc, rows))}</span><u></u></div>', f"top:{top:.0f}px")
        st.enter(f"#{i} .in", "y: 46, scale: .82, opacity: 0", 'y: 0, scale: 1, opacity: 1, duration: .42, ease: "back.out(1.7)"', at)
        st.enter(f"#{i} b", "scale: 0", 'scale: 1, duration: .34, ease: "back.out(2.2)"', at + 0.04)
        st.enter(f"#{i} .t", "x: -22, opacity: 0", 'x: 0, opacity: 1, duration: .3, ease: "power3.out"', at + 0.05)
        st.drift(f"#{i} u", "scaleX: 0", "scaleX: 1", at, ln.end)  # the label underlines itself in step with the point
        st.tw(f'gsap.set("#{i} u", {{scaleX: 0}});')
        st.leave(f"#{i} .in", "y: -26, opacity: 0", ln.end - 0.2)
        st.sound("pop", at)

    def page(self, st: Stage, ln: L) -> Shot:
        """The whole line on one page, lighting up as it is said, so there is nothing to caption twice."""
        name, own = drawing(ln), own_headline(ln)
        words = as_words(own, ln) if own else ln.words
        size, rows = para(words, "heavy", 890, 780 if name else 980, 180, 1.2)
        inner = "".join(f'<div style="{row_size(row, "heavy", 860, size)}">{''.join(f'<span id="p{ln.n}_{w.i}" style="{"opacity:1" if own else ""}"><i></i>{esc(w.text)}</span>' for w in row)}</div>' for row in rows)
        i = st.clip("over", "cc-page", ln.start, ln.end, (icons.svg(name, 230, 1.9) if name else "") + f'<div class="cc" style="font-size:{size}px">{inner}</div>')
        st.enter(f"#{i} .cc > div", "y: 90, opacity: 0", 'y: 0, opacity: 1, duration: .4, stagger: .06, ease: "power4.out"', ln.start + 0.02)
        st.enter(f"#{i} .ico", "scale: .4, y: 60", 'scale: 1, y: 0, duration: .45, ease: "back.out(1.8)"', ln.start + 0.02)
        st.drift(f"#{i} .cc", "scale: 1", "scale: 1.035", ln.start, ln.end)
        if not own:
            self.light(st, words, ln.end, f"p{ln.n}_", st.accent, self.colors["accent_ink"])
        st.sound("whoosh", ln.start)
        return Shot(cam=None, cap_y=1390 if own else 9999, spelled=not own)

    def shot(self, st: Stage, ln: L) -> Shot:
        settle(st, ln)
        if ln.layout == "broll":
            return picture(self, st, ln)
        if ln.layout == "explainer":
            return self.page(st, ln)
        if ln.layout in ("split", "pip") and ln.image:
            i = st.clip("over", "full", ln.start, ln.end, f'<div class="cc-shot">{st.picture(ln.image, ln.start, ln.end)}</div>', "bottom:960px")
            st.enter(f"#{i} .cc-shot", "scale: 1.14", 'scale: 1, duration: .5, ease: "power3.out"', ln.start)
            st.clip("over", "", ln.start, ln.end, "", "bottom:960px;background:linear-gradient(180deg, transparent 62%, rgba(6,7,12,.45) 80%, rgba(6,7,12,.78))")
            rect = (0, 960, W, 960)
            return Shot(cam=st.put(540, 1330, 380, rect), rect=rect, cap_y=850)
        tagged = ln.layout != "face"
        sh = Shot(cam=st.put(540, 800 if tagged else 750, (430, 530, 460)[ln.n % 3]))
        arrive(st, ln)
        sh.cap_y = under_chin(st, ln, sh.cam)
        shade(st, ln, sh.cap_y, 0.36)
        if tagged:  # clear of the hair even at the end of the camera move
            top = st.near(sh.cam, 1.13 if ln.line.camera == "punch" else 1.07).crown
            self.tag(st, ln, max(130, min(top - 210, 330)))
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if words[0].i != ln.words[0].i or ln.layout == "explainer" and not own_headline(ln):  # the line is captioned in one go
            return
        page = ln.layout == "explainer"
        for part, a, b in chunks(st, ln):
            text = " ".join(w.text for w in part)
            size = size_for(text, "heavy", 850, 100, 78)
            i = st.clip("over", "cap-row row cc", a, b, "".join(f'<span id="c{w.i}"><i></i>{esc(w.text)}</span>' for w in part),
                        f"top:{y:.0f}px;font-size:{size_for(max((w.text for w in part), key=len), 'heavy', 900, size)}px")
            st.enter(f"#{i}", "y: 22, opacity: .2", 'y: 0, opacity: 1, duration: .2, ease: "power3.out"', a)
            if page:
                st.tw(f'gsap.set("#{i} span", {{color: "{self.colors["accent_ink"]}", textShadow: "none"}});')
            else:
                self.light(st, part, b, "c", self.colors["accent_ink"] if ink_on(st.accent) != "#ffffff" else "#fff", "#fff")


class BehindYou(Look):
    id = "behind-you"
    needs_cut = True
    fonts = ("Impact", "Baskerville-SemiBoldItalic", "Avenir Next Heavy")
    colors = {"bg": "#07080c", "ink": "#ffffff", "accent": "#fff1b8"}
    caption_words = 3
    css = """
      .by-word { display: block; white-space: nowrap; text-align: center; inset: auto; left: -100px; width: 1280px; }
      .by-word .in { font-family: Impact, 'Kohinoor Devanagari Bold', sans-serif; line-height: 1; color: var(--accent); text-transform: uppercase;
            text-shadow: 0 10px 60px rgba(0,0,0,.45); }
      .by { font-family: 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; line-height: 1.08; letter-spacing: -.02em; gap: 4px 22px; color: #fff;
            text-shadow: 0 2px 20px rgba(0,0,0,.6); }
      .by .hot { color: var(--accent); }
      .by-top { background: linear-gradient(180deg, rgba(5,6,12,.26), rgba(5,6,12,.08) 50%, transparent); }"""

    def beats(self, ln: L, last: str = "") -> list[tuple[str, float, float]]:
        """(word, from, to): one big word for each thing said, from the moment it is said until the next one is.
        `last` is the word already up there; nothing for a line of filler."""
        own = own_headline(ln)
        if own and len(own) < 15:
            return [(own, ln.start, ln.end)]
        parts: list[list[Said]] = [[]]
        for n, w in enumerate(ln.words):
            parts[-1].append(w)
            if END.search(w.text) and n + 1 < len(ln.words):
                parts.append([])

        def until(n: int) -> float:
            return parts[n + 1][0].start if n + 1 < len(parts) else ln.end
        while len(parts) > 1:  # too short to read: joins its neighbour. One part fewer each time.
            n = next((n for n in range(len(parts)) if until(n) - parts[n][0].start < 0.7), -1)
            if n < 0:
                break
            near = max(n - 1, 0)
            parts[near:near + 2] = [parts[near] + parts[near + 1]]

        def halves(part: list[Said], end: float) -> list[list[Said]]:  # too long to hold: two words. Each half is shorter.
            cuts = [k for k in range(2, len(part) - 1) if part[k].start - part[0].start >= 1 and end - part[k].start >= 1]
            if end - part[0].start <= 2.6 or len(part) < 6 or not cuts:
                return [part]
            half = min(cuts, key=lambda k: abs(part[k].start - (part[0].start + end) / 2) - 0.6 * part[k - 1].text.endswith(","))
            return halves(part[:half], part[half].start) + halves(part[half:], end)
        ends = [until(n) for n in range(len(parts))]
        parts = [half for part, end in zip(parts, ends) for half in halves(part, end)]
        out: list[tuple[str, float]] = []
        early = [w for w in parts[0] if w.start < 1]
        if not ln.start and self.spell(parts[0], last)[1].start > 1 and telling(first := pick(early)):  # the first frame has a word that is about to be said
            if ln.words.index(first) not in turned(ln.words):
                out.append((clean(first.text), 0.0))
                last = clean(first.text).lower()
        for part in parts:
            text, key = self.spell(part, last)
            if not text or clean(text).lower() == last:
                continue
            at = max(ln.start, min(key.start - 0.06, ln.end - 0.5))
            if out and at - out[-1][1] < 0.6:  # no time to read both
                continue
            out.append((text, at if ln.start or out else 0.0))
            last = clean(text).lower()
        return [(t, a, out[n + 1][1] if n + 1 < len(out) else ln.end) for n, (t, a) in enumerate(out)]

    @staticmethod
    def spell(part: list[Said], last: str) -> tuple[str, Said]:
        """The big word, with its "not" when that is short enough: "not a person", else another word."""
        no = turned(part)
        for n, (a, b) in sorted(no.items(), key=lambda x: -len(part[x[0]].text)):
            text = clean(" ".join(w.text for w in part[a:b + 1]))
            if len(text) < 14 and clean(text).lower() != last and not any(re.search(r"\d", w.text) for w in part):
                return text, part[a]
        key = pick(part, last)
        return (clean(key.text) if telling(key) or key in [part[a] for a, _ in no.values()] else ""), key

    def word(self, st: Stage, text: str, a: float, b: float, y: float, size: int, last: bool, held: bool = False) -> None:
        i = st.clip("mid", "by-word", a, b + (0 if last else 0.12), f'<div class="in" style="font-size:{size}px">{esc(text)}</div>', f"top:{y:.0f}px")
        if not held:
            st.enter(f"#{i} .in", "yPercent: 55, opacity: 0", 'yPercent: 0, opacity: 1, duration: .42, ease: "back.out(1.3)"', a)  # stands up from behind the head
        st.drift(f"#{i}", "scale: 1", "scale: 1.04", a, b)
        if not last:
            st.tw(f'tl.to("#{i} .in", {{yPercent: -22, opacity: 0, duration: .18, ease: "power2.in"}}, {b - 0.08:.3f});')
        if not held:
            st.sound("tick", a)

    def shot(self, st: Stage, ln: L) -> Shot:
        settle(st, ln)
        up = vars(st).setdefault("big_words", {})  # {line: the words set big in it}, kept on the page being built
        before = next((x for x in st.lines if x.n == ln.n - 1), None)
        held = up.get(ln.n - 1, [""])[-1] if before is not None and before.who == ln.who else ""  # nobody starts under someone else's word
        up[ln.n] = [""]
        if ln.layout == "broll" or ln.layout in ("split", "pip") and ln.image:
            return picture(self, st, ln)
        fh = (500, 570, 530)[ln.n % 3]
        spot = st.put(540, 900, fh)
        while spot.crown < 400 and spot.fh < 640:  # a big head near the top of the picture: closer in, there is room to move down
            spot = st.put(540, 900, spot.fh * 1.05)
        sh = Shot(cam=spot)
        if st.has_cut and spot.crown >= 330:  # their real room, a little darker, with the word standing in it
            sh.cut = spot
            st.tw(f'tl.set("#cam .fit", {{filter: "brightness(.86)"}}, {ln.start:.3f});')
        elif st.has_cut:  # no space above the head in the footage: step them down in front of a soft copy of the room
            spot = sh.cut = st.stand(540, 900, fh)
            sh.cam, sh.blur = st.put(spot.cx, spot.cy, spot.fh), True
            st.tw(f'tl.set("#cam .fit", {{filter: "brightness(1.9) saturate(1.2)"}}, {ln.start:.3f});')
        arrive(st, ln, "#cut, #cam", 1.07)
        st.clip("mid", "by-top", ln.start, ln.end, "")
        sh.cap_y = under_chin(st, ln, spot, cut=bool(sh.cut))
        shade(st, ln, sh.cap_y, 0.46)
        beats = self.beats(ln, clean(held).lower())
        up[ln.n] = [text for text, _, _ in beats] or [held]
        first = beats[0][1] if beats else ln.end
        if held and first > ln.start + 0.05:  # the last word stays up until the next one is said
            beats.insert(0, (held, ln.start, first))
        crown = spot.crown + spot.fh * 0.12 * st.seated  # a 3D character is all head: its top is lower than a person's hair
        for n, (text, a, b) in enumerate(beats):
            size = size_for(text, "impact", 930, 500)
            if sh.cut and re.search(r"\d", text):  # a hidden digit is a wrong number, so it only touches the hair
                size = int(min(size, (crown - 110) / 0.9))
                y = crown - size * 0.9
            elif sh.cut and HINDI.search(text):  # Hindi letters are told apart by their lower half
                size = int(min(size, (crown - 90) / 1.02))
                y = crown - size * 1.02
            elif sh.cut:  # the head covers the foot of the letters, never enough to lose the word
                y = max(130, crown - size * (0.74 if st.seated else 0.78))
            else:
                size = min(size, int(max(130, spot.crown - 190)))
                y = max(140, spot.crown - size - 40)
            self.word(st, text, a, b, y, size, n == len(beats) - 1, held=n == 0 and text == held)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if words[0].i != ln.words[0].i:  # the line is captioned in one go
            return
        big = {clean(w).lower() for text in vars(st)["big_words"][ln.n] for w in text.split()} - STOP - {""}
        for part, a, b in chunks(st, ln):
            size = size_for(" ".join(w.text for w in part), "serif", 940, 104, 84)
            st.clip("over", "cap-row row by", a, b, "".join(f'<span class="{"hot" if clean(w.text).lower() in big else ""}" id="c{w.i}">{esc(w.text)}</span>' for w in part),
                    f"top:{y:.0f}px;font-size:{size}px")
            for w in opened(part, a):
                st.enter(f"#c{w.i}", "y: 26, opacity: 0", 'y: 0, opacity: 1, duration: .26, ease: "power3.out"', max(w.start - 0.05, 0))


class SayItLoud(Look):
    id = "say-it-loud"
    fonts = ("Helvetica Neue Condensed Black", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#f3f0e8", "ink": "#121212", "accent": "#ff3d2e"}
    caption_words = 4
    css = """
      .sl { flex-direction: column; align-items: center; gap: 0; color: #fff; }
      .sl .q { font: 88px/1.12 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.02em; white-space: nowrap; }
      .sl .q span { margin: 0 .11em; display: inline-block; }
      .sl .big { font-family: 'Helvetica Neue Condensed Black', 'Kohinoor Devanagari Bold', sans-serif; line-height: .86; padding: .02em 0 .05em; letter-spacing: -.02em;
            text-transform: uppercase; white-space: nowrap; }
      .sl.clip { text-shadow: 0 4px 26px rgba(0,0,0,.4); }
      .sl .hot { color: var(--accent); } .sl.cap-row .hot { text-shadow: 0 0 16px rgba(10,10,14,.75), 0 4px 26px rgba(0,0,0,.5); }
      .sl-page .sl { position: absolute; left: 60px; width: 960px; display: flex; }
      .sl-page.dark { background: #121212; } .sl-page.light { background: var(--bg); } .sl-page.hot { background: var(--accent); }
      .light .sl { color: #121212; } .hot .sl { color: #fff; } .sl-page.hot .sl .hot { color: #121212; }"""
    PAGES = ("dark", "light", "hot")

    def rows(self, parts: list[list[Said]], ln: L, most: float, quiet: float, ids: str, calm: frozenset = frozenset()) -> tuple[str, float, set[int]]:
        """Small words on one row, the strong word on its own as wide as the screen: (markup, height, the strong words)."""
        out, height, loud = [], 0.0, set()
        run: list[Said] = []

        def small() -> None:
            nonlocal height
            while run:  # as many small rows as it takes, never one row of tiny type
                n = next((k for k, w in enumerate(run, 1) if END.search(w.text)), len(run))
                while n > 1 and ems(" ".join(w.text for w in run[:n]), "serif") * quiet > 1000:
                    n -= 1
                size = size_for(" ".join(w.text for w in run[:n]), "serif", 930, quiet)
                out.append(f'<div class="q" style="font-size:{size}px">{''.join(f'<span id="{ids}{w.i}">{esc(w.text)}</span>' for w in run[:n])}</div>')
                height += size * 1.12
                del run[:n]
        for part in parts:
            strong = loudest(part, ln)
            if strong in calm or any(w.i == strong and ems(clean(w.text), "condensed") * quiet > 960 for w in part):
                strong = -1  # so long that big type would be smaller than the small words
            for w in part:
                if w.i != strong:
                    run.append(w)
                    continue
                small()
                loud.add(w.i)
                lead = 1.3 if HINDI.search(w.text) else 0.93  # Hindi carries its vowel signs above and below the line
                size = size_for(clean(w.text), "condensed", 985, most / lead * 0.93)
                out.append(f'<div class="big {"hot" if w.i == ln.key.i else ""}" id="{ids}{w.i}" style="font-size:{size}px;line-height:{lead - .07:.2f}">{esc(clean(w.text))}</div>')
                height += size * lead
            if ids == "c":
                small()
        small()
        return "".join(out), height, loud

    def slam(self, st: Stage, words: list[Said], loud: set[int], ids: str, block: str, waiting: float) -> None:
        for w in words:
            sel = f"#{ids}{w.i}"
            if w.i in loud:
                st.enter(sel, "scale: 1.45, opacity: 0", 'scale: 1, opacity: 1, duration: .15, ease: "power3.in"', max(w.start - 0.1, 0))
                if w.start > 0.3:  # everything around it feels the landing
                    st.tw(f'tl.fromTo("{block}", {{y: 16}}, {{y: 0, duration: .32, ease: "power3.out", immediateRender: false}}, {w.start + 0.05:.3f});')
                    st.sound("tick", w.start)
            else:  # the small ones stand in line until it is their turn
                st.enter(sel, f"opacity: {waiting}", 'opacity: 1, duration: .1, ease: "none"', w.start)

    def poster(self, st: Stage, ln: L) -> Shot:
        own = own_headline(ln)
        parts = [as_words(own, ln)] if own else [p for p, _, _ in chunks(st, ln, 3)]
        most, quiet = 430.0, 116.0
        inner, height, loud = self.rows(parts, ln, most, quiet, f"p{ln.n}_")
        calm: frozenset = frozenset()
        while height > 1180 and len(loud) > 2:  # two or three loud words that are really loud, not five half as big
            least = min((w for w in ln.words if w.i in loud and w.i != ln.key.i), key=lambda w: (len(clean(w.text)), w.i))
            calm |= {least.i}
            inner, height, loud = self.rows(parts, ln, most, quiet, f"p{ln.n}_", calm)
        while height > 1180 and most > 120:
            most, quiet = most * 0.92, max(quiet * 0.96, 60)
            inner, height, loud = self.rows(parts, ln, most, quiet, f"p{ln.n}_", calm)
        i = st.clip("over", f"sl-page {self.PAGES[ln.n % 3]}", ln.start, ln.end, f'<div class="sl" style="top:{max(160, 800 - height / 2):.0f}px"><div class="hold">{inner}</div></div>')
        st.tw(f'gsap.set("#{i} .hold", {{display: "flex", flexDirection: "column", alignItems: "center"}});')
        st.drift(f"#{i} .hold", "scale: 1", "scale: 1.035", ln.start, ln.end)
        if not own:
            self.slam(st, ln.words, loud, f"p{ln.n}_", f"#{i} .sl", 0.22)
        st.sound("whoosh", ln.start)
        return Shot(cam=None, cap_y=1390 if own else 9999, spelled=not own)

    def shot(self, st: Stage, ln: L) -> Shot:
        settle(st, ln)
        if ln.layout == "broll" or ln.layout in ("split", "pip") and ln.image:
            return picture(self, st, ln)
        if ln.layout == "explainer":
            return self.poster(st, ln)
        sh = Shot(cam=lifted(st, (440, 530, 480)[ln.n % 3], 720))
        arrive(st, ln, much=1.14)
        steps = ln.key.start - ln.start > 0.5 and ln.end - ln.key.start > 0.4 and st.near(sh.cam, 1.16).chin < 1230
        if steps:  # the shot steps in on the loud word
            near = st.near(sh.cam, 1.16)
            st.tw(f'tl.to("#cam .fit", {{x: {near.x:.1f}, y: {near.y:.1f}, scale: {near.s:.4f}, duration: .12, ease: "power4.out"}}, {ln.key.start:.3f});')
            sh.zoom = False
        sh.cap_y = under_chin(st, ln, sh.cam, 1130, 1.16 if steps else 0)
        shade(st, ln, sh.cap_y, 0.62 if st.seated else 0.46)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if words[0].i != ln.words[0].i or ln.layout == "explainer" and not own_headline(ln):  # the line is captioned in one go
            return
        if ln.layout == "explainer":
            for part, a, b in chunks(st, ln):
                st.clip("over", "cap-row row sl", a, b, f'<div class="q" style="font-size:72px">{esc(" ".join(w.text for w in part))}</div>',
                        f"top:{y:.0f}px;text-shadow:none;" + ("color:#121212" if self.PAGES[ln.n % 3] == "light" else ""))
            return
        for part, a, b in chunks(st, ln):
            inner, height, loud = self.rows([part], ln, 330, 90, "c")
            if y + height > LOWEST:  # the small words give way first
                inner, height, loud = self.rows([part], ln, 330, 66, "c")
            if y + height > LOWEST:
                inner, height, loud = self.rows([part], ln, max(150, 330 - (y + height - LOWEST)), 66, "c")
            if st.seated:  # the desks and lamps of the 3D sets are red and orange too
                inner = inner.replace('class="big hot"', 'class="big"')
            i = st.clip("over", "cap-row row sl", a, b, f'<div class="in">{inner}</div>', f"top:{y:.0f}px")
            if a > 0.01:
                self.slam(st, part, loud, "c", f"#{i} .in", 0)
                continue
            for w in (w for w in part if w.i in loud and w.start > 0.3):  # built on the first frame, so it hits again when it is said
                st.tw(f'tl.fromTo("#c{w.i}", {{scale: 1}}, {{keyframes: [{{scale: 1.13, duration: .07}}, {{scale: 1, duration: .28, ease: "power3.out"}}], immediateRender: false}}, {w.start:.3f});')
                st.sound("tick", w.start)


class OneColour(Look):
    id = "one-colour"
    fonts = ("Helvetica Neue Bold",)
    colors = {"bg": "#2b50ff", "ink": "#ffffff", "accent": "#2b50ff"}
    caption_words = 3
    css = """
      #root { background: var(--accent); } .fit video, .pic { filter: grayscale(1) url(#oc-tone) !important; }
      .oc-e { display: inline-block; font-style: normal; filter: grayscale(1); }
      .oc, .oc-text { font-family: 'Helvetica Neue Bold', 'Kohinoor Devanagari Bold', sans-serif; font-weight: 700; letter-spacing: -.045em; }
      .oc { line-height: 1; gap: 10px 10px; } .oc span { background: #fff; color: #0c0c0c; padding: 10px 20px 15px; }
      .oc-page { background: var(--accent); }
      .oc-text { position: absolute; left: 60px; line-height: .98; } .oc-text div { white-space: nowrap; letter-spacing: -.045em; } .oc-text span { display: inline-block; margin-right: .24em; }"""

    def backdrop(self, st: Stage) -> str:
        """Black and white like a print: a little more contrast, most of it in the highlights so a bright face keeps its features."""
        curve = "".join(f'<feFunc{c} type="table" tableValues="0 .2 .47 .71 1"/>' for c in "RGB")
        return f'<svg width="0" height="0" style="position:absolute"><filter id="oc-tone" color-interpolation-filters="sRGB"><feComponentTransfer>{curve}</feComponentTransfer></filter></svg>'

    @staticmethod
    def grey(text: str) -> str:
        """Emoji lose their colours too."""
        return EMOJI.sub(lambda m: f'<i class="oc-e">{m[0]}</i>', esc(text))

    def text(self, st: Stage, ln: L, words: list[Said], a: float, b: float, top: float, room: float, most: int, *, foot: bool = False) -> float:
        """Words set as one quiet block in one size: all there from the start, each at full strength once it is said.
        Returns where the block ends."""
        lead = 1.25 if any(HINDI.search(w.text) for w in words) else 1.0
        size, rows = para(words, "neue", 940, room, most, lead)
        i = st.uid()
        top += room - len(rows) * size * lead if foot else 0
        inner = "".join(f'<div class="r" style="{row_size(row, "neue", 940, size)}">{''.join(f'<span id="p{ln.n}_{w.i}">{self.grey(w.text)}</span>' for w in row)}</div>' for row in rows)
        st.clip("over", "", a, b, f'<div id="{i}" class="oc-text" style="top:{top:.0f}px;font-size:{size}px;line-height:{lead * .98:.2f};color:{ink_on(st.accent)}">{inner}</div>')
        st.enter(f"#{i} .r", "y: 60, opacity: 0", 'y: 0, opacity: 1, duration: .45, stagger: .05, ease: "power4.out"', a + 0.01)
        for w in words:
            if w.i >= 0:
                st.enter(f"#p{ln.n}_{w.i}", "opacity: .26", 'opacity: 1, duration: .14, ease: "none"', w.start)
        return top + len(rows) * size * lead

    def shot(self, st: Stage, ln: L) -> Shot:
        settle(st, ln)
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        own = own_headline(ln)
        words = as_words(own, ln) if own else ln.words
        if ln.layout == "explainer":
            wipe = 0.16 if ln.n else 0.0  # the colour rises over the last shot and lands on the cut
            i = st.clip("over", "oc-page", ln.start - wipe, ln.end, "")
            st.enter(f"#{i}", "yPercent: 100", 'yPercent: 0, duration: .34, ease: "power3.inOut"', ln.start - wipe)
            name = drawing(ln)
            for part, a, b in [(words, ln.start, ln.end)] if own else sentences(ln):
                foot = self.text(st, ln, part, a, b, 200, 1080, 250)
                if name and a <= ln.when(name) < b:
                    k = st.clip("over", "", a, b, icons.svg(name, 170, 1.7), f"inset:auto;left:60px;top:{foot + 60:.0f}px;color:{ink_on(st.accent)}")
                    st.enter(f"#{k} svg", "scale: 0", 'scale: 1, duration: .3, ease: "power4.out"', max(ln.when(name), a + 0.3))
            st.sound("whoosh", ln.start)
            return Shot(cam=None, cap_y=1590 if own else 9999, spelled=not own)
        if ln.layout in ("split", "pip"):
            rect = (60, 860, 960, 760)
            cam = st.put(540, 1180, 370, rect)
            cam = st.put(540, min(rect[1] + 70 + cam.fh * 0.86, rect[1] + rect[3] - 20 - cam.fh * 0.6), 370, rect)  # hair and ears stay in the window
            if ln.image:
                st.clip("under", "oc-page", ln.start, ln.end, st.picture(ln.image, ln.start, ln.end), "bottom:1090px;top:130px;overflow:hidden")
                return Shot(cam=cam, rect=rect, cap_y=1500)
            for part, a, b in [(words, ln.start, ln.end)] if own else sentences(ln):
                self.text(st, ln, part, a, b, 170, 640, 210, foot=True)
            i = st.clip("over", "", ln.start, ln.end, "", f"inset:auto;left:56px;top:856px;width:968px;height:768px;background:{st.accent};transform-origin:50% 0")
            st.tw(f'gsap.set("#{i}", {{scaleY: 0}});')  # a blind the colour of the page lifts off the speaker
            if ln.n:
                st.tw(f'tl.fromTo("#{i}", {{scaleY: 1}}, {{scaleY: 0, duration: .36, ease: "power4.out", immediateRender: false}}, {ln.start:.3f});')
            return Shot(cam=cam, rect=rect, cap_y=1650 if own else 9999, spelled=not own)
        if ln.layout == "popin":  # they talk over a solid block of the colour, and the words are set in it
            cam = st.put(540, 660, (500, 560, 530)[ln.n % 3])
            top = min(max(1110, cam.chin + 70), 1300)
            i = st.clip("over", "oc-page", ln.start, ln.end, "", f"top:{top:.0f}px")
            st.enter(f"#{i}", "yPercent: 100", 'yPercent: 0, duration: .4, ease: "power4.out"', ln.start)
            arrive(st, ln)
            for part, a, b in [(words, ln.start, ln.end)] if own else chunks(st, ln, 4):
                self.text(st, ln, part, a, b, top + 55, 1560 - top - 55, 190)
            st.sound("pop", ln.start)
            return Shot(cam=cam, cap_y=1590 if own else 9999, spelled=not own, zoom=False)
        sh = Shot(cam=st.put(540, 760, (450, 600, 520)[ln.n % 3]))
        sh.cap_y = under_chin(st, ln, sh.cam)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if words[0].i != ln.words[0].i:  # the line is captioned in one go
            return
        if not own_headline(ln) and (ln.layout in ("explainer", "popin") or ln.layout in ("split", "pip") and not ln.image):
            return  # the page already spells the line out
        for part, a, b in chunks(st, ln):
            loud = loudest(part, ln)
            size = size_for(" ".join(w.text for w in part), "neue", 830, 96, 72)
            st.clip("over", "cap-row row oc", a, b, "".join(
                f'<span id="c{w.i}"{f" style=background:{st.accent};color:{ink_on(st.accent)}" if w.i == loud else ""}>{self.grey(clean(w.text))}</span>' for w in part),
                f"top:{y:.0f}px;font-size:{size_for(max((w.text for w in part), key=len), 'neue', 880, size)}px")
            for w in opened(part, a):
                st.enter(f"#c{w.i}", 'clipPath: "inset(0 100% 0 0)"', 'clipPath: "inset(0 0% 0 0)", duration: .16, ease: "power3.out"', w.start)


class MarkerNotes(Look):
    id = "marker-notes"
    fonts = ("Marker Felt Wide", "Marker Felt Thin")
    colors = {"bg": "#f6f1e4", "ink": "#ffffff", "accent": "#ffe14d"}
    caption_words = 3
    css = """
      .mn { font-family: 'Marker Felt Wide', 'Kohinoor Devanagari Bold', sans-serif; line-height: 1.08; color: #fff; -webkit-text-stroke: 12px rgba(18,18,22,.9);
            paint-order: stroke fill; gap: 14px 34px; }
      .mn span { position: relative; z-index: 0; } .mn .hot { color: var(--accent); }
      .ink { position: absolute; overflow: visible; z-index: -1; } .ink path, .doodle * { stroke-dasharray: 1 2; }
      .mn .ring { margin: 0 26px; }
      .doodle { position: absolute; overflow: visible; }
      .mn-page { background: #f6f1e4 radial-gradient(#cfc6ad 2.4px, transparent 3px) 0 0/54px 54px; color: #23242c; }
      .mn-page .t { position: absolute; left: 60px; width: 960px; text-align: center; font-family: 'Marker Felt Wide', 'Kohinoor Devanagari Bold', sans-serif; line-height: 1.14; transform: rotate(-2deg); }
      .mn-page .t div { white-space: nowrap; } .mn-page .t span { display: inline-block; position: relative; z-index: 0; margin: 0 .12em; }"""

    def boil(self, st: Stage, sel: str, a: float, b: float, seed: int) -> None:
        """Hand-drawn lines shiver a little, redrawn about seven times a second."""
        rnd = random.Random(seed)
        frames = ", ".join(f"{{rotation: {rnd.uniform(-1.3, 1.3):.2f}, x: {rnd.uniform(-2, 2):.1f}, y: {rnd.uniform(-2, 2):.1f}, duration: .14, ease: 'steps(1)'}}"
                           for _ in range(max(2, int((b - a) / 0.14))))
        st.tw(f'tl.to("{sel}", {{keyframes: [{frames}]}}, {a:.3f});')

    def rough(self, seed: int, much: float) -> tuple[str, str]:
        """A filter that bends clean lines into a hand's wobble, the same on every frame: (its markup, the style that uses it)."""
        return (f'<svg width="0" height="0" style="position:absolute"><filter id="rough{seed}" x="-20%" y="-20%" width="140%" height="140%">'
                f'<feTurbulence type="fractalNoise" baseFrequency=".016" numOctaves="2" seed="{seed + 3}"/>'
                f'<feDisplacementMap in="SourceGraphic" scale="{much:.0f}" xChannelSelector="R" yChannelSelector="G"/></filter></svg>', f"filter:url(#rough{seed});")

    def draw(self, st: Stage, sel: str, at: float, secs: float = 0.4, stagger: float = 0.06) -> None:
        if at > 0.25:
            st.tw(f'gsap.set("{sel}", {{strokeDashoffset: 1.1}});')
            st.tw(f'tl.to("{sel}", {{strokeDashoffset: 0, duration: {secs}, stagger: {stagger}, ease: "power1.inOut"}}, {at:.3f});')

    def ink(self, kind: str, w: float, h: float, seed: int, color: str = "var(--accent)", stroke: float = 11, casing: bool = True) -> str:
        """A pen mark for a box of w x h: a circle that overshoots its start, a double underline or a highlighter swipe."""
        r = random.Random(seed)

        def j(much: float = 5) -> float:
            return r.uniform(-much, much)
        if kind == "circle":
            turns = [(-200 + 25 * k) for k in range(18)]
            pts = [(w / 2 + (w / 2 + k * 0.5) * math.cos(math.radians(t)) + j(3), h / 2 + (h / 2 + k * 0.7) * math.sin(math.radians(t)) + j(3)) for k, t in enumerate(turns)]
            d = f"M{pts[0][0]:.0f} {pts[0][1]:.0f}" + "".join(
                f" Q{a[0]:.0f} {a[1]:.0f} {(a[0] + b[0]) / 2:.0f} {(a[1] + b[1]) / 2:.0f}" for a, b in zip(pts[1:], pts[2:]))
        elif kind == "swipe":
            d = f"M{w * .02:.0f} {h * .62 + j():.0f} Q{w * .5:.0f} {h * .54 + j():.0f} {w * .98:.0f} {h * .6 + j():.0f}"
        else:
            d = (f"M6 {h - 12 + j(4):.0f} Q{w * .5:.0f} {h - 24 + j(4):.0f} {w - 4:.0f} {h - 14 + j(4):.0f} "
                 f"Q{w * .6:.0f} {h - 6 + j(3):.0f} {w * .2:.0f} {h + 10 + j(4):.0f}")
        lines = ((stroke + 9, "rgba(18,18,22,.85)"), (stroke, color)) if casing else ((stroke, color),)
        return "".join(f'<path pathLength="1" d="{d}" stroke="{c}" stroke-width="{s:.0f}"/>' for s, c in lines)

    def marked(self, w: Said, size: float, kind: str, **how) -> str:
        """The mark for a word, laid out from the word's own width."""
        padx, pady = (26, 12) if kind == "circle" else (6, 0)
        wide, tall = ems(w.text, "marker") * size + padx * 2, size * 1.08 + pady * 2
        return (f'<svg class="ink" viewBox="0 0 {wide:.0f} {tall:.0f}" preserveAspectRatio="none" fill="none" stroke-linecap="round" stroke-linejoin="round" '
                f'style="left:-{padx}px;top:-{pady}px;width:calc(100% + {padx * 2}px);height:calc(100% + {pady * 2}px)">{self.ink(kind, wide, tall, w.i, **how)}</svg>')

    def page(self, st: Stage, ln: L) -> Shot:
        """A page of notes: the line written out as it is said, its strong word highlighted, a drawing on top."""
        name, own = drawing(ln), own_headline(ln)
        words = as_words(own, ln) if own else ln.words
        size, rows = para(words, "marker", 900, 620 if name else 960, 190, 1.14)
        key = pick(words) if own else ln.key
        top = 610 if name else max(200, 760 - len(rows) * size * .57)
        inner = "".join(f'<div style="{row_size(row, "marker", 900, size)}">' + "".join(f'<span id="p{ln.n}_{w.i}">{self.marked(w, size, "swipe", stroke=size * .5, casing=False) if w.i == key.i else ""}{esc(w.text)}</span>'
                                          for w in row) + "</div>" for row in rows)
        bent, use = self.rough(ln.n, 38)
        i = st.clip("over", "mn-page", ln.start, ln.end, (bent + icons.svg(name, 360, 1.5, "doodle", f'style="left:360px;top:200px;{use}"') if name else "")
                    + f'<div class="t" style="top:{top:.0f}px;font-size:{size}px">{inner}</div>')
        if name:
            self.draw(st, f"#{i} .doodle *", ln.start + 0.12 if ln.start else 0, 0.45)
            self.boil(st, f"#{i} .doodle", ln.start + 0.02, ln.end, ln.n)
        for n, w in enumerate(words):
            if w.i >= 0:
                st.enter(f"#p{ln.n}_{w.i}", f"y: 8, rotation: {3 if n % 2 else -3}, opacity: .12", 'y: 0, rotation: 0, opacity: 1, duration: .16, ease: "power2.out"', w.start)
        self.draw(st, f"#{i} .ink path", max(key.start, ln.start + 0.2) + 0.16, 0.35)
        st.sound("whoosh", ln.start)
        return Shot(cam=None, cap_y=1390 if own else 9999, spelled=not own)

    def shot(self, st: Stage, ln: L) -> Shot:
        settle(st, ln)
        if ln.layout == "broll" or ln.layout in ("split", "pip") and ln.image:
            return picture(self, st, ln, 0)
        if ln.layout == "explainer":
            return self.page(st, ln)
        name = drawing(ln)
        noted = ln.layout != "face"
        sh = Shot(cam=st.put(540, 790 if noted else 750, (410, 500, 450)[ln.n % 3]))
        sh.cap_y = under_chin(st, ln, sh.cam)
        arrive(st, ln)
        if not noted:
            return sh
        spot = st.near(sh.cam, {"push": 1.07, "punch": 1.13}.get(ln.line.camera, 1.0))
        at = ln.when(name) if name else ln.key.start
        at = max(ln.start + 0.05, min(at - .1, ln.end - .9)) if ln.start else 0
        if name:  # a drawing on the emptier side of the head, then a ring around it
            left, right = spot.cx - spot.fh * .5 - 50, 1000 - spot.cx - spot.fh * .5
            on_right = right > left + 40 or (abs(right - left) <= 40 and ln.n % 2 == 0)
            size = min(max(max(left, right) - 50, 120), 230)
            x = (1000 - max(right / 2 - size / 2, 25) - size) if on_right else 50 + max(left / 2 - size / 2, 25)
            y = max(185, spot.crown - 40 - size * .35)
            ring = size + 90
            bent, use = self.rough(ln.n, size * 0.1)
            i = st.clip("over", "", at, ln.end, bent + "".join(icons.svg(name, int(size), w, "doodle", f'style="left:{x:.0f}px;top:{y:.0f}px;color:{c};{use}"') for w, c in ((3.8, "#15161b"), (1.9, "#fff")))
                        + f'<svg class="ink" style="left:{x - 45:.0f}px;top:{y - 45:.0f}px" width="{ring:.0f}" height="{ring:.0f}" fill="none" stroke-linecap="round">{self.ink("circle", ring, ring, ln.n + 3)}</svg>')
            self.draw(st, f"#{i} .doodle *", at)
            self.boil(st, f"#{i} .doodle", at + 0.02, ln.end, ln.n)
            self.draw(st, f"#{i} .ink path", at + 0.4, 0.45, 0)
            self.boil(st, f"#{i} .ink", at + 0.02, ln.end, ln.n + 7)
        else:  # nothing to draw: surprise lines around the head
            rays = "".join(f"M{spot.cx + math.cos(t) * spot.fh * a:.0f} {spot.cy - spot.fh * .12 + math.sin(t) * spot.fh * a:.0f} "
                           f"L{spot.cx + math.cos(t) * spot.fh * b:.0f} {spot.cy - spot.fh * .12 + math.sin(t) * spot.fh * b:.0f}|"
                           for t, a, b in ((math.radians(d), .92, 1.12 + .08 * (k % 2)) for k, d in enumerate((-152, -128, -104, -76, -52, -28)))).split("|")[:-1]
            i = st.clip("over", "", at, ln.end, f'<svg class="ink" viewBox="0 0 {W} {H}" style="left:0;top:0;z-index:0" width="{W}" height="{H}" fill="none" stroke-linecap="round">'
                        + "".join(f'<path pathLength="1" d="{d}" stroke="{c}" stroke-width="{s}"/>' for s, c in ((25, "rgba(18,18,22,.85)"), (15, "var(--accent)")) for d in rays) + "</svg>")
            self.draw(st, f"#{i} path", at, .22, .03)
            self.boil(st, f"#{i} .ink", at + 0.02, ln.end, ln.n)
        st.sound("pop", at)
        return sh

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if words[0].i != ln.words[0].i or ln.layout == "explainer" and not own_headline(ln):  # the line is captioned in one go
            return
        light = ln.layout == "explainer"
        for k, (part, a, b) in enumerate(chunks(st, ln)):
            loud = loudest(part, ln)
            size = size_for(" ".join(w.text for w in part), "marker", 860, 116, 90)
            size = size_for(max((w.text for w in part), key=len), "marker", 880, size)
            kind = "circle" if (ln.n + k) % 2 else "line"  # a ring, then an underline, in turn
            i = st.clip("over", "cap-row row mn", a, b, "".join(
                f'<span id="c{w.i}" class="{("hot" if kind == "line" else "ring") if w.i == loud and not light else ""}">{self.marked(w, size, kind) if w.i == loud and not light else ""}{esc(w.text)}</span>' for w in part),
                f"top:{y + 8:.0f}px;font-size:{size}px;" + ("color:#23242c;-webkit-text-stroke:0;" if light else ""))
            for n, w in enumerate(opened(part, a)):
                st.enter(f"#c{w.i}", f"scale: .6, rotation: {-6 if n % 2 else 6}, opacity: 0", 'scale: 1, rotation: 0, opacity: 1, duration: .2, ease: "back.out(2)"', w.start)
                if w.i == loud and not light:
                    self.draw(st, f"#c{w.i} .ink path", max(w.start, 0.2) + 0.12, 0.32, 0)
                    self.boil(st, f"#c{w.i} .ink", max(w.start, 0.2), b, w.i)


TYPE_LOOKS = [CleanCut(), BehindYou(), SayItLoud(), OneColour(), MarkerNotes()]
