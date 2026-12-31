"""Looks that build a scene around the speaker: Top Stage, Paper Cut, Live Checklist, Glass Cards, Podcast Film."""
from __future__ import annotations

import random
import re
import unicodedata
from itertools import combinations

from orchestrator.studio import icons
from orchestrator.studio.blocks.base import esc, numbers
from orchestrator.studio.recipes import get_recipe
from orchestrator.studio.looks.stage import FULL, H, ORDINAL, STOP, W, L, Look, Said, Shot, Spot, Stage, bare, clean, fit, look_card

# ---------------------------------------------------------------- what is worth showing

# Words that carry no picture and never deserve a highlight, on top of STOP
WEAK = frozenset("get gets getting got keep keeps kept make makes made take takes took come comes goes went put puts let lets work works like likes want wants need needs "
                 "become became say says said tell tells mean means seem seems use uses used act acts does doing hold holds land lands stay stays suit suits sets float every each "
                 "around behind below above under between still again already always never maybe much many more most less few lot lots own same such wait waits waiting set move moves turn turns stand stands only even ever both either "
                 "something someone anything everything nothing after before during until since without within through across against because yourself himself herself "
                 "tha thi the raha rahi rahe kar karo karna gaya gayi hota hoti hote bahut thoda agar jab tab ab nahi nahin mat na bina kuch wala wali lekin magar kyunki phir fir".split())
VAGUE = frozenset("more late start down better fast say said tell".split())  # their icons say little: only used when nothing else fits
NEVER = frozenset("then go goes move forward me first top here see look looking show right where last next end run place feel cool nice do some good like every style works work things three daily steps fit piece all everyone everybody someone person myself space without no not".split())
ALSO = {"clock": "clock", "clocks": "clock", "letter": "mail", "letters": "mail", "page": "book-open", "pages": "book-open", "notebook": "book-open", "diary": "book-open", "bank": "building-2", "tap": "droplets",
        "neighbours": "users", "neighbors": "users", "speaker": "user", "job": "laptop", "tyre": "car", "map": "map-pin", "maps": "map-pin", "route": "map-pin", "coin": "banknote", "coins": "banknote", "loan": "banknote",
        "bedroom": "bed", "badge": "bell", "badges": "bell", "notifications": "bell", "advertisement": "newspaper", "advertisements": "newspaper", "ads": "newspaper", "brain": "brain", "spent": "banknote", "spend": "banknote", "sentence": "pencil",
        "kharcha": "banknote", "likho": "pencil", "likhna": "pencil", "roz": "calendar", "dost": "users", "subah": "sun", "raat": "moon", "pani": "droplets", "samay": "clock", "waqt": "clock",
        "पैसा": "banknote", "पैसे": "banknote", "पैसों": "banknote", "रुपये": "banknote", "रुपए": "banknote", "खर्चा": "banknote", "खर्च": "banknote", "बजट": "wallet", "घर": "house", "लिखो": "pencil", "लिखना": "pencil", "रोज": "calendar", "दिन": "calendar",
        "दोस्त": "users", "लोग": "users", "फोन": "smartphone", "समय": "clock", "पानी": "droplets", "सुबह": "sun", "रात": "moon", "किताब": "book-open", "खाना": "utensils"}
# a headline that leaves one of these out says the opposite of what was said
NOT = re.compile(r"(not|no|never|without|none|nothing|nobody|nowhere|neither|nor|hardly|barely|cannot|ain'?t|\w+n't|(do|does|did|ca|wo|is|are|was|were|could|should|would|have|has|had|must)nt)")
AFTER = frozenset("nahi nahin nahii mat na bina नहीं नही मत ना न बिना".split())  # Hindi ones also deny what stands before them
BUT = frozenset("and but because so if when while though although or aur lekin magar kyunki toh और लेकिन मगर क्योंकि तो".split())  # a new thought starts
ENGLISH = frozenset("the a an is are was your my our it this that on of to".split())
HINDI_WEAK = frozenset("फिर पहले लिए कैसे यही वही बहुत अपने अपना अपनी नहीं कुछ सभी जैसे क्या क्यों वाला वाली वाले करना करो करें हैं था थी थे होता होती होते सिर्फ हमेशा उसके इसके".split())
DANGLING = frozenset("costs marks builds changes shows brings helps leads".split())  # want the words after them
STOPS = re.compile(r"[,.;:!?।…]+[\"'”’)]*$")


def strong(text: str) -> bool:
    """A word that can stand alone in big type."""
    b, c = bare(text), clean(text)
    if re.search(r"\d", c):
        return True
    if not c.isascii():  # bare() drops Devanagari vowel signs, so count what is written
        return len(c) > 2 and b not in STOP and c not in HINDI_WEAK
    return b not in STOP and b not in WEAK and b not in ORDINAL and (len(b) > 2 or c.isupper() and len(b) == 2)


def worth(w: Said) -> int:
    return 12 * bool(re.search(r"\d", w.text)) + len(clean(w.text)) + 3 * bool(icons.find(w.text) and bare(w.text) not in NEVER | VAGUE)


def icon_of(text: str) -> str:
    b = bare(text)
    return "" if b in NEVER else ALSO.get(clean(text).lower()) or icons.find(text)


def ems(text: str) -> float:
    """How wide a text is, counted in average letters."""
    return sum(0 if unicodedata.category(c) in ("Mn", "Me", "Cf") else 1.45 if c in "mwMW@%" else 2 if ord(c) > 0x1F000 else .5 if c in "iljtfI.,'’!:;|1 " else 1.15 if c.isupper() or c.isdigit() else 1 for c in text)


def typeset(text: str, width: float, most: int, least: int, wide: float = .62, rows: int = 2, height: float = 9999, lead: float = 1.1) -> tuple[int, list[str]]:
    """(size, lines). One line while that is at least `least` big, else the split that gives the biggest type. It always fits the box."""
    words = text.split() or [""]

    def size(lines: list[str]) -> float:
        return min(most, width / (wide * max(map(ems, lines), default=1) or 1), height / (lead * len(lines)))

    best = [" ".join(words)]
    if size(best) < least:
        for cuts in range(1, min(rows, len(words))):
            for at in combinations(range(1, len(words)), cuts):
                lines = [" ".join(words[a:b]) for a, b in zip((0, *at), (*at, len(words)))]
                best = max(best, lines, key=lambda x: (int(size(x)), -max(map(ems, x))))  # equal type: the more even break
    return max(16, int(size(best))), best


def denies(words: list[Said], n: int) -> int:
    """1: this word denies what follows it (not, never). 2: it also denies what stands before it (nahi, nothing). 0: neither."""
    w = clean(words[n].text).lower().replace("’", "'")
    if w in AFTER:
        if w in ("mat", "na", "bina") and any(bare(x.text) in ENGLISH for x in words[slice(*clause(words, n))]) or n and clean(words[n - 1].text).lower() in ("ya", "या"):
            return 0  # a yoga mat; "ya nahi?" (or not?)
        if w in ("na", "ना", "न") and (n == len(words) - 1 or STOPS.search(words[n].text)):
            return 0  # "hai na?" (right?)
        return 2
    return (2 if w in ("nothing", "nobody", "nowhere") else 1) if NOT.fullmatch(w) else 0


def clause(words: list[Said], n: int) -> tuple[int, int]:
    """Where the thought around word n starts and ends."""
    lo, hi = n, n + 1
    while lo and not STOPS.search(words[lo - 1].text) and clean(words[lo].text).lower() not in BUT:
        lo -= 1
    while hi < len(words) and not STOPS.search(words[hi - 1].text) and clean(words[hi].text).lower() not in BUT:
        hi += 1
    return lo, hi


def sense(words: list[Said], lo: int, hi: int, most: int = 4) -> tuple[int, int] | None:
    """Words lo to hi with the "not" that belongs to them, or None when that gets too long for a headline."""
    left, right = clause(words, lo)[0], clause(words, hi - 1)[1]
    a = next((n for n in range(left, lo) if denies(words, n)), lo)
    b = next((n + 1 for n in range(hi, right) if denies(words, n) == 2), hi)
    if b > hi and clean(words[b - 1].text).lower() in ("mat", "मत", "na", "न", "ना") and b < right:  # "paisa mat kharcho": don't what?
        b += 1
    return (a, b) if b - a <= max(most, hi - lo) else None


def said_as(words: list[Said], text: str) -> bool:
    """Whether these caption words are exactly what is already written big on screen."""
    return [clean(w.text).lower() for w in words if clean(w.text)] == [clean(w).lower() for w in text.split() if clean(w)]


def listed(ln: L) -> list[str]:
    return [i for i in ln.items if clean(i)]


def title(st: Stage, ln: L) -> tuple[str, float]:
    """The line's strongest one to three words and when they are said. A headline the creator or the model wrote is kept."""
    written = ln.phrase if ln.line.card is not None and ln.line.card.headline and ln.phrase != look_card(st.edit.words, ln.line).headline else ""
    if written:
        return written, next((w.start for w in ln.words if bare(w.text) == bare(written.split()[0])), ln.key.start)
    words, best, top = ln.words, None, 0
    for lo in range(len(words)):
        for hi in range(lo + 1, min(lo + 3, len(words)) + 1):
            if not strong(words[hi - 1].text):
                break
            span, value = sense(words, lo, hi), sum(map(worth, words[lo:hi])) - 20 * (hi - lo > 1 and bare(words[hi - 1].text) in DANGLING)
            if span and value > top:
                best, top = span, value
            if STOPS.search(words[hi - 1].text):
                break
    if best is None:  # nothing strong, or the "not" is far away: then the denial itself, never the bare word
        key = words.index(ln.key) if ln.key in words else 0
        no = next((n for n in range(*clause(words, key)) if denies(words, n)), None)
        best = sense(words, key, key + 1) or (key, key + 1) if no is None else (no, min(len(words), no + 4)) if denies(words, no) == 1 else (max(0, no - 2), no + 1)
    return clean(" ".join(w.text for w in words[slice(*best)])), words[best[0]].start


def stress(words: list[Said], ln: L) -> int:
    """The one word in this caption worth stressing, or -1. Never a filler word."""
    good = [w for w in words if strong(w.text)]
    best = max(good, key=lambda w: worth(w) + (w.i == ln.key.i), default=None)
    return best.i if best is not None and worth(best) > 4 else -1


def pictures(ln: L, most: int = 2) -> list[tuple[Said, str]]:
    """The words of a line that can be drawn, plain things before vague ones, no picture twice."""
    out: list[tuple[Said, str]] = []
    for vague in (False, True):
        for w in ln.words:
            name = icon_of(w.text)
            if name and (bare(w.text) in VAGUE) == vague and name not in [n for _, n in out] and not (vague and out):
                out.append((w, name))
    return sorted(out[:most], key=lambda p: p[0].i)


def beside(st: Stage, ln: L, by: int) -> L | None:
    """The line before (-1) or after (1) this one."""
    return next((x for x in st.lines if x.n == ln.n + by), None)


def whole(st: Stage, fh: float) -> float:
    """A face height at which the cut-out is as wide as the frame, so an arm is not sliced off at the side of the footage."""
    return max(fh, min(540, st.face[2] * W / st.ratio + 2))


def hem(st: Stage, cut: Spot | None) -> int | None:
    """Where a big-headed character's cut-out may stop short of the frame's bottom (they sit behind a desk): a style covers it from here."""
    return int(cut.y + .66 * H * cut.s) if cut and st.seated else None


def settle(st: Stage, ln: L, start: float, end: float, move: float = .42) -> float:
    """When a caption may appear: not while the speaker is still gliding to a new place, or it would cross their face."""
    prev = beside(st, ln, -1)
    moved = prev is not None and (prev.layout == "face") != (ln.layout == "face") and "broll" not in (prev.layout, ln.layout)
    return max(start, min(ln.start + move, end - .3)) if moved else start


def rowed(words: list[Said], lines: list[str], draw) -> str:
    """The words, broken where typeset() broke the text."""
    out, left = [], list(words)
    for line in lines:
        n = len(line.split())
        out.append(" ".join(map(draw, left[:n])))
        left = left[n:]
    return "<br>".join(out)


def upper(text: str) -> str:
    return text[:1].upper() + text[1:]


# ---------------------------------------------------------------- Top Stage

FLOOR = 750


class Play:
    """One act: flat shapes in a 1080 x 900 drawing, standing on the floor at y 750. `hit` is the word it acts out."""

    def __init__(self, st: Stage, a: float, b: float, hit: float):
        self.st, self.a, self.b, self.id, self.parts = st, a, b, st.uid(), []
        self.hit = max(a + 0.35, min(hit, b - 0.6))

    def add(self, cls: str, body: str) -> None:
        self.parts.append(f'<g class="{cls}">{body}</g>')

    def come(self, cls: str, start: str, end: str, at: float) -> None:
        if self.a and at < self.a + .12:  # already standing on the stage when it wipes in, so no stage is ever empty
            return
        self.st.enter(f"#{self.id} .{cls}", start, end, at)

    def pop(self, cls: str, at: float, origin: str = "50% 50%") -> None:
        self.come(cls, f'scale: 0, transformOrigin: "{origin}"', f'scale: 1, transformOrigin: "{origin}", duration: .42, ease: "back.out(1.9)"', at)

    def fall(self, cls: str, at: float, turn: float = 0) -> None:
        self.come(cls, f'y: -820, rotation: {turn}, transformOrigin: "50% 100%"', 'y: 0, rotation: 0, duration: .5, ease: "bounce.out"', at)

    def do(self, cls: str, to: str, at: float) -> None:
        self.st.tw(f'tl.to("#{self.id} .{cls}", {{{to}}}, {at:.3f});')

    def beat(self, cls: str, to: str, at: float, half: float = 0.45, origin: str = "50% 50%") -> None:
        """A small there-and-back move, repeated to the end of the line, so a long hold stays alive."""
        times = int((self.b - at) / half)
        if times > 0:
            self.do(cls, f'{to}, transformOrigin: "{origin}", duration: {half}, yoyo: true, repeat: {times - 1}, ease: "sine.inOut"', at)


def disc(x: float, y: float, r: float, fill: str, extra: str = "") -> str:
    return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.0f}" fill="{fill}" {extra}/>'


def slab(x: float, y: float, w: float, h: float, r: float, fill: str, extra: str = "") -> str:
    return f'<rect x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" rx="{r:.0f}" fill="{fill}" {extra}/>'


def glyph(name: str, x: float, y: float, size: float, colour: str, stroke: float = 1.8) -> str:
    """A line icon centred on (x, y) inside a drawing."""
    return f'<svg x="{x - size / 2:.0f}" y="{y - size / 2:.0f}" width="{size:.0f}" height="{size:.0f}" viewBox="0 0 24 24" style="color:{colour};overflow:visible">{icons.svg(name, 24, stroke, "ico")}</svg>'


INK, ONE, TWO, THREE, SHADE, PAPER = "var(--ink)", "var(--accent)", "var(--second)", "var(--third)", "rgba(28,27,34,.15)", "#fff"


def act_coins(p: Play, down: bool = False) -> None:
    stacks = [9, 6, 3] if down else [3, 6, 9]
    n = 0
    for s, tall in enumerate(stacks):
        for k in range(tall):
            x, y = 90 + s * 245, FLOOR - 46 * (k + 1)
            top = down and s == 0 and k >= 4
            p.add(f"c{n}{' off' if top else ''}", slab(x, y, 210, 42, 21, THREE) + slab(x, y + 26, 210, 16, 8, SHADE))
            p.come(f"c{n}", "y: -900", 'y: 0, duration: .34, ease: "power2.in"', p.a + 0.04 + n * 0.045)
            n += 1
    if down:
        p.do("off", 'x: 1240, y: -260, rotation: 200, transformOrigin: "50% 50%", duration: .55, stagger: {each: .05, from: "end"}, ease: "power2.in"', p.hit)
    else:  # one more coin rolls in on the word
        p.add("big", disc(940, FLOOR - 118, 118, ONE) + disc(940, FLOOR - 118, 84, "none", f'stroke="{PAPER}" stroke-width="12"') + slab(928, FLOOR - 166, 24, 96, 12, PAPER))
        p.come("big", 'x: 420, rotation: 400, transformOrigin: "50% 50%"', 'x: 0, rotation: 0, transformOrigin: "50% 50%", duration: .6, ease: "power2.out"', p.hit - 0.3)
        p.beat("big", "rotation: -14", p.hit + 0.35, 0.5)


def act_loss(p: Play) -> None:
    act_coins(p, True)


def act_clock(p: Play) -> None:
    cx, cy, r = 540, 455, 262
    p.add("clock", f'<path d="M{cx - 150} {cy + 190} L{cx - 205} {FLOOR} M{cx + 150} {cy + 190} L{cx + 205} {FLOOR}" stroke="{INK}" stroke-width="40" stroke-linecap="round"/>' + disc(cx, cy, r + 22, INK) + disc(cx, cy, r, PAPER)
          + f'<circle class="pie" cx="{cx}" cy="{cy}" r="104" fill="none" stroke="{THREE}" stroke-width="208" pathLength="100" stroke-dasharray="100 100" stroke-dashoffset="70" transform="rotate(-90 {cx} {cy})"/>'
          + "".join(f'<rect x="{cx - 7}" y="{cy - r + 22}" width="14" height="{46 if t % 3 == 0 else 24}" rx="7" fill="{INK}" transform="rotate({t * 30} {cx} {cy})"/>' for t in range(12))
          + f'<g class="hour"><rect x="{cx - 13}" y="{cy - 128}" width="26" height="140" rx="13" fill="{INK}"/></g><g class="min"><rect x="{cx - 9}" y="{cy - 200}" width="18" height="215" rx="9" fill="{ONE}"/></g>' + disc(cx, cy, 24, INK))
    p.fall("clock", p.a + 0.02, -14)
    turns = max(1, round((p.b - p.a) / 1.5))
    for cls, by in (("min", 360 * turns), ("hour", 30 * turns)):  # time really passes while the line is said
        p.st.tw(f'tl.fromTo("#{p.id} .{cls}", {{rotation: 0, svgOrigin: "{cx} {cy}"}}, {{rotation: {by}, svgOrigin: "{cx} {cy}", duration: {p.b - p.a:.3f}, ease: "none", immediateRender: false}}, {p.a:.3f});')
    p.st.tw(f'tl.fromTo("#{p.id} .pie", {{strokeDashoffset: 100}}, {{strokeDashoffset: 0, duration: {p.b - p.a:.3f}, ease: "none", immediateRender: false}}, {p.a:.3f});')
    p.do("clock", 'rotation: 5, transformOrigin: "50% 100%", duration: .07, yoyo: true, repeat: 5, ease: "sine.inOut"', p.hit)


def act_calendar(p: Play) -> None:
    x, y = 260, 190
    p.add("cal", slab(x, y, 560, 540, 44, PAPER) + f'<path d="M{x} {y + 130}V{y + 44}a44 44 0 0 1 44-44h472a44 44 0 0 1 44 44v86z" fill="{ONE}"/>' + "".join(slab(x + d, y - 36, 26, 84, 13, INK) for d in (130, 404)))
    p.fall("cal", p.a + 0.02, 10)
    days = 15
    for d in range(days):
        dx, dy = x + 78 + d % 5 * 101, y + 205 + d // 5 * 118
        p.add(f"d{d}", disc(dx, dy, 34, TWO if d < days - 1 else ONE))
        p.pop(f"d{d}", p.a + 0.4 + d * min(0.09, (p.hit - p.a) / days) if d < days - 1 else max(p.hit, p.a + 0.5))
    p.beat(f"d{days - 1}", "scale: 1.3", max(p.hit, p.a + 0.5) + 0.5)


def act_grow(p: Play, down: bool = False) -> None:
    tall = [110, 190, 290, 400, 510]
    tall = tall[::-1] if down else tall
    for n, h in enumerate(tall):
        p.add(f"b{n}", slab(70 + n * 194, FLOOR - h, 164, h, 24, (ONE if not down else TWO) if n == 4 else SHADE))
        p.come(f"b{n}", 'scaleY: 0, transformOrigin: "50% 100%"', 'scaleY: 1, transformOrigin: "50% 100%", duration: .4, ease: "back.out(1.5)"', p.a + 0.04 + n * 0.07)
    p.add("ball", disc(152, FLOOR - tall[0] - 48, 48, INK))
    p.fall("ball", p.a + 0.15)
    hop = min(0.3, max(0.16, (p.b - p.a - 1.1) / 5))
    at = max(p.a + 0.65, p.hit - 3 * hop)
    for n in range(1, 5):  # a ball climbs (or comes down) the steps
        up = max(0, tall[n] - tall[n - 1]) + 70
        p.do("ball", f'x: {n * 194}, duration: {hop:.3f}, ease: "none"', at)
        p.do("ball", f'y: {tall[0] - tall[n - 1] - up}, duration: {hop / 2:.3f}, ease: "power2.out"', at)
        p.do("ball", f'y: {tall[0] - tall[n]}, duration: {hop / 2:.3f}, ease: "power2.in"', at + hop / 2)
        at += hop


def act_fall(p: Play) -> None:
    act_grow(p, True)


def act_people(p: Play) -> None:
    for n, (x, s) in enumerate(((120, .74), (310, .88), (540, 1.12), (770, .88), (960, .74))):
        w, h, r = 176 * s, 230 * s, 66 * s
        p.add(f"p{n}", f'<path d="M{x - w / 2:.0f} {FLOOR}v{-(h - w / 2):.0f}a{w / 2:.0f} {w / 2:.0f} 0 0 1 {w:.0f} 0v{h - w / 2:.0f}z" fill="{(TWO, THREE, ONE, THREE, TWO)[n]}"/>' + disc(x, FLOOR - h - r * .72, r, INK))
        p.come(f"p{n}", "y: 480", 'y: 0, duration: .45, ease: "back.out(1.5)"', p.a + 0.02 + (0.12 * abs(n - 2) if p.a or n == 2 else 0.2 + 0.12 * abs(n - 2)))
        p.do(f"p{n}", 'y: -58, duration: .17, yoyo: true, repeat: 1, ease: "power2.out"', p.hit + 0.3 + 0.07 * n)


def act_talk(p: Play) -> None:
    p.add("say", slab(80, 190, 560, 250, 90, ONE) + f'<path d="M170 420 L150 520 L290 430z" fill="{ONE}"/>')
    for n in range(7):
        p.add(f"w{n}", slab(164 + n * 58, 315 - (46, 80, 60, 92, 56, 78, 40)[n] / 1.0, 28, (92, 160, 120, 184, 112, 156, 80)[n], 14, PAPER))
        p.come(f"w{n}", 'scaleY: .1, transformOrigin: "50% 50%"', 'scaleY: 1, transformOrigin: "50% 50%", duration: .25, ease: "power2.out"', p.a + 0.28 + n * 0.04)
        p.beat(f"w{n}", f"scaleY: {(.3, .45, .25, .5, .35, .3, .55)[n]}", p.a + 0.6 + n * 0.05, 0.2 + n % 3 * 0.04)
    p.pop("say", p.a + 0.02, "15% 100%")
    p.add("reply", slab(520, 490, 480, 200, 84, TWO) + f'<path d="M900 660 L940 {FLOOR} L800 680z" fill="{TWO}"/>' + "".join(f'<g class="dot{n}">{disc(650 + n * 110, 590, 28, PAPER)}</g>' for n in range(3)))
    p.pop("reply", p.hit, "90% 100%")
    for n in range(3):
        p.beat(f"dot{n}", "y: -26", p.hit + 0.4 + n * 0.12, 0.3)


def act_idea(p: Play) -> None:
    cx, cy = 540, 440
    for n in range(9):
        p.add(f"r{n}", f'<rect x="{cx - 13}" y="{cy - 292}" width="26" height="78" rx="13" fill="{ONE}" transform="rotate({n * 30 - 120} {cx} {cy})"/>')
        p.come(f"r{n}", f'opacity: 0, scale: .3, svgOrigin: "{cx} {cy}"', f'opacity: 1, scale: 1, svgOrigin: "{cx} {cy}", duration: .35, ease: "back.out(2.4)"', p.hit + n * 0.025)
        p.beat(f"r{n}", f'scale: 1.1, svgOrigin: "{cx} {cy}"', p.hit + 0.6, 0.5)
    p.add("bulb", slab(cx - 74, cy + 130, 148, 178, 40, INK) + "".join(slab(cx - 74, cy + 196 + k * 38, 148, 14, 7, "rgba(255,255,255,.35)") for k in range(2)) + disc(cx, cy, 182, PAPER)
          + f'<circle class="lit" cx="{cx}" cy="{cy}" r="182" fill="{THREE}"/><path d="M{cx - 44} {cy + 140} V{cy + 10} l22 -50 l22 50 l22 -50 l22 50 V{cy + 140}" fill="none" stroke="{INK}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>')
    p.fall("bulb", p.a + 0.02, 12)
    p.come("lit", "opacity: 0", "opacity: 1, duration: .1", p.hit)  # the light goes on when the idea is said
    p.do("bulb", 'scale: 1.07, transformOrigin: "50% 100%", duration: .14, yoyo: true, repeat: 1, ease: "power2.out"', p.hit)


def act_ride(p: Play, name: str) -> None:
    air = name == "plane"
    if air:
        for n, (x, y, s) in enumerate(((180, 240, 1), (760, 330, 1.3), (430, 600, .8), (1180, 560, 1))):
            p.add("cloud", slab(x, y, 230 * s, 62 * s, 31 * s, PAPER) + disc(x + 90 * s, y, 58 * s, PAPER) + disc(x + 150 * s, y + 8, 44 * s, PAPER))
    else:
        for x in range(-60, 2600, 210):
            p.add("dash", slab(x, FLOOR + 32, 120, 16, 8, INK))
        for x, h in ((90, 210), (560, 300), (980, 170), (1420, 260)):
            p.add("cloud", slab(x, FLOOR - h, 190, h, 26, SHADE))
    p.st.drift(f"#{p.id} .cloud", "x: 60", f"x: {-90 * (p.b - p.a):.0f}", p.a, p.b)
    if not air:
        p.st.drift(f"#{p.id} .dash", "x: 0", f"x: {-520 * min(p.b - p.a, 3):.0f}", p.a, p.b)
    y = 440 if air else FLOOR - 178
    p.add("ride", f'<g class="hop">{disc(540, y, 205, ONE)}{glyph(name, 540, y, 250, PAPER, 1.7)}</g>')
    p.come("ride", "x: -860", 'x: 0, duration: .75, ease: "power3.out"', p.a + 0.02)
    p.beat("hop", "y: -14, rotation: 1.5" if not air else "y: -34, rotation: -5", p.a + 0.3, 0.18 if not air else 0.6, "50% 100%")
    p.do("ride", 'x: 60, scale: 1.08, transformOrigin: "50% 100%", duration: .3, ease: "back.out(2)"', p.hit + 0.3)


def act_path(p: Play, name: str) -> None:
    road = "M90 690 C 330 690 250 420 480 430 S 660 650 850 560"
    p.add("road", f'<path d="{road}" fill="none" stroke="{SHADE}" stroke-width="30" stroke-linecap="round"/><path class="done" d="{road}" pathLength="100" stroke-dasharray="100 200" fill="none" stroke="{TWO}" stroke-width="30" stroke-linecap="round"/>' + disc(90, 690, 44, INK))
    p.come("done", "strokeDashoffset: 104", f'strokeDashoffset: 0, duration: {max(.4, p.hit - p.a):.2f}, ease: "power2.inOut"', p.a + (0.02 if p.a else 0.26))
    p.add("pin", f'<path d="M850 556 C 770 440 706 380 706 300 a144 144 0 0 1 288 0 C 994 380 930 440 850 556z" fill="{ONE}"/>' + (disc(850, 300, 58, PAPER) if name == "map-pin" else glyph(name, 850, 300, 140, PAPER, 2.2)))
    p.fall("pin", p.hit, -10)
    p.beat("pin", "scaleY: .94, scaleX: 1.04", p.hit + 0.6, 0.45, "50% 100%")


def act_night(p: Play, name: str = "moon") -> None:
    day = name == "sun"
    p.st.uid()
    clip = f"{p.id}w"
    p.add("win", f'<defs><clipPath id="{clip}"><rect x="190" y="180" width="700" height="{FLOOR - 200}" rx="60"/></clipPath></defs>' + slab(168, 158, 744, FLOOR - 156, 78, INK)
          + f'<g clip-path="url(#{clip})">' + slab(190, 180, 700, 560, 0, "#8fd0ff" if day else "#1d2459")
          + ("" if day else "".join(f'<g class="s{n}">{disc(x, y, r, PAPER)}</g>' for n, (x, y, r) in enumerate(((270, 260, 9), (420, 330, 6), (330, 440, 7), (800, 250, 8), (740, 480, 6), (560, 250, 6)))))
          + f'<g class="orb">{disc(560, 400, 118, THREE)}{"" if day else disc(612, 366, 100, "#1d2459")}</g>'
          + f'<path d="M190 740 V640 Q 360 560 540 630 T 890 600 V740z" fill="{"#54b36a" if day else "#0f1438"}"/></g>')
    p.fall("win", p.a + 0.02)
    p.come("orb", "y: 380", f'y: 0, duration: {max(.7, min(1.4, p.hit - p.a + .4)):.2f}, ease: "power2.out"', p.a + 0.3)
    for n in range(0 if day else 6):
        p.beat(f"s{n}", "scale: .3", p.a + 0.4 + n * 0.13, 0.5)


def act_house(p: Play) -> None:
    p.add("wall", slab(280, 420, 520, FLOOR - 420, 20, PAPER))
    p.come("wall", 'scaleY: 0, transformOrigin: "50% 100%"', 'scaleY: 1, transformOrigin: "50% 100%", duration: .4, ease: "back.out(1.4)"', p.a + 0.02)
    p.add("roof", f'<path d="M540 170 L880 440 Q 890 470 850 470 H230 Q 190 470 200 440z" fill="{ONE}"/>')
    p.fall("roof", p.a + (0.22 if p.a else 0.3), 8)
    p.add("door", slab(600, 560, 130, FLOOR - 560, 20, TWO) + disc(700, 660, 10, PAPER))
    p.come("door", 'scaleY: 0, transformOrigin: "50% 100%"', 'scaleY: 1, transformOrigin: "50% 100%", duration: .3, ease: "back.out(1.6)"', p.a + 0.5)
    p.add("window", slab(350, 540, 170, 130, 18, THREE) + f'<path d="M435 540v130M350 605h170" stroke="{INK}" stroke-width="12"/>')
    p.pop("window", p.hit + 0.2)


def act_blocks(p: Play) -> None:
    n = 0
    for row, count in enumerate((4, 3, 2, 1)):  # a tower goes up block by block; the last one lands on the word
        for k in range(count):
            p.add(f"b{n}", slab(540 - count * 92 + k * 184, FLOOR - 138 * (row + 1), 176, 130, 22, (TWO, THREE, SHADE)[(k + row) % 3] if row < 3 else ONE))
            p.come(f"b{n}", f"y: -800, rotation: {(-14, 10)[n % 2]}", 'y: 0, rotation: 0, duration: .34, ease: "back.out(1.1)"', p.a + 0.03 + n * min(0.1, (p.hit - p.a) / 10) if row < 3 else p.hit)
            n += 1
    p.beat("b9", "rotation: 5", p.hit + 0.45, 0.5, "50% 100%")


def act_stop(p: Play) -> None:
    p.add("wall", slab(700, 210, 150, FLOOR - 210, 26, ONE) + "".join(slab(700, 290 + k * 130, 150, 54, 0, PAPER) for k in range(4)))
    p.fall("wall", p.a + 0.02)
    p.add("ball", f'<g class="spin">{disc(570, FLOOR - 125, 125, TWO)}{slab(545, FLOOR - 215, 50, 180, 25, PAPER)}</g>')
    p.come("ball", "x: -400", 'x: 0, duration: .4, ease: "power2.in"', p.hit - 0.1 if p.hit > .4 else .3)
    p.come("spin", 'rotation: -340, transformOrigin: "50% 50%"', 'rotation: 0, transformOrigin: "50% 50%", duration: .4, ease: "power2.in"', p.hit - 0.1)
    p.do("ball", 'x: -230, duration: .6, ease: "power2.out"', p.hit + 0.3)
    p.do("spin", 'rotation: -110, duration: .6, ease: "power2.out"', p.hit + 0.3)
    p.beat("spin", "rotation: -96", p.hit + 0.95, 0.5)
    p.do("wall", 'rotation: 7, transformOrigin: "50% 100%", duration: .08, yoyo: true, repeat: 3, ease: "sine.inOut"', p.hit + 0.3)


def act_cheer(p: Play, name: str) -> None:
    p.add("pod", slab(330, 610, 420, FLOOR - 610, 22, INK) + slab(120, 680, 250, FLOOR - 680, 18, SHADE) + slab(710, 680, 250, FLOOR - 680, 18, SHADE))
    p.come("pod", "y: 200", 'y: 0, duration: .35, ease: "back.out(1.4)"', p.a + 0.02)
    rnd = random.Random(7)
    for n in range(16):  # confetti
        x, y = 540 + rnd.randint(-430, 430), 180 + rnd.randint(0, 330)
        p.add(f"f{n}", slab(x, y, 34, 34 if n % 3 else 16, 17 if n % 3 == 1 else 5, (ONE, TWO, THREE)[n % 3]))
        p.come(f"f{n}", f"x: {540 - x}, y: {430 - y}, scale: 0, rotation: 0", f'x: 0, y: 0, scale: 1, rotation: {rnd.randint(90, 400)}, duration: .6, ease: "power3.out"', p.hit + 0.05)
        p.do(f"f{n}", f'y: {rnd.randint(60, 200)}, rotation: "+=120", duration: {max(.3, p.b - p.hit - .6):.2f}, ease: "sine.in"', p.hit + 0.65)
    p.add("star", disc(540, 430, 178, ONE) + glyph(name, 540, 430, 210, PAPER, 1.9))
    p.fall("star", p.a + 0.1)
    p.do("star", 'y: -46, scale: 1.08, transformOrigin: "50% 100%", duration: .2, yoyo: true, repeat: 1, ease: "power2.out"', p.hit)


def act_cup(p: Play) -> None:
    p.add("cup", f'<path d="M760 480 h50 a90 90 0 0 1 0 180 h-70" fill="none" stroke="{ONE}" stroke-width="46"/><path d="M290 420 h490 v170 a160 160 0 0 1 -160 160 h-170 a160 160 0 0 1 -160 -160z" fill="{ONE}"/>' + slab(290, 400, 490, 60, 30, INK))
    p.fall("cup", p.a + 0.02, 8)
    for n in range(3):
        p.add(f"v{n}", f'<path d="M{420 + n * 115} 350 q-45 -45 0 -90 t0 -90" pathLength="100" stroke-dasharray="100 200" fill="none" stroke="{INK}" stroke-width="22" stroke-linecap="round"/>')
        p.come(f"v{n} path", "strokeDashoffset: 106", 'strokeDashoffset: 0, duration: .6, ease: "power2.out"', max(p.a + 0.45, p.hit - 0.1) + n * 0.12)
        p.beat(f"v{n}", "x: 16, y: -14", p.a + 0.6 + n * 0.1, 0.55)


def act_prop(p: Play, name: str) -> None:
    """Anything else that has a picture: it lands on a plinth and is drawn as the word is said."""
    p.add("pod", slab(320, 660, 440, FLOOR - 660, 22, INK))
    p.come("pod", "y: 160", 'y: 0, duration: .3, ease: "back.out(1.4)"', p.a + 0.02)
    p.add("prop", slab(320, 200, 440, 440, 110, ONE) + f'<g class="draw">{glyph(name, 540, 420, 290, PAPER, 1.7)}</g>')
    p.fall("prop", p.a + 0.08, -20)
    p.come("draw svg svg *", 'strokeDasharray: "1 2", strokeDashoffset: 1.12', 'strokeDashoffset: 0, duration: .34, stagger: .04, ease: "power2.out"', p.a + 0.14)
    p.do("prop", 'scale: 1.08, transformOrigin: "50% 100%", duration: .16, yoyo: true, repeat: 1, ease: "power2.out"', p.hit + 0.2)
    p.beat("prop", "rotation: 3", p.hit + 0.6, 0.7, "50% 100%")


def act_switch(p: Play) -> None:
    """Off, stop, never: a big switch flips."""
    p.add("box", slab(240, 210, 600, 400, 70, PAPER) + slab(480, 610, 120, FLOOR - 610, 0, INK) + slab(330, 300, 420, 220, 110, ONE) + f'<g class="off">{slab(330, 300, 420, 220, 110, INK)}</g><g class="knob">{disc(640, 410, 86, PAPER)}</g>')
    p.fall("box", p.a + 0.02, 8)
    p.come("off", "opacity: 0", "opacity: 1, duration: .16", p.hit + .06)
    p.come("knob", "x: 0", 'x: -200, duration: .24, ease: "back.out(1.6)"', p.hit)
    p.do("box", 'rotation: -4, transformOrigin: "50% 100%", duration: .1, yoyo: true, repeat: 3, ease: "sine.inOut"', p.hit + .1)
    p.beat("knob", "scale: .9", p.hit + .7, .55)


def act_move(p: Play) -> None:
    """Move, leave, go: something is carried out of the door."""
    p.add("door", slab(640, 170, 330, FLOOR - 170, 24, INK) + slab(676, 206, 258, FLOOR - 206, 10, THREE) + f'<path d="M676 {FLOOR} L760 610 H934 V{FLOOR}z" fill="{SHADE}"/>')
    p.come("door", "y: 620", 'y: 0, duration: .4, ease: "back.out(1.2)"', p.a + .02)
    p.add("box", f'<g class="hop">{slab(120, FLOOR - 280, 280, 280, 34, ONE)}{slab(230, FLOOR - 280, 60, 280, 0, "rgba(255,255,255,.45)")}</g>')
    p.beat("hop", "y: -22, rotation: 2", p.a + .1, .16, "50% 100%")
    p.do("box", f'x: 546, y: -60, scale: .62, transformOrigin: "50% 100%", duration: {max(.5, min(1.2, p.b - p.hit - .2)):.2f}, ease: "power2.inOut"', p.hit - .1)


def act_scale(p: Play) -> None:
    """Better, harder, the same: two things are weighed."""
    p.add("post", slab(516, 270, 48, FLOOR - 270, 24, INK) + slab(380, FLOOR - 44, 320, 44, 22, INK))
    pans = "".join(f'<path d="M{x} 290 L{x - 120} 560 M{x} 290 L{x + 120} 560" stroke="{INK}" stroke-width="12"/><path d="M{x - 150} 556 h300 a150 90 0 0 1 -300 0z" fill="{THREE}"/>' for x in (230, 850))
    p.add("beam", slab(210, 262, 660, 44, 22, INK) + pans + disc(230, 474, 82, ONE) + slab(776, 408, 148, 148, 26, TWO) + disc(540, 284, 46, ONE))
    p.come("post", "y: 500", 'y: 0, duration: .35, ease: "back.out(1.2)"', p.a + .02)
    o = 'svgOrigin: "540 284"'
    p.st.tw(f'gsap.set("#{p.id} .beam", {{rotation: -8, {o}}});')
    p.do("beam", f'rotation: 8, {o}, duration: .6, ease: "back.out(2)"', p.hit)
    if p.b - p.hit > 1:
        p.do("beam", f'rotation: 5.5, {o}, duration: .6, yoyo: true, repeat: {int((p.b - p.hit - .6) / .6)}, ease: "sine.inOut"', p.hit + .6)


def act_focus(p: Play) -> None:
    """The word that counts: one dot out of many grows and takes the colour."""
    for n in range(15):
        x, y = 160 + n % 5 * 190, 240 + n // 5 * 195
        if n != 7:
            p.add(f"o{n}", disc(x, y, 58, SHADE))
            p.do(f"o{n}", f'x: {(x - 540) * .12:.0f}, y: {(y - 435) * .16:.0f}, scale: .72, transformOrigin: "50% 50%", duration: .4, ease: "back.out(1.6)"', p.hit)
    p.add("one", disc(540, 435, 58, SHADE) + f'<g class="lit">{disc(540, 435, 58, ONE)}</g>')
    p.come("lit", "opacity: 0", "opacity: 1, duration: .12", p.hit)
    p.do("one", 'scale: 2.5, transformOrigin: "50% 50%", duration: .45, ease: "back.out(1.8)"', p.hit)
    p.beat("one", "scale: 2.3", p.hit + .5, .5)


def act_hop(p: Play) -> None:
    """Three shapes take turns, and the middle one jumps on the word."""
    for n, body in enumerate((disc(220, FLOOR - 120, 120, TWO), f'<path d="M540 {FLOOR - 330} L720 {FLOOR} H360z" fill="{ONE}" stroke="{ONE}" stroke-width="30" stroke-linejoin="round" transform="translate(0 -15)"/>', slab(750, FLOOR - 220, 220, 220, 34, THREE))):
        p.add(f"h{n}", body)
        if n != 1:
            p.beat(f"h{n}", "y: -70", p.a + .1 + n * .15, .3)
    p.do("h1", 'y: -210, rotation: 120, transformOrigin: "50% 62%", duration: .32, ease: "power2.out"', p.hit)
    p.do("h1", 'y: 0, duration: .34, ease: "bounce.out"', p.hit + .32)


# what a line without a picture gets, by what it is about
PLAIN = {"switch": act_switch, "move": act_move, "scale": act_scale, "focus": act_focus, "hop": act_hop}
ABOUT = {"switch": frozenset("off stop stops stopped quit never mute block band बंद".split()),
         "move": frozenset("move moves moved leave leaves left out away bring carry travel enter door nikalo jao जाओ निकालो".split()),
         "scale": frozenset("better worse than instead difference different hard harder easy easier difficult cheap expensive equal fair matters mushkil aasan मुश्किल आसान".split())}

ACTS = {"banknote": act_coins, "wallet": act_coins, "piggy-bank": act_coins, "clock": act_clock, "hourglass": act_clock, "calendar": act_calendar, "trending-up": act_grow, "chart-column": act_grow,
        "trending-down": act_fall, "users": act_people, "user": act_people, "handshake": act_people, "message-circle": act_talk, "mic": act_talk, "lightbulb": act_idea, "brain": act_idea,
        "bed": act_night, "moon": act_night, "house": act_house, "building-2": act_blocks, "layers": act_blocks, "puzzle": act_blocks, "code": act_blocks, "wrench": act_blocks,
        "triangle-alert": act_stop, "x": act_stop, "coffee": act_cup}
NAMED = {**dict.fromkeys(("car", "bus", "bike", "train-front", "ship", "shopping-cart", "plane"), act_ride), **dict.fromkeys(("map-pin", "flag", "arrow-right", "footprints", "globe"), act_path), "sun": act_night,
         **dict.fromkeys(("trophy", "medal", "star", "party-popper", "cake", "thumbs-up", "smile", "gift", "check", "target", "heart"), act_cheer)}
LOSING = frozenset("spend spent lost lose loses losing cost costs broke waste wasted less cut".split())


def act_number(p: Play, stat: str, size_to: int = 760) -> None:
    """A spoken figure: counted out, filled in, or climbed to."""
    value = next(iter(numbers(stat)), (0, "", ""))[0]
    if "%" in stat and 0 < value <= 100:
        ring = f'cx="540" cy="450" r="236" fill="none" stroke-width="76" pathLength="100"'
        size = typeset(stat, 320, 150, 40, .68)[0]
        p.add("ring", f'<circle {ring} stroke="{SHADE}"/><circle class="part" {ring} stroke="{ONE}" stroke-dasharray="{value:g} 100" transform="rotate(-90 540 450)"/>'
              + f'<text x="540" y="{450 + size * .36:.0f}" text-anchor="middle" font-size="{size}" fill="{INK}">{esc(stat)}</text>')
        p.pop("ring", p.a + 0.02)
        p.come("part", f"strokeDashoffset: {value:g}", 'strokeDashoffset: 0, duration: .8, ease: "power3.inOut"', p.hit - 0.1)
        return
    if 1 < value <= 10 and value == int(value):
        n = int(value)
        wide = n if n < 5 else (n + 1) // 2
        step = min(240, 940 / wide)
        r = step * .44 if n < 5 else min(step * .44, 118)
        for k in range(n):
            row, col = divmod(k, wide)
            count = min(wide, n - row * wide)
            x, y = 540 + (col - (count - 1) / 2) * step, FLOOR - r - (0 if n < 5 else (1 - row) * (r * 2 + 24))
            p.add(f"n{k}", disc(x, y, r, (ONE, TWO, THREE)[k % 3]) + f'<text x="{x:.0f}" y="{y + r * .36:.0f}" text-anchor="middle" font-size="{r:.0f}" fill="{PAPER if k % 3 < 2 else INK}">{k + 1}</text>')
            p.fall(f"n{k}", p.a + 0.03 + k * min(0.16, (p.b - p.a - 0.8) / n), -30)
            p.do(f"n{k}", 'y: -54, duration: .16, yoyo: true, repeat: 1, ease: "power2.out"', max(p.hit, p.a + 0.6) + 0.35 + k * 0.05)
        return
    tall = [70, 120, 180, 250, 330]
    for n, h in enumerate(tall):
        p.add(f"b{n}", slab(70 + n * 194, FLOOR - h, 164, h, 24, ONE if n == 4 else SHADE))
        p.come(f"b{n}", 'scaleY: 0, transformOrigin: "50% 100%"', 'scaleY: 1, transformOrigin: "50% 100%", duration: .45, ease: "back.out(1.5)"', p.a + 0.04 + n * 0.08 if n < 4 else p.hit)
    size = fit(stat, 940, 250, 90, .62)
    p.add("num", f'<text x="70" y="{180 + size * .74:.0f}" font-size="{size}" fill="{INK}">{esc(stat)}</text>')
    p.come("num", 'scale: .3, opacity: 0, transformOrigin: "0% 100%"', 'scale: 1, opacity: 1, transformOrigin: "0% 100%", duration: .4, ease: "back.out(1.7)"', p.hit - 0.05)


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
      .ts .floor { position: absolute; left: 0; right: 0; bottom: 0; height: 150px; background: rgba(28,27,34,.09); }
      .ts .play { position: absolute; left: 0; top: 0; width: 1080px; height: 900px; overflow: visible; }
      .ts .a { position: absolute; display: grid; place-items: center; }
      .tsc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; font-size: 74px; line-height: 1; letter-spacing: -.02em; }
      .tsc .in { background: #15141a; color: #fff; padding: 22px 38px 26px; border-radius: 26px; box-shadow: 0 16px 0 rgba(0,0,0,.25); }
      .tsc .hot { color: var(--third); }
      .tsw { left: 0; top: 0; width: 1080px; height: 900px; padding: 150px 40px 130px; flex-direction: column; align-items: center; justify-content: center; gap: 4px; flex-wrap: nowrap; font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif;
             line-height: 1; letter-spacing: -.03em; color: var(--ink); white-space: nowrap; } .tsw .hot { color: var(--accent); }"""

    def kind(self, st: Stage, ln: L) -> str:
        """picture | list | number | an icon to act out | words. The same act never plays twice in a row."""
        kind = ""
        for x in st.lines[:next((n for n, x in enumerate(st.lines) if x is ln), 0) + 1]:
            kind = self.act(x, kind)
        return kind

    def act(self, ln: L, last: str) -> str:
        if ln.layout in ("face", "broll"):
            return ""
        if ln.image:
            return "picture"
        if len(listed(ln)) >= 2:
            return "list"
        if ln.stat:
            return "number"
        if len(ln.words) < 3:  # "Wow!" is its own picture
            return "words"
        said = [clean(w.text).lower() for w in ln.words]
        if "off" in said and {"turn", "switch", "turned", "switched"} & set(said) and last != "switch":
            return "switch"

        def same(name: str) -> bool:
            return name == last or last in ACTS and ACTS.get(name) is ACTS[last]

        def fits(p: tuple[Said, str]) -> tuple:  # the thing named beats a warning sign, and what the line denies comes last
            n = ln.words.index(p[0])
            return ACTS.get(p[1]) is not act_stop, not any(denies(ln.words, x) for x in range(clause(ln.words, n)[0], n)), p[0].i == ln.key.i, -abs(p[0].i - ln.key.i) if ln.key.i >= 0 and re.search(r"\d", ln.key.text) else 0, p[1] in ACTS or p[1] in NAMED, -p[0].i
        seen = [p for p in pictures(ln, 9) if not same(p[1])]
        if seen:
            return max(seen, key=fits)[1]
        about = next((k for k, some in ABOUT.items() if k != last and some & set(said)), "")
        return about or ("hop" if last == "focus" else "focus")

    def scene(self, st: Stage, ln: L) -> None:
        """One idea at a time, acted out with simple shapes; what happens, happens on the word."""
        a, b, kind = ln.start, ln.end, self.kind(st, ln)
        prev, nxt = beside(st, ln, -1), beside(st, ln, 1)
        p = Play(st, a, b, ln.key.start)
        html = '<div class="floor"></div>'
        if kind == "picture":
            html = f'<div class="a" style="inset:0">{st.picture(ln.image, a, b)}</div>'
        elif kind == "list":
            rows = listed(ln)[:4]
            step = 580 // len(rows)
            tall = min(step - 26, 160)
            for n, item in enumerate(rows):
                said = next((w.start for w in ln.words if bare(w.text) == bare(item.split()[0])), a + n * ln.dur / 5)
                html += (f'<div class="a i{n}" style="left:80px;width:920px;top:{170 + n * step + (step - tall) // 2}px;height:{tall}px;border-radius:34px;background:#fff;justify-content:start;'
                         f'grid-auto-flow:column;gap:32px;padding:0 32px;white-space:nowrap;font-size:{fit(item, 700, 80, 38)}px;box-shadow:0 12px 0 rgba(28,27,34,.12)">'
                         f'<span class="ck" style="display:grid;place-items:center;width:84px;height:84px;border-radius:50%;background:{(ONE, TWO, THREE)[n % 3]};color:#fff">{icons.svg("check", 54, 3.4)}</span>{esc(item)}</div>')
                p.come(f"i{n}", f"x: {(-1100, 1100)[n % 2]}, rotation: {(-5, 5)[n % 2]}", 'x: 0, rotation: 0, duration: .45, ease: "back.out(1.2)"', max(a + .05, said - .08))
                p.come(f"i{n} .ck", "scale: 0", 'scale: 1, duration: .3, ease: "back.out(2.4)"', max(a + .3, said + .16))
        elif kind == "number":
            word = next((w for w in ln.words if re.search(r"\d", w.text)), ln.key)
            p.hit = max(a + .35, min(word.start, b - .6))
            act_number(p, ln.stat)
        elif kind in PLAIN:
            word = next((w for w in ln.words if clean(w.text).lower() in ABOUT.get(kind, ())), ln.key)
            p.hit = max(a + .35, min(word.start, b - .6))
            PLAIN[kind](p)
        elif kind != "words":
            word = next((w for w, name in pictures(ln, 9) if name == kind), ln.key)
            p.hit = max(a + .35, min(word.start, b - .6))
            if kind in ("banknote", "wallet") and any(clean(w.text).lower() in LOSING and not any(denies(ln.words, x) for x in range(clause(ln.words, n)[0], n)) for n, w in enumerate(ln.words)):
                act_loss(p)
            elif kind in ACTS:
                ACTS[kind](p)
            else:
                NAMED.get(kind, act_prop)(p, kind)
        svg = f'<svg class="play" viewBox="0 0 1080 900">{"".join(p.parts)}</svg>' if p.parts else ""
        staged = nxt is not None and nxt.layout not in ("broll",)
        end = min(b + (0.45 if staged else 0), st.total)
        i = st.clip("over", f'ts {("", "b", "c")[ln.n % 3]}', a, end, f'<div class="layer" id="{p.id}">{html}{svg}</div>')
        if p.parts:
            st.drift(f"#{p.id} .play", 'scale: 1, transformOrigin: "50% 83%"', 'scale: 1.045, transformOrigin: "50% 83%"', a, b)
        if kind == "words" and st.edit.caption != "style":  # another caption look runs below, so the stage shows the strong words
            self.words(st, ln, [Said(-9 - k, w, a, b) for k, w in enumerate(title(st, ln)[0].split())], b, "")
        if a > 0.25 and prev is not None:
            if prev.layout == "face":  # the stage comes down as the speaker makes room
                st.enter(f"#{i}", "y: -900", 'y: 0, duration: .45, ease: "power3.inOut"', a)
            elif prev.layout != "broll":  # the next backdrop slides across the one before
                st.enter(f"#{i}", 'clipPath: "inset(0px 0px 0px 1080px)"', 'clipPath: "inset(0px 0px 0px 0px)", duration: .38, ease: "power3.inOut"', a)
            st.sound("whoosh", a)
        if nxt is not None and nxt.layout == "face":
            st.tw(f'tl.to("#{i}", {{y: -900, duration: .45, ease: "power3.inOut"}}, {b:.3f});')

    def words(self, st: Stage, ln: L, words: list[Said], end: float, cls: str = "cap-row row ") -> None:
        """Nothing to draw: the words are the objects. They jump up on the stage as they are said."""
        rows: list[list[Said]] = []
        for w in words:  # small words share a row, a strong one gets its own
            if rows and not strong(w.text) and not strong(rows[-1][-1].text):
                rows[-1].append(w)
            else:
                rows.append([w])
        if len(rows) == 1 and len(words) > 1 and sum(len(w.text) for w in words) > 8:
            rows = [words[:(len(words) + 1) // 2], words[(len(words) + 1) // 2:]]
        tall = 1 if ln.text.isascii() else 1.3  # Hindi vowel signs reach above and below the letters
        most = min(260, int(560 / tall) // max(1, sum(1 if strong(r[-1].text) else .5 for r in rows)))
        html, loud = "", stress(words, ln) if words[0].i >= 0 else words[-1].i
        least = min([fit(clean(w.text), 960, most, 50, .68) for w in words if strong(w.text)], default=most)  # a small word is never bigger than a strong one
        for n, row in enumerate(rows):
            text = clean(" ".join(w.text for w in row))
            big = any(strong(w.text) for w in row) or not any(strong(w.text) for w in words)
            html += f'<div class="r{n} {"hot" if any(w.i == loud for w in row) else ""}" style="font-size:{fit(text, 960, int(most if big else max(84, min(most * .56, least * .8))), 24, .68)}px;line-height:{tall}">{esc(text)}</div>'
        # the words belong to the stage: they come and go with it, so they never print over another scene
        own = words[0].i < 0
        first, last = own or words[0].i <= ln.words[0].i, own or words[-1].i >= ln.words[-1].i
        prev, nxt = beside(st, ln, -1), beside(st, ln, 1)
        goes = "" if not last or nxt is None or nxt.layout == "broll" else "up" if nxt.layout == "face" else "wipe"
        end = min(st.total, ln.end + (.45 if goes else 0)) if last else next((w.start for w in ln.words if w.i > words[-1].i), end)
        i = st.clip("over", f"{cls or 'row '}tsw", words[0].start, end, html)
        if first and ln.start > .25 and prev is not None and prev.layout != "broll":
            st.enter(f"#{i}", *(("y: -900", 'y: 0, duration: .45, ease: "power3.inOut"') if prev.layout == "face" else
                                ('clipPath: "inset(0px 0px 0px 1080px)"', 'clipPath: "inset(0px 0px 0px 0px)", duration: .38, ease: "power3.inOut"')), ln.start)
        if goes == "up":
            st.tw(f'tl.to("#{i}", {{y: -900, duration: .45, ease: "power3.inOut"}}, {ln.end:.3f});')
        elif goes:
            st.tw(f'tl.fromTo("#{i}", {{clipPath: "inset(0px 0px 0px 0px)"}}, {{clipPath: "inset(0px 1080px 0px 0px)", duration: .38, ease: "power3.inOut", immediateRender: false}}, {ln.end:.3f});')
        for n, row in enumerate(rows):
            st.enter(f"#{i} .r{n}", f"y: {(-90, 90)[n % 2]}, scale: .5, opacity: 0, rotation: {(-9, 7, -5)[n % 3]}", 'y: 0, scale: 1, opacity: 1, rotation: 0, duration: .32, ease: "back.out(1.8)"', max(row[0].start - .06, words[0].start))

    def shot(self, st: Stage, ln: L) -> Shot:
        prev = beside(st, ln, -1)
        if ln.layout == "face":
            sh = self.face_shot(st, ln)
            sh.move = 0.45 if prev is not None and prev.layout not in ("face", "broll") else 0
            return sh
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        self.scene(st, ln)
        rect = (0, self.SEAM, W, H - self.SEAM)
        return Shot(cam=st.put(540, 1370, (390, 440)[ln.n % 2], rect), rect=rect, cap_y=self.SEAM - 60, move=0.45 if prev is not None and prev.layout == "face" else 0)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if self.kind(st, ln) == "words":
            return self.words(st, ln, words, end)
        loud = stress(words, ln)
        size, lines = typeset(" ".join(w.text for w in words), 820, 74, 50)
        text, y = rowed(words, lines, lambda w: f'<span class="{"hot" if w.i == loud else ""}">{esc(w.text)}</span>'), y - (len(lines) - 1) * size
        at = settle(st, ln, words[0].start, end)
        i = st.clip("over", "cap-row row tsc", at, end, f'<div class="in" style="font-size:{size}px">{text}</div>', f"top:{y:.0f}px")
        st.enter(f"#{i} .in", "scale: .86, y: 14", 'scale: 1, y: 0, duration: .16, ease: "back.out(2)"', at)


# ---------------------------------------------------------------- Paper Cut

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


# Vision's mask has soft ghosts of whatever stands near the speaker; scissors leave a hard edge
SCISSORS = '<svg width="0" height="0" style="position:absolute"><filter id="{id}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feComponentTransfer><feFuncA type="linear" slope="{slope}" intercept="{cut}"/></feComponentTransfer></filter></svg>'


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
      #cut .fit video { filter: url(#scissors) grayscale(1) contrast(1.22) brightness(1.06); }
      #cut .fit { filter: drop-shadow(9px 0 0 #fff) drop-shadow(-9px 0 0 #fff) drop-shadow(0 -9px 0 #fff) drop-shadow(12px 14px 0 rgba(0,0,0,.25)); }
      .pc { inset: auto; } .pc > .in { position: relative; width: 100%; height: 100%; display: grid; place-items: center; }
      .pc .ico, .pc b { position: relative; z-index: 1; } .pc b { font-family: 'Rockwell Extra Bold', 'Rockwell Bold', 'Kohinoor Devanagari Bold', serif; line-height: 1.1; letter-spacing: -.02em; white-space: nowrap; }
      .pc-print { position: absolute; inset: 0; background: #fdfbf4; box-shadow: 8px 12px 0 rgba(0,0,0,.28); padding: 20px 20px 62px; } .pc-print > div { position: relative; width: 100%; height: 100%; overflow: hidden; display: grid; place-items: center; }
      .pc-stamp { position: absolute; inset: 0; filter: drop-shadow(8px 12px 0 rgba(0,0,0,.28)); } .pc-stamp > div { position: absolute; inset: 0; background: #fdfbf4; padding: 26px; -webkit-mask: linear-gradient(#000 0 0) center/calc(100% - 24px) calc(100% - 24px) no-repeat, radial-gradient(circle 10px, transparent 94%, #000) 0 0/30px 30px; }
      .pc-stamp > div > div { width: 100%; height: 100%; display: grid; place-items: center; }
      .pc-tape { position: absolute; left: 50%; top: -26px; width: 130px; height: 48px; margin-left: -65px; background: rgba(255,226,140,.82); transform: rotate(-4deg); z-index: 2; }
      .pc-lines { position: absolute; inset: 60px 0 0; background: linear-gradient(90deg, transparent 150px, rgba(232,65,44,.5) 150px 154px, transparent 154px), repeating-linear-gradient(transparent 0 66px, rgba(47,111,143,.3) 66px 69px); }
      .pcc { font-family: 'American Typewriter Bold', 'Kohinoor Devanagari Bold', serif; font-size: 72px; line-height: 1.1; gap: 10px 12px; }
      .pcc span { background: #fdfbf4; color: #161412; padding: 8px 20px 12px; box-shadow: 5px 7px 0 rgba(0,0,0,.3); }
      .pcc .hot { background: var(--second); }"""

    def backdrop(self, st: Stage) -> str:
        soft = "<style>#cut .fit video { filter: url(#scissors) grayscale(1) contrast(1.12) brightness(.8); }</style>" if st.seated else ""  # bright 3D skin would print white
        return (soft + SCISSORS.format(id="scissors", slope=3.4, cut=-1.9) + '<div class="grain"></div><div class="pc-dots" style="left:-60px;top:80px;width:520px;height:620px"></div>'
                '<div class="pc-dots" style="right:-80px;top:900px;width:480px;height:700px"></div>')

    def piece(self, st: Stage, layer: str, box: tuple, inner: str, fill: str, at: float, end: float, turn: float, seed: int, come: str = "drop") -> None:
        x, y, w, h = box
        i = st.clip(layer, "pc", at, end, f'<div class="in" style="transform:rotate({turn}deg)">{scrap(seed, w, h, fill) if fill else ""}{inner}</div>',
                    f"left:{x}px;top:{y}px;width:{w}px;height:{h}px")
        # stop-motion: paper is put down by hand in a few frames, then twitches. It never fades and never glides
        start = {"drop": f"y: -120, rotation: {turn * 3:.0f}, scale: 1.45", "left": f"x: {-x - w - 60}, rotation: -16", "right": f"x: {W - x + 60}, rotation: 16", "up": f"y: {H - y}, rotation: {turn * 3:.0f}", "": ""}[come]
        if come:
            st.enter(f"#{i}", start, f'x: 0, y: 0, rotation: 0, scale: 1, duration: {.42 if come == "up" else .3}, ease: "steps({5 if come == "up" else 4})"', at)
        rnd = random.Random(seed)
        beats = max(1, int((end - at - .4) / .5))
        st.tw(f'tl.to("#{i} .in", {{keyframes: [{", ".join(f"{{rotation: {turn + rnd.uniform(-.8, .8):.2f}, duration: .5, ease: {chr(39)}steps(1){chr(39)}}}" for _ in range(beats))}]}}, {at + .4:.3f});')
        if come and layer != "under" and end < st.total and end - at > .6:  # and it is picked up again in two frames
            st.tw(f'tl.to("#{i}", {{y: -70, rotation: {turn * 2:.0f}, scale: 1.12, opacity: 0, duration: .12, ease: "steps(2)"}}, {end - .125:.3f});')
        if come:
            st.sound("pop", at)

    @staticmethod
    def doodle(n: int) -> str:
        """What somebody drew in the notebook while listening."""
        star = "M0 -62 L18 -18 L64 -16 L28 14 L42 60 L0 34 L-42 60 L-28 14 L-64 -16 L-18 -18z"
        curl = "M-90 30 c30 -90 80 -80 70 -20 s-60 40 -40 -20 s90 -70 100 -10 s-60 50 -40 -10 s80 -60 110 10"
        arrow = "M-110 40 C-60 -60 30 -60 90 0 M90 0 l-52 -8 M90 0 l-12 -50"
        house = "M-60 60 V-10 L0 -62 L60 -10 V60z M-16 60 V18 H16 V60"
        some = [(star, "var(--accent)"), (curl, "var(--third)"), (house, "#161412"), (arrow, "var(--accent)")]
        marks = "".join(f'<path d="{d}" transform="translate({330 + k * 270} {190 + k % 2 * 46}) rotate({(-9, 7, -4)[k]}) scale(1.25)" fill="none" stroke="{c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>'
                        for k, (d, c) in enumerate((some[n % 4:] + some[:n % 4])[:3]))
        return f'<svg width="1180" height="420" viewBox="0 0 1180 420" style="position:absolute;left:0;top:0">{marks}</svg>'

    def headline(self, st: Stage, ln: L) -> tuple[str, float]:
        return (ln.stat, ln.key.start) if ln.stat else title(st, ln)

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            self.piece(st, "over", (90, 230, 900, 1060), f'<div class="pc-print"><div>{st.picture(ln.image, ln.start, ln.end)}</div></div><div class="pc-tape"></div>', "", ln.start, ln.end, -1.5, ln.n * 9, "up")
            return Shot(cam=None, cap_y=1360)
        k = ln.n % 3
        cut = st.stand((540, 490, 590)[k], 1010, whole(st, (400, 470, 430)[k])) if st.has_cut else None
        rect = (90, 640, 900, 1060)
        spot = cut or st.put(540, 1060, 380, rect)
        fills, ink = ["var(--accent)", "var(--third)", "var(--second)"], ["#fff", "#fff", "#161412"]
        nxt = beside(st, ln, 1)
        top = max(150, int(spot.crown) - 130) if cut else 590
        # one big colour sheet behind the head; the next page lands on top of it, so the pile grows
        self.piece(st, "under", (110, top, 860, 1000 if cut else 1130), "", fills[k], ln.start, min(st.total, ln.end + (.5 if nxt else 0)), (-4, 3, -2)[k], ln.n * 11 + 1, ("up", "left", "right")[k])
        low = hem(st, cut)
        if low:  # tucked into a paper pocket, so the figure never ends in mid-air
            self.piece(st, "over", (-50, max(low, int(cut.chin) + 90), 1180, H - low + 60), f'<div class="pc-lines"></div>{self.doodle(ln.n)}', "#fbf8f0", ln.start, ln.end, (-1, .8, -.6)[k], ln.n * 11 + 9, "")
        if ln.layout != "face":
            free = top - 20
            if ln.image:
                self.piece(st, "mid" if cut else "over", (150, 170, 780, max(420, free - 60)), f'<div class="pc-print"><div>{st.picture(ln.image, ln.start, ln.end)}</div></div><div class="pc-tape"></div>', "", ln.start + (.1 if ln.n else 0), ln.end,
                           (-3, 2.5, 3)[k], ln.n * 11 + 3)
                return Shot(cam=None if cut else spot, cut=cut, rect=rect, radius=10)
            text, at = self.headline(st, ln)
            size, lines = typeset(text, 830, 176, 84, .7, 2, max(150, spot.crown - 250))
            wide = int(min(980, max(360, max(map(ems, lines)) * size * .7 + 130)))
            self.piece(st, "over", ((W - wide) // 2 + (0, -30, 24)[k] * (wide < 900), 165, wide, int(size * 1.1 * len(lines)) + 76), f'<b style="font-size:{size}px;text-align:center">{"<br>".join(map(esc, lines))}</b>', "#fbf8f0",
                       ln.start + min(.5, max(.2, at - ln.start - .1)) if ln.n else 0, ln.end, (-2, 2, -1.4)[k], ln.n * 11 + 3)
            # what is named lands beside the head: a taped print, then a stamp. Behind the speaker, so it never covers a face
            left, right = spot.cx - spot.fh * .56 - 270, spot.cx + spot.fh * .56
            sides = [("left", max(24, left)), ("right", min(W - 294, right))]
            for n, (word, name) in enumerate(pictures(ln)):
                come, x = sides[(n + k) % 2]
                c = (k + n + 1) % 3
                art = f'<div style="background:{fills[c]};color:{ink[c]}">{icons.svg(name, 140, 2)}</div>'
                inner = f'<div class="pc-print">{art}</div><div class="pc-tape"></div>' if (n + ln.n) % 2 == 0 else f'<div class="pc-stamp"><div>{art}</div></div>'
                self.piece(st, "mid" if cut else "over", (int(x), int(max(400, spot.crown - 40 + n * 70)) if cut else 400, 270, 300), inner, "",
                           max(ln.start + (.35 if ln.n else .4 + n * .3), word.start - .08), ln.end, (-8, 7)[come == "right"], ln.n * 11 + 5 + n * 2, come)
        else:  # the speaker alone still gets one picture pinned above, on a scrap of another colour
            name = next((n for _, n in pictures(ln)), "")
            art = icons.svg(name, 150, 2) if name else f'<svg width="190" height="150" viewBox="-130 -90 260 180" fill="none" stroke="currentColor" stroke-width="15" stroke-linecap="round" stroke-linejoin="round"><path d="{("M-100 30 C-60 -70 20 -70 80 -10 M80 -10 l-58 -4 M80 -10 l-8 -58", "M-100 20 q25 -70 50 0 t50 0 t50 0 t50 0", "M0 -75 V75 M-65 -38 L65 38 M-65 38 L65 -38")[k]}"/></svg>'
            x, c, at = (690, 130, 640)[k], (k + 1) % 3, ln.start + (.18 if ln.n else 0)
            self.piece(st, "under", (x - 110, 205, 490, 200), "", fills[(k + 2) % 3], ln.start, ln.end, (5, -4, 3)[k], ln.n * 11 + 3, "drop")
            self.piece(st, "mid" if cut else "over", (x, 160, 270, 310), f'<div class="pc-print"><div style="background:{fills[c]};color:{ink[c]}">{art}</div></div><div class="pc-tape"></div>', "", at, ln.end, (6, -7, -5)[k], ln.n * 11 + 5, ("right", "left", "right")[k])
        return Shot(cam=None if cut else spot, cut=cut, rect=rect, radius=10)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if ln.layout not in ("face", "broll") and not ln.image and said_as(words, self.headline(st, ln)[0]):
            return  # the headline is saying exactly this
        loud = stress(words, ln)
        size = min(fit(" ".join(w.text for w in words), 860, 72, 54, .72), typeset(max((w.text for w in words), key=ems), 840, 72, 1, .68)[0])
        st.clip("over", "cap-row row pcc", words[0].start, end, "".join(
            f'<span id="c{w.i}" class="{"hot" if w.i == loud else ""}">{esc(w.text)}</span>' for w in words), f"top:{y:.0f}px;font-size:{size}px")
        for n, w in enumerate(words):
            st.tw(f'gsap.set("#c{w.i}", {{rotation: {(-2.5, 1.8, -1.2, 2.4)[(n + w.i) % 4]}}});')
            st.enter(f"#c{w.i}", "opacity: 0, y: 26", 'opacity: 1, y: 0, duration: .1, ease: "steps(2)"', max(words[0].start, w.start - .05))


# ---------------------------------------------------------------- Live Checklist

NEXT = frozenset("then next finally lastly last also phir fir फिर अंत आखिर".split())
COUNT = {2: ("two", "2", "do", "दो"), 3: ("three", "3", "teen", bare("तीन")), 4: ("four", "4", "char", "chaar", bare("चार")), 5: ("five", "5", "paanch", bare("पांच")), 6: ("six", "6"), 7: ("seven", "7")}


OPEN = WEAK | STOP | frozenset("another every each this that these those ya या और in on at with for from to of".split())  # a row never ends on one of these


def lead(words: list[Said]) -> int:
    """How many of these words only count a point off: 1 for "First," or "Then", 2 for "And then" or "Uske baad", 0 for none."""
    said = [clean(w.text).lower() for w in words[:3]]
    if len(said) > 2 and (said[0] in ("and", "aur", "और") and (said[1] in NEXT or bare(said[1]) in ORDINAL) or " ".join(said[:2]) in ("uske baad", "iske baad", "उसके बाद", "इसके बाद", "after that", "अंत में")):
        return 2
    return int(len(said) > 1 and (said[0] in NEXT or bare(said[0]) in ORDINAL))


def begins(words: list[Said]) -> int:
    """Where the point itself starts: "First," is behind it, and so are "Unfortunately," and "Wow!"."""
    n = lead(words)
    while len(words) - n > 2 and STOPS.search(words[n].text):
        n += 1
    return n


class LiveChecklist(Look):
    id = "live-checklist"
    needs_cut = True
    fonts = ("Avenir Next Heavy", "Avenir Next Demi Bold")
    colors = {"bg": "#101a3a", "ink": "#ffffff", "accent": "#ff6a55"}
    caption_words = 3
    ROWS = 5
    TOP, ROOM = 226, 550  # the list's own part of the frame
    css = """
      #root { background: radial-gradient(90% 60% at 50% 0, #22347a, #101a3a 70%); }
      .lc { inset: auto; left: 60px; width: 960px; }
      .lc .in { position: absolute; inset: 0; border-radius: 34px; background: rgba(255,255,255,.09); display: flex; align-items: center; gap: 28px; padding: 0 30px; overflow: hidden;
                font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.02em; }
      .lc .fill { position: absolute; inset: 0; background: var(--accent); transform-origin: 0 50%; }
      .lc .dot { position: relative; flex: none; display: grid; place-items: center; width: 82px; height: 82px; border-radius: 26px; background: rgba(255,255,255,.16); font-size: 44px; }
      .lc .txt { position: relative; line-height: 1.1; white-space: nowrap; } .lc .tick { position: absolute; inset: 0; display: grid; place-items: center; background: #fff; color: var(--accent); border-radius: 26px; }
      .lc-bar { inset: auto; left: 60px; top: 164px; width: 960px; height: 22px; display: flex; gap: 12px; }
      .lc-bar div { flex: 1; border-radius: 11px; background: rgba(255,255,255,.14); overflow: hidden; } .lc-bar i { display: block; height: 100%; border-radius: 11px; background: var(--accent); transform-origin: 0 50%; }
      .lcc { font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; line-height: 1.05; color: #fff; letter-spacing: -.02em; gap: 4px 0; text-shadow: 0 4px 26px rgba(0,0,0,.8), 0 0 5px rgba(0,0,0,.6); }
      .lcc span { padding: 2px 11px 4px; border-radius: 18px; }
      .lcc.on { left: 50%; width: max-content; max-width: 920px; translate: -50% 0; background: rgba(10,16,38,.86); border-radius: 34px; padding: 16px 26px 20px; text-shadow: none; }"""

    def points(self, st: Stage) -> list[list[Said]]:
        """The points, each the words of its sentence. Counted ones (first, then, finally...) win wherever they are said;
        without them, every sentence on a line the plan put on a card or a picture."""
        said: list[list[Said]] = []
        for x in st.lines:
            for n, w in enumerate(x.words):
                if not said or re.search(r"[.!?।…]", said[-1][-1].text) or n == 0 and lead(x.words):
                    said.append([])
                said[-1].append(w)
        counted = [p for p in said if lead(p)]
        numbers = [p for p in counted if bare(p[lead(p) - 1].text) in ORDINAL]
        if len(counted) > 1:
            told = {bare(w.text) for p in said[:said.index(counted[0])] for w in p}
            return numbers if len(numbers) > 1 and told & set(COUNT.get(len(numbers), ())) else counted  # "Three things": the "then" after the third is not a fourth
        shown = {w.i for x in st.lines if x.layout != "face" for w in x.words}
        for some in ([p for p in said if len(p) > 1 and p[0].i in shown], [p for p in said if len(p) > 1]):
            if len(some) > 1:
                return some
        return []  # one point is not a list

    def rows(self, st: Stage, ln: L) -> tuple[list[list[Said]], int, int, str]:
        """(the points, the first and last one begun by the end of this line, now | wait | hold | end). The list waits from the first frame,
        holds while a point goes on over more lines, and celebrates on the first line after the last point is spoken."""
        rows, mine = self.points(st), {w.i for w in ln.words}
        here = [n for n, p in enumerate(rows) if p[0].i in mine]
        if not rows or here:
            return (rows, here[0], here[-1], "now") if here else ([], -1, -1, "")
        at = sum(p[0].i < ln.words[0].i for p in rows) - 1
        if at < 0:
            return rows, -1, -1, "wait"
        if at < len(rows) - 1 or mine & {w.i for w in rows[-1]}:
            return rows, at, at, "hold"
        prev = beside(st, ln, -1)
        ended = prev is not None and {w.i for w in prev.words} & {w.i for w in rows[-1]}
        return (rows, at, at, "end") if ended else ([], -1, -1, "")

    def point(self, st: Stage, words: list[Said], most: int) -> str:
        """The point in the speaker's words, from its first word on: as much of the clause as fits on its row."""
        row = next(x for x in st.lines if any(w.i == words[0].i for w in x.words))
        if row.line.card is not None and row.phrase != look_card(st.edit.words, row.line).headline and row.words[0].i == words[0].i:
            return upper(clean(row.phrase))
        said, out = words[begins(words):], []
        whole_clause = " ".join(w.text for w in said[:clause(said, 0)[1]])
        most += 8 * (len(whole_clause) <= most + 8)  # one word over is better than a sentence without its end
        for w in said:
            if out and len(" ".join([*out, w.text])) > most:
                for n in range(len(out) - 1, 1, -1):  # cut at the last "and", not in the middle of what follows it
                    if clean(out[n]).lower() in BUT:
                        del out[n:]
                        break
                break
            out.append(w.text)
            if STOPS.search(w.text) and len(out) > 1:
                break
        while len(out) > 1 and ({bare(out[-1]), clean(out[-1]).lower()} & (OPEN | DANGLING)) and len(out) < len(said) and not STOPS.search(out[-1]):
            out.pop()
        if any(denies(said, n) for n in range(len(out), clause(said, len(out) - 1)[1])):  # what was cut off turns it around
            return upper(title(st, row)[0])
        return upper(clean(" ".join(out)))

    def most(self, rows: list) -> int:
        """How many letters a row has room for: two rows of type, or one in a long list."""
        return 42 if len(rows) < 5 else 36

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        rows, lo, at, state = self.rows(st, ln)
        now = state == "now"
        if not rows:
            return self.face_shot(st, ln)
        first = max(0, min((lo + at) // 2 - 2, len(rows) - self.ROWS))  # a long list scrolls; the point being made stays in the middle
        page = rows[first:first + self.ROWS]
        before = max(0, min(lo - 3, len(rows) - self.ROWS))
        prev = beside(st, ln, -1)
        fresh = prev is None or prev.layout == "broll" or not self.rows(st, prev)[0]  # the list was not on screen until this line
        step = min(236 if len(page) < 3 else 182, self.ROOM // len(page))  # two points share the room of three
        tall = step - 18
        two = tall >= 90  # room for two rows of type
        points = [typeset(self.point(st, r, self.most(rows)), 730, 78 if len(page) < 3 else 60, 66 if len(page) < 3 else 50 if two else 30, .6, 2 if two else 1, tall - 12) for r in rows]
        sizes = [size for size, _ in points]
        # each point fills as its own first word is said, two in one line one after the other
        said = {n: max(ln.start + .1, min(rows[n][begins(rows[n])].start + .1, ln.end - .5)) if ln.n or n > lo else 0.3 for n in range(lo, at + 1)} if now else {}
        bar = st.clip("over", "lc-bar", ln.start, ln.end, "".join(f'<div><i class="p{n}" style="{"" if n <= at else "opacity:0"}"></i></div>' for n in range(len(rows))))
        for n, when in said.items():
            st.enter(f"#{bar} .p{n}", "scaleX: 0", 'scaleX: 1, duration: .45, ease: "power3.out"', when)
        for n, row in enumerate(page):
            here = first + n
            done, on = here <= at and here not in said, here in said
            text = "<br>".join(map(esc, points[here][1]))
            i = st.clip("under", "lc", ln.start, ln.end,
                        f'<div class="in" style="font-size:{sizes[here]}px"><div class="fill" style="{"" if on or done else "display:none"};{"opacity:.34" if done and now else ""}"></div>'
                        f'<div class="dot">{here + 1}{f"""<div class="tick">{icons.svg("check", 56, 3.6)}</div>""" if done or on else ""}</div>'
                        f'<div class="txt" style="{"" if done or on else "filter:blur(13px);opacity:.55"}">{text}</div></div>', f"top:{self.TOP + n * step}px;height:{tall}px")
            if fresh:
                if ln.n:
                    st.enter(f"#{i}", "x: 1000", 'x: 0, duration: .5, ease: "power3.out"', ln.start + .02 + n * .08)
                elif state == "wait":  # the opening frame has the whole list; the rows then jump in turn, asking to be read
                    st.enter(f"#{i} .in", 'scale: 1, backgroundColor: "rgba(255,255,255,.09)"', 'scale: 1.045, backgroundColor: "rgba(255,255,255,.26)", duration: .2, yoyo: true, repeat: 1, ease: "power2.out"', .3 + n * .16)
            elif first != before and now:
                st.enter(f"#{i}", f"y: {step}", 'y: 0, duration: .35, ease: "power3.inOut"', ln.start)
            if on:
                st.enter(f"#{i} .fill", "scaleX: 0", 'scaleX: 1, duration: .38, ease: "power3.out"', said[here])
                st.enter(f"#{i} .tick", "scale: 0", 'scale: 1, duration: .34, ease: "back.out(2.4)"', said[here] + .22)
                st.enter(f"#{i} .txt", 'filter: "blur(13px)", opacity: .55', 'filter: "blur(0px)", opacity: 1, duration: .24', said[here])
                st.enter(f"#{i} .in", "scale: 1", 'scale: 1.035, duration: .16, yoyo: true, repeat: 1, ease: "power2.out"', said[here] + .1)
                st.sound("pop", said[here])
                if here < at:  # the next point in the same line takes over
                    st.tw(f'tl.to("#{i} .fill", {{opacity: .34, duration: .35}}, {said[here + 1]:.3f});')
            elif done and now and here == lo - 1:
                st.enter(f"#{i} .fill", "opacity: 1", "opacity: .34, duration: .35", ln.start)
            elif state == "end":  # the end: every tick jumps once, top to bottom
                st.enter(f"#{i} .in", "scale: 1", 'scale: 1.04, duration: .15, yoyo: true, repeat: 1, ease: "power2.out"', ln.start + .1 + n * .09)
        rect = (60, 1040, 960, 800) if st.has_cut else (60, 880, 960, 960)
        fh = (400, 440)[ln.n % 2]
        cam = st.put(540, 1290, fh, rect)
        if cam.crown < 870 or cam.chin > 1540:  # a big head: all of the hair if it fits, but the chin always
            cam = st.put(540, min(1540 - cam.fh * .6, max(cam.cy, 870 + cam.fh * .86)), fh, rect)
        cut = cam if st.has_cut else None  # the same framing twice: the cut-out lets the head break out of the card
        return Shot(cam=cam, cut=cut, rect=rect, radius=56, cut_rect=(60, 765, 960, 1075), cap_y=cam.chin + 24, zoom=False)

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        rows, lo, at, state = self.rows(st, ln)  # beside the list the captions step back
        if state == "now" and rows and ln.layout != "broll" and any(said_as(words, self.point(st, p, self.most(rows))) for p in rows[lo:at + 1]):
            return  # the row that is filling says exactly this
        size = min(fit(" ".join(w.text for w in words), 860, 70 if rows else 88, 50), typeset(max((w.text for w in words), key=ems), 840, 88, 1)[0])
        loud = stress(words, ln)
        i = st.clip("over", f"cap-row row lcc{' on' if ln.layout == 'broll' else ''}", words[0].start, end, "".join(f'<span id="c{w.i}">{esc(w.text)}</span>' for w in words), f"top:{y:.0f}px;font-size:{size}px")
        st.enter(f"#{i}", "y: 24, opacity: 0", 'y: 0, opacity: 1, duration: .13, ease: "power2.out"', words[0].start)
        for w in words:
            if w.i == loud:
                st.tw(f'tl.set("#c{w.i}", {{backgroundColor: "{st.accent}", textShadow: "none"}}, {w.start:.3f});')


# ---------------------------------------------------------------- Glass Cards

class GlassCards(Look):
    id = "glass-cards"
    needs_cut = True
    fonts = ("Avenir Next Demi Bold", "Avenir Next Heavy", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#05070c", "ink": "#ffffff", "accent": "#4de1ff"}
    caption_words = 4
    RIBBON = "M-300 520 C 60 60 340 760 640 380 S 1080 60 1340 420 S 1700 700 1900 300"
    css = """
      #cut .fit video { filter: url(#clean) var(--grade); }
      .gl-dim { background: radial-gradient(76% 44% at 50% 26%, color-mix(in srgb, var(--accent) 36%, transparent), transparent), linear-gradient(180deg, rgba(3,5,12,.55), rgba(3,5,12,.25)); }
      .gl-rib { position: absolute; left: 0; top: 420px; width: 1900px; height: 800px; overflow: visible; filter: drop-shadow(0 0 24px var(--accent)); }
      .gl { inset: auto; } .gl > .in { position: relative; width: 100%; height: 100%; border-radius: 52px; background: linear-gradient(150deg, rgba(255,255,255,.32), rgba(255,255,255,.09) 45%, rgba(255,255,255,.16));
            border: 2px solid rgba(255,255,255,.5); backdrop-filter: blur(26px); box-shadow: 0 40px 90px rgba(0,0,0,.45), inset 0 2px 0 rgba(255,255,255,.55); color: #fff; overflow: hidden;
            font-family: 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.03em; line-height: 1.04; }
      .gl.ghost > .in { background: linear-gradient(150deg, rgba(255,255,255,.16), rgba(255,255,255,.04)); border-color: rgba(255,255,255,.28); backdrop-filter: none; box-shadow: none; }
      .gl-desk { inset: auto -10px -10px; background: radial-gradient(60% 70% at 50% 0, color-mix(in srgb, var(--accent) 30%, transparent), transparent), linear-gradient(180deg, #1c2c38, #070b14 70%); border-top: 3px solid rgba(255,255,255,.55); }
      .gl .sheen { position: absolute; top: -40%; left: 0; width: 170px; height: 180%; background: linear-gradient(90deg, transparent, rgba(255,255,255,.34), transparent); }
      .gl .tx { position: absolute; left: 48px; right: 48px; top: 40px; display: flex; align-items: center; gap: 36px; white-space: nowrap; text-shadow: 0 4px 30px rgba(0,0,0,.35); }
      .gl .ico { flex: none; filter: drop-shadow(0 0 14px var(--accent)); }
      .gl.bar .tx { top: 0; bottom: 0; }
      .glc { flex-direction: column; align-items: center; gap: 8px; color: #fff; }
      .glc .s { font: 50px/1.15 'Avenir Next Demi Bold', 'Kohinoor Devanagari Bold', sans-serif; background: rgba(8,12,22,.72); border: 2px solid rgba(255,255,255,.3); color: #fff; border-radius: 99px; padding: 12px 34px 14px; white-space: nowrap; }
      .glc .s em { font-style: normal; color: var(--accent); }
      .glc .m { font: 92px/1.06 'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif; letter-spacing: -.03em; text-shadow: 0 4px 34px rgba(0,0,0,.85), 0 0 6px rgba(0,0,0,.4); }"""

    def backdrop(self, st: Stage) -> str:
        return SCISSORS.format(id="clean", slope=2.2, cut=-1.0)

    def headline(self, st: Stage, ln: L) -> tuple[str, float]:
        return (ln.stat, ln.key.start) if ln.stat else title(st, ln)

    def card(self, st: Stage, layer: str, box: tuple, inner: str, at: float, end: float, turn: str, cls: str = "") -> str:
        x, y, w, h = box
        i = st.clip(layer, f"gl {cls}", at, end, f'<div class="in" style="transform:perspective(1400px) {turn}">{inner}{"" if cls == "ghost" else """<div class="sheen"></div>"""}</div>', f"left:{x}px;top:{y}px;width:{w}px;height:{h}px")
        st.enter(f"#{i}", "y: 150, opacity: 0, scale: .82", 'y: 0, opacity: 1, scale: 1, duration: .6, ease: "power3.out"', at)
        st.drift(f"#{i} .in", "y: 12", "y: -16", at, end)
        if end < st.total:
            st.tw(f'tl.to("#{i}", {{opacity: 0, y: -40, duration: .12, ease: "power1.in"}}, {end - .125:.3f});')
        if cls != "ghost":  # light runs over the glass once
            st.tw(f'gsap.set("#{i} .sheen", {{x: -260, rotation: 18}});')
            st.tw(f'tl.fromTo("#{i} .sheen", {{x: -260}}, {{x: {w + 200}, duration: 1.1, ease: "power2.inOut", immediateRender: false}}, {at + .35:.3f});')
            st.sound("pop", at)
        return i

    def shot(self, st: Stage, ln: L) -> Shot:
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        k = ln.n % 2
        shown = ln.layout != "face"
        cut = st.stand(540, 1030 if shown or st.seated else 900, whole(st, (430, 460)[k] if shown else 540)) if st.has_cut else None
        back = st.put(540, 780, 560) if cut else st.put(540, 1080, 400)
        spot = cut or back
        rib = st.clip("mid", "gl-dim", ln.start, ln.end,
                      f'<svg class="gl-rib" viewBox="0 0 1900 800" fill="none" stroke="var(--accent)" stroke-width="22" stroke-linecap="round" opacity=".9">'
                      f'<path d="{self.RIBBON}"/><path stroke="#fff" stroke-width="6" opacity=".9" d="{self.RIBBON}"/></svg>' if cut else "",
                      "" if cut else "-webkit-mask-image:linear-gradient(#000 16%, transparent 38%)")  # with no cut-out nothing can pass behind the head, so face and chest stay clear
        # one ribbon of light passes through the whole video, so cuts do not make it jump
        far = lambda t: -40 - 620 * t / max(st.total, 1)  # noqa: E731
        if cut:
            st.drift(f"#{rib} svg", f"x: {far(ln.start):.0f}", f"x: {far(ln.end):.0f}", ln.start, ln.end)
        low = hem(st, cut)
        if low:  # a character who ends at a desk gets one of glass
            st.clip("over", "", ln.start, ln.end, "", f"background:linear-gradient(180deg, transparent {low - 150}px, rgba(7,11,20,.55) {low}px, transparent {low}px)")
            st.clip("over", "gl-desk", ln.start, ln.end, "", f"top:{low}px")
        if not shown:
            return Shot(cam=back, cut=cut, blur=bool(cut))
        at = ln.start + .05 if ln.n else 0
        behind = "mid" if cut else "over"
        free = max(230, int(cut.y + .11 * H * cut.s) - 165) if low else max(300, int(spot.crown) - 165) if cut else 330  # clear glass above the hair
        if len(listed(ln)) >= 2:
            rows = listed(ln)[:3]
            each = (free - 10) // len(rows)
            for n, item in enumerate(rows):
                said = next((w.start for w in ln.words if bare(w.text) == bare(item.split()[0])), at + n * .3)
                self.card(st, behind, (110 + n % 2 * 30, 165 + n * each, 830, each - 20), f'<div class="tx" style="font-size:{typeset(item, 700, min(84, each - 60), 1)[0]}px">{esc(item)}</div>', max(at, said - .1) if ln.n or n else 0, ln.end, "rotateX(6deg)", "bar")
            return Shot(cam=back, cut=cut, blur=bool(cut))
        text, said = self.headline(st, ln)
        wide = ln.layout in ("split", "explainer") or free < 300 or max(map(len, text.split()), default=0) > 14
        box = (70, 165, 940, free + (120 if cut else 0)) if wide else ((60, 280)[k], 165, 740, free + (120 if cut else 0))
        turn = "rotateX(9deg)" if wide else f"rotateY({(13, -13)[k]}deg)"
        # an empty pane behind the card gives depth, like the idea before it stepping back
        self.card(st, behind, (box[0] + (60 if wide else (150, -150)[k]), box[1] - 12, box[2] - (120 if wide else 60), box[3] - 60), "", at + (.12 if ln.n else 0), ln.end, turn, "ghost")
        if ln.image:
            self.card(st, behind, box, f'<div style="position:absolute;inset:14px;border-radius:40px;overflow:hidden">{st.picture(ln.image, ln.start, ln.end)}</div>', at, ln.end, turn)
            return Shot(cam=back, cut=cut, blur=bool(cut))
        found = [p for p in pictures(ln, 9) if bare(p[0].text) in map(bare, text.split())][:1]
        aside = bool(found) and wide
        size, lines = typeset(text, box[2] - 120 - (190 if aside else 0), 190, 190, .64, 4, free - 60 - (130 if found and not aside else 0), 1.06)
        mark = icons.svg(found[0][1], 150 if aside else 110, 1.7) if found else ""
        words = "".join(f"<div>{esc(t)}</div>" for t in lines)
        i = self.card(st, behind, box, f'<div class="tx" style="font-size:{size}px;{f"top:0;height:{free - 10}px" if aside or wide or not mark else "flex-direction:column;align-items:flex-start;gap:14px"}">{mark}<div class="ws">{words}</div></div>', at, ln.end, turn)
        if ln.n:  # the glass arrives first, the words light up on it as they are said
            st.enter(f"#{i} .ws", 'opacity: 0, x: 40, filter: "blur(14px)"', 'opacity: 1, x: 0, filter: "blur(0px)", duration: .4, ease: "power3.out"', max(at + .12, min(said - .1, at + .3)))
        if mark and ln.n:
            st.enter(f"#{i} .ico *", 'strokeDasharray: "1 2", strokeDashoffset: 1.12', 'strokeDashoffset: 0, duration: .6, stagger: .07, ease: "power2.inOut"', at + .3)
        return Shot(cam=back, cut=cut, blur=bool(cut))

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if ln.layout not in ("face", "broll") and not ln.image and len(listed(ln)) < 2 and said_as(words, self.headline(st, ln)[0]):
            return  # the card is saying exactly this
        loud = stress(words, ln)
        at = next((n for n, w in enumerate(words) if w.i == loud), None)
        y = min(y, 1440)
        if ln.layout not in ("face",) or at is None:  # the card is the headline: the captions stay one quiet pill
            size, lines = typeset(" ".join(w.text for w in words), 820, 54, 42, .57)
            text = rowed(words, lines, lambda w: f"<em>{esc(w.text)}</em>" if w.i == loud else esc(w.text))
            i = st.clip("over", "cap-row row glc", words[0].start, end, f'<div class="s" style="font-size:{size}px{";border-radius:44px" if len(lines) > 1 else ""}">{text}</div>', f"top:{y:.0f}px")
            st.enter(f"#{i} .s", "opacity: 0, y: 14", 'opacity: 1, y: 0, duration: .18, ease: "power2.out"', words[0].start)
            return
        main = words[at]
        parts = [("s", words[:at]), ("m", [main]), ("s", words[at + 1:])]  # always in the order it is said
        html = "".join(f'<div class="{cls} q{n}" style="font-size:{typeset(clean(main.text), 860, 124, 1, .64)[0] if cls == "m" else typeset(" ".join(w.text for w in part), 820, 46, 1, .57)[0]}px">{esc(" ".join(w.text for w in part) if cls == "s" else clean(main.text))}</div>' for n, (cls, part) in enumerate(parts) if part)
        i = st.clip("over", "cap-row row glc", words[0].start, end, html, f"top:{y - 10:.0f}px")
        for n, (cls, part) in enumerate(parts):
            if part and cls == "s":
                st.enter(f"#{i} .q{n}", "opacity: 0, y: 14", 'opacity: 1, y: 0, duration: .2', part[0].start - .02)
        st.enter(f"#{i} .q1", 'opacity: 0, y: 30, filter: "blur(12px)"', 'opacity: 1, y: 0, filter: "blur(0px)", duration: .26, ease: "power3.out"', main.start - .04)


# ---------------------------------------------------------------- Podcast Film

TURN = frozenset("but instead yet although lekin magar balki लेकिन मगर बल्कि".split())
CLAIM = frozenset("always every everything everyone most best worst only ever deserves deserve matters matter truth secret changed changes entire whole sabse hamesha sirf हमेशा सिर्फ सबसे".split())


class PodcastFilm(Look):
    id = "podcast-film"
    fonts = ("Futura Medium", "Futura Bold", "Baskerville-SemiBoldItalic")
    colors = {"bg": "#1d120b", "ink": "#f7ead2", "accent": "#c4552d"}
    caption_words = 4
    css = """
      #root { background: #1d120b; } .fit video { filter: sepia(.3) saturate(1.16) contrast(1.08) brightness(.98); } .pic { filter: sepia(.25) saturate(1.05) contrast(1.05); }
      .pf-film { background: radial-gradient(84% 64% at 50% 42%, transparent 55%, rgba(12,5,0,.6)), linear-gradient(0deg, rgba(20,8,0,.45), transparent 40%); }
      .pf-grain { inset: -200px; background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='300'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' seed='4'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 .9 0 0 0 0 .75 0 0 0 .9 -.35'/%3E%3C/filter%3E%3Crect width='300' height='300' filter='url(%23n)'/%3E%3C/svg%3E"); opacity: .2; mix-blend-mode: overlay; }
      .pf-leak { inset: -10% -60%; background: radial-gradient(34% 60% at 50% 40%, rgba(255,150,50,.75), rgba(230,70,20,.35) 45%, transparent 72%); mix-blend-mode: screen; }
      .pf-panel { border-radius: 40px; overflow: hidden; background: radial-gradient(120% 90% at 30% 20%, #f0e1c2, #e2cda6); color: #2a170c; }
      .pf-panel .q { position: absolute; left: 64px; right: 64px; top: 0; bottom: 40px; display: flex; flex-wrap: wrap; align-content: center; gap: 0 .24em; font: 100px/1.1 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; letter-spacing: -.02em; }
      .pf-panel .hot { color: var(--accent); }
      .pf-panel .rule { position: absolute; left: 64px; right: 64px; bottom: 52px; height: 6px; background: var(--accent); transform-origin: 0 50%; }
      .pfc { font: 60px/1.3 'Futura Medium', 'Kohinoor Devanagari Bold', sans-serif; text-transform: uppercase; letter-spacing: .02em; color: #f7ead2; display: block; text-wrap: balance; text-shadow: 0 2px 6px rgba(16,6,0,.75), 0 0 24px rgba(16,6,0,.9), 0 0 50px rgba(16,6,0,.7); }
      .pfc, .pfo { isolation: isolate; } .pfc::before, .pfo::before { content: ""; position: absolute; inset: -46px -120px -80px; z-index: -1; background: radial-gradient(closest-side, rgba(16,6,0,.66), rgba(16,6,0,.42) 55%, transparent); }
      .pfc .hot { font-family: 'Futura Bold', 'Kohinoor Devanagari Bold', sans-serif; background: var(--accent); padding: 0 24px; border-radius: 99px; text-shadow: none; }
      .pfo { font-family: 'Baskerville-SemiBoldItalic', 'Kohinoor Devanagari Bold', serif; line-height: 1.04; letter-spacing: -.02em; color: #f7ead2; display: block; text-wrap: balance; text-shadow: 0 4px 30px rgba(0,0,0,.85), 0 0 6px rgba(0,0,0,.4); }"""

    @staticmethod
    def claim(ln: L) -> int:
        """How much a line deserves to be read twice: a turn, a figure, a strong claim, and a length that suits a quote."""
        said = {clean(w.text).lower() for w in ln.words}
        turn = bool(said & TURN) or any(denies(ln.words, n) for n in range(len(ln.words)))
        return 4 * turn + 3 * any(re.search(r"\d", w) for w in said) + 3 * bool(said & CLAIM) + 2 * (6 <= len(ln.words) <= 12) - 4 * (len(ln.words) < 4) - 3 * bool(lead(ln.words))

    def panel(self, st: Stage, ln: L) -> bool:
        """Whether this line gets the quote panel. While the shots are still the style's own order, the strongest one or two lines get it;
        once somebody has chosen the layouts, their choice stands."""
        if ln.layout == "broll":
            return False
        shots = get_recipe(self.id).shots
        plain = [x for x in st.lines if x.layout != "broll"]
        own = all(x.layout == (shots.opener if x.n == 0 else shots.cycle[(x.n - 1) % len(shots.cycle)]) for x in plain) and not any(x.image or x.line.card is not None and x.phrase != look_card(st.edit.words, x.line).headline for x in plain)
        if not own or len(plain) < 3:
            return ln.layout != "face"
        picked: list[L] = []
        for x in sorted((x for x in plain if x.n), key=lambda x: (-self.claim(x), x.n)):
            if len(picked) < (2 if len(plain) > 5 else 1) and all(abs(x.n - y.n) > 1 for y in picked):
                picked.append(x)
        return ln in picked

    def quoted(self, st: Stage, ln: L) -> bool:
        """The panel carries the whole line as it is spoken, so it needs no captions as well."""
        return self.panel(st, ln) and not ln.image and st.edit.caption == "style" and (ln.line.card is None or ln.phrase == look_card(st.edit.words, ln.line).headline)

    def shot(self, st: Stage, ln: L) -> Shot:
        grain = st.clip("over", "pf-grain", ln.start, ln.end, "")
        steps = max(2, int(ln.dur * 12))
        rnd = random.Random(ln.n)
        st.tw(f'tl.to("#{grain}", {{keyframes: [{", ".join(f"{{x: {rnd.randint(-150, 150)}, y: {rnd.randint(-150, 150)}, duration: {ln.dur / steps:.3f}, ease: {chr(39)}steps(1){chr(39)}}}" for _ in range(steps))}]}}, {ln.start:.3f});')
        if ln.layout == "broll":
            return self.full_picture(st, ln)
        st.clip("over", "pf-film", ln.start, ln.end, "")
        prev = beside(st, ln, -1)
        if ln.n == 0:  # the reel starts: light leaks in at the edge of the first frames, clear of the face
            leak = st.clip("over", "pf-leak", 0, min(2.2, ln.end), "")
            st.tw(f'tl.fromTo("#{leak}", {{x: -640, opacity: .95}}, {{x: -420, opacity: 0, duration: {min(2.2, ln.end):.2f}, ease: "sine.inOut"}}, 0);')
        after = prev is not None and prev.layout != "broll" and self.panel(st, prev)
        if not self.panel(st, ln):
            sh = self.face_shot(st, ln, (420, 520, 460))
            sh.move = 0.7 if after else 0
            return sh
        nxt = beside(st, ln, 1)
        rect = (50, 960, 980, 760)
        whole = self.quoted(st, ln)
        words = [(w.text, w.start, w.i == stress(ln.words, ln)) for w in ln.words] if whole else [(w, ln.key.start, False) for w in (ln.stat or title(st, ln)[0]).split()]
        text = " ".join(w for w, _, _ in words)
        size = 170
        while size > 54 and (self.lines(text, size) > 4 or self.lines(text, size) * size * 1.1 > 520 or max(len(w) for w, _, _ in words) * size * .5 > 850):
            size -= 4
        move = 0.7 if prev is not None and prev.layout != "broll" and not after else 0
        clears = nxt is not None and nxt.layout != "broll" and not self.panel(st, nxt)
        inner = st.picture(ln.image, ln.start, ln.end) if ln.image else (
            f'<div class="q" style="font-size:{size}px">{"".join(f"""<span class="u{n} {"hot" if hot else ""}">{esc(w)}</span>""" for n, (w, _, hot) in enumerate(words))}</div><div class="rule"></div>')
        i = st.clip("under", "pf-panel", ln.start, min(st.total, ln.end + (.25 if clears else 0)), inner, "inset:150px 50px 990px 50px")
        # the panel waits until the footage has made room, and is gone before the footage comes back over it
        st.enter(f"#{i}", "opacity: 0, y: -24", 'opacity: 1, y: 0, duration: .35, ease: "power2.out"', ln.start + (.44 if move else .05))
        if clears:
            st.tw(f'tl.to("#{i}", {{opacity: 0, duration: .2, ease: "power1.in"}}, {ln.end:.3f});')
        if not ln.image:
            for n, (_, at, _) in enumerate(words):  # the line is set in type as it is spoken
                st.enter(f"#{i} .u{n}", "opacity: .13, y: 0", 'opacity: 1, y: 0, duration: .4, ease: "power2.out"', max(ln.start + .3, at - .08) if n or ln.n else 0)
            st.drift(f"#{i} .rule", "scaleX: 0", "scaleX: 1", ln.start, ln.end)
        return Shot(cam=st.put(540, 1290, 350, rect), rect=rect, radius=40, cap_y=1540, move=move)

    @staticmethod
    def lines(text: str, size: float) -> int:
        count, used = 1, 0.0
        for word in text.split():
            wide = len(word) * size * (.47 if word.isascii() else .56)
            if used and used + size * .24 + wide > 850:
                count, used = count + 1, 0.0
            used += wide + (size * .24 if used else 0)
        return count

    def caption(self, st: Stage, ln: L, words: list[Said], end: float, y: float) -> None:
        if self.quoted(st, ln):
            return
        text = " ".join(w.text for w in words)
        if ln.n == 0 and ln.layout != "broll" and not self.panel(st, ln):  # the first line opens like a film title
            size = fit(text, 1640, 136, 84, .5)
            i = st.clip("over", "cap-row row pfo", words[0].start, end, " ".join(f'<span id="c{w.i}">{esc(w.text)}</span>' for w in words), f"top:{y - 10:.0f}px;font-size:{size}px")
            for w in words:
                st.enter(f"#c{w.i}", "opacity: 0, y: 22", 'opacity: 1, y: 0, duration: .35, ease: "power2.out"', max(words[0].start, w.start - .06))
            return
        loud = stress(words, ln) if any(w.i == ln.key.i for w in words) else -1  # one pill a line, on its key word
        prev = beside(st, ln, -1)
        at = max(words[0].start, min(ln.start + .6, end - .3)) if prev is not None and prev.layout != "broll" and ln.layout != "broll" and self.panel(st, prev) else words[0].start
        i = st.clip("over", "cap-row row pfc", at, end, " ".join(
            f'<span class="{"hot" if w.i == loud else ""}">{esc(clean(w.text) if w.i == loud else w.text)}</span>' for w in words),
            f"top:{y:.0f}px;left:90px;width:900px;font-size:{fit(text, 1500, 66, 46, .66)}px")
        st.enter(f"#{i}", "opacity: 0, y: 10", 'opacity: 1, y: 0, duration: .25, ease: "power2.out"', at)


SCENE_LOOKS = [TopStage(), PaperCut(), LiveChecklist(), GlassCards(), PodcastFilm()]
