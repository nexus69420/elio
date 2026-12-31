"""Drawn sample footage for the catalogue's examples: vertical scenes (SVG) and a presenter who talks.

Everything here is drawn in code, so an example never shows a real person, a stock clip or anyone's brand.
"""
from __future__ import annotations

import math
import random
from typing import Callable

W, H = 1080, 1920


def _r(x, y, w, h, fill, rx=0, extra="") -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'


def _c(x, y, r, fill, extra="") -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" {extra}/>'


def _e(x, y, rx, ry, fill, extra="") -> str:
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{fill}" {extra}/>'


def _p(d, fill="none", stroke="", w=0, extra="") -> str:
    line = f'stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}" {line} {extra}/>'


def _svg(top: str, bottom: str, *body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
            f'<stop offset="1" stop-color="{bottom}"/></linearGradient>'
            '<radialGradient id="glow"><stop offset="0" stop-color="#fff" stop-opacity=".9"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            '<radialGradient id="warm"><stop offset="0" stop-color="#ffc877" stop-opacity=".95"/>'
            '<stop offset="1" stop-color="#ff9d42" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{W}" height="{H}" fill="url(#bg)"/>{"".join(body)}</svg>')


def _table(y=1180, top="#a9744a", front="#8a5a36") -> str:
    return _r(0, y, W, H - y, front) + _r(0, y, W, 60, top)


def _steam(x, y, color="#ffffff") -> str:
    return "".join(_p(f"M{x + dx} {y} c -40 -60 40 -100 0 -160 c -40 -60 40 -100 0 -160", stroke=color, w=16,
                      extra='opacity=".45"') for dx in (-70, 0, 70))


def _hills(y, height, color, seed, step=180) -> str:
    rng = random.Random(seed)
    pts = [(x, y - rng.random() * height) for x in range(-step, W + 2 * step, step)]
    return _p(f"M-200 {H} " + " ".join(f"L{x} {py:.0f}" for x, py in pts) + f" L{W + 200} {H} Z", color)


def _phone() -> str:
    rows = "".join(_r(330, 640 + n * 150, 420, 116, "#eef1ff", 24) + _r(354, 664 + n * 150, 68, 68, c, 18)
                   + _r(446, 676 + n * 150, 230 - n * 24, 18, "#30365e", 9)
                   + _r(446, 708 + n * 150, 160, 14, "#a9b0d6", 7)
                   for n, c in enumerate(("#ff7d5c", "#6a45ff", "#19b58b")))
    return _svg("#5a4bd6", "#a55be0", _c(180, 420, 220, "#ffffff", 'opacity=".08"'),
                _c(930, 1300, 300, "#ffffff", 'opacity=".08"'), _r(270, 330, 540, 1000, "#14152b", 74),
                _r(294, 354, 492, 952, "#ffffff", 54), _r(460, 376, 160, 30, "#14152b", 15),
                _r(330, 450, 250, 34, "#14152b", 17), _r(330, 508, 420, 96, "#ffe45c", 28),
                _r(362, 544, 220, 22, "#2a1266", 11), rows, _c(540, 1210, 48, "#6a45ff"),
                _p("M540 1188 V1232 M518 1210 H562", stroke="#fff", w=9))


def _window_card(x, y, w, h, bar="#e9ecf5", body="#ffffff") -> str:
    dots = "".join(_c(x + 38 + n * 34, y + 34, 10, c) for n, c in enumerate(("#ff5f57", "#febc2e", "#28c840")))
    return _r(x, y + 16, w, h, "#000", 28, 'opacity=".18"') + _r(x, y, w, h, body, 28) \
        + _p(f"M{x} {y + 68} V{y + 28} a28 28 0 0 1 28 -28 H{x + w - 28} a28 28 0 0 1 28 28 V{y + 68} Z", bar) + dots


def _editor() -> str:
    rng = random.Random(4)
    tracks = ""
    for row, color in enumerate(("#ff7d5c", "#4da3ff", "#c8ff1a")):
        x = 130
        while x < 900:
            w = min(rng.randint(80, 210), 946 - x)
            tracks += _r(x, 1010 + row * 74, w - 8, 58, color, 12, f'opacity="{0.65 + 0.3 * rng.random():.2f}"')
            x += w
    return _svg("#1a1f35", "#0b0e1a", _window_card(90, 330, 900, 940, "#2a3150", "#1f2540"),
                _r(130, 430, 540, 520, "#0f1326", 18), _c(400, 640, 110, "#ffcf9e"),
                _p("M210 950 c0 -190 380 -190 380 0 Z", "#ff7d5c"), _p("M300 610 c10 -130 190 -130 200 0 z", "#3a2530"),
                _p("M372 612 L372 700 L442 656 Z", "#ffffff", extra='opacity=".92"'),
                "".join(_r(706, 440 + n * 74, 240 - (n % 3) * 46, 22, "#7180b4", 11) for n in range(7)),
                tracks, _r(560, 990, 6, 250, "#ffffff"), _c(563, 990, 14, "#ffffff"))


def _calendar() -> str:
    cells = ""
    for row in range(5):
        for col in range(5):
            x, y = 160 + col * 156, 640 + row * 118
            on = {(0, 1): "#ff7d5c", (1, 3): "#4da3ff", (2, 0): "#ffd21f", (2, 2): "#ff7d5c", (3, 4): "#19b58b",
                  (4, 1): "#4da3ff"}.get((row, col), "#eef1f7")
            cells += _r(x, y, 138, 100, on, 18) + _r(x + 18, y + 20, 34, 12, "#1a2540", 6, 'opacity=".35"')
    return _svg("#2b6fd8", "#7fb2f5", _r(110, 420, 860, 850, "#0b2550", 48, 'opacity=".25"'),
                _r(110, 400, 860, 850, "#ffffff", 48), _p("M110 560 V448 a48 48 0 0 1 48 -48 H922 a48 48 0 0 1 48 48 V560 Z",
                                                          "#ff5a4a"),
                _r(300, 350, 30, 110, "#1a2540", 15), _r(750, 350, 30, 110, "#1a2540", 15),
                _r(380, 465, 320, 36, "#ffffff", 18), cells)


def _desk() -> str:
    return _svg("#f3c9a5", "#eab287", _r(640, 300, 330, 420, "#fff3e2", 14), _r(664, 324, 282, 372, "#8cc7d6", 6),
                _p("M664 696 L760 560 L830 640 L880 580 L946 696 Z", "#3f7f7a"), _table(1120),
                _r(250, 740, 560, 370, "#2a2d3a", 24), _r(274, 764, 512, 322, "#ffffff", 10),
                _r(310, 806, 250, 28, "#2a2d3a", 14), *[_r(310, 866 + n * 46, 430 - n * 70, 18, "#c4cad8", 9) for n in range(4)],
                _p("M190 1110 H870 L910 1160 H150 Z", "#c9ccd6"), _r(120, 970, 110, 150, "#d1361f", 16),
                _p("M120 1000 a46 46 0 0 0 0 80", stroke="#d1361f", w=18), _steam(176, 940, "#fff"),
                _p("M900 1120 V960", stroke="#3f6b45", w=12), _e(860, 930, 60, 34, "#4f8a58", 'transform="rotate(30 860 930)"'),
                _e(944, 910, 60, 34, "#5fa069", 'transform="rotate(-35 944 910)"'), _r(850, 1040, 100, 90, "#fff3e2", 12))


def _books() -> str:
    spines = [("#d1361f", 420), ("#1f7a6d", 520), ("#ffbf5e", 460), ("#2447c7", 560), ("#7a4e8c", 430), ("#e07a4a", 500)]
    row = "".join(_r(170 + n * 124, 1120 - h, 112, h, c, 8) + _r(170 + n * 124, 1160 - h, 112, 14, "#fff", 0, 'opacity=".6"')
                  + _r(170 + n * 124, 1080, 112, 10, "#fff", 0, 'opacity=".4"') for n, (c, h) in enumerate(spines))
    return _svg("#f4ead6", "#e6d3b0", _c(800, 420, 240, "url(#warm)"), row, _r(90, 1120, 900, 46, "#8a5a36", 8),
                _p("M220 1560 Q400 1480 540 1560 Q680 1480 860 1560 V1330 Q680 1250 540 1330 Q400 1250 220 1330 Z", "#fffaf0",
                   "#8a5a36", 8), _p("M540 1330 V1560", stroke="#8a5a36", w=6),
                *[_p(f"M280 {1370 + n * 40} Q400 {1330 + n * 40} 500 {1370 + n * 40}", stroke="#c9b48c", w=8) for n in range(4)])


def _blocks() -> str:
    def cube(x, y, s, top, left, right):
        k = s * 0.5
        return (_p(f"M{x} {y} l{s} {-k} l{s} {k} l{-s} {k} Z", top) + _p(f"M{x} {y} l{s} {k} v{s * 1.1} l{-s} {-k} Z", left)
                + _p(f"M{x + 2 * s} {y} l{-s} {k} v{s * 1.1} l{s} {-k} Z", right))

    wood, red = ("#e0a869", "#b97b40", "#9a6231"), ("#ff8a6b", "#d9573a", "#b8432a")
    s, body = 110, ""
    for lvl in range(3):
        for bx, by in ((0, 0), (1, 1), (-1, 1), (0, 2)):
            body += cube(430 + bx * s, 1000 + by * s * 0.5 - lvl * s * 1.1, s, *wood)
    for bx, by in ((0, 0), (1, 1), (-1, 1), (0, 2)):
        body += cube(430 + bx * s, 1000 + by * s * 0.5 - 3 * s * 1.1, s, *red)
    return _svg("#7fd3ff", "#d9f3ff", _c(850, 330, 90, "#ffe066"), _e(240, 380, 150, 46, "#fff"), _e(330, 350, 110, 50, "#fff"),
                _r(0, 1240, W, 700, "#6cc24a"), _p("M540 1010 L980 1230 L540 1450 L100 1230 Z", "#7fd45c"), body,
                _p("M560 1186 l70 -35 v150 l-70 35 Z", "#4a2c14"), _p("M470 1020 l50 25 v62 l-50 -25 Z", "#ffe9a0"))


def _mountains() -> str:
    return _svg("#7cc4e0", "#fbe6c4", _c(760, 480, 130, "#fff3c4"), _hills(900, 380, "#7a9cc0", 3, 220),
                _p("M330 640 L200 860 L300 820 L350 870 L420 800 L470 850 Z", "#fff", extra='opacity=".85"'),
                _hills(1080, 260, "#4f7fa0", 9, 190), _hills(1230, 170, "#2f6b62", 5, 150), _hills(1420, 120, "#1f4d44", 8, 120),
                *[_p(f"M{x} 1500 l48 -150 l48 150 Z M{x + 8} 1430 l40 -120 l40 120 Z", "#143830") for x in range(20, 1060, 118)])


def _lamps() -> str:
    def diya(x, y, k):
        return (_c(x, y - 70 * k, 190 * k, "url(#warm)") + _p(f"M{x} {y - 150 * k} q{46 * k} {70 * k} 0 {116 * k} "
                                                            f"q{-46 * k} {-46 * k} 0 {-116 * k}", "#ffe28a")
                + _p(f"M{x - 130 * k} {y - 34 * k} q{130 * k} {40 * k} {260 * k} 0 q{-20 * k} {120 * k} {-130 * k} {120 * k} "
                     f"q{-110 * k} 0 {-130 * k} {-120 * k} Z", "#c8602b")
                + _p(f"M{x - 100 * k} {y + 14 * k} q{100 * k} {36 * k} {200 * k} 0", stroke="#ffb000", w=8 * k))

    petals = "".join(f'<ellipse cx="540" cy="520" rx="34" ry="150" fill="none" stroke="#ffb000" stroke-width="6" opacity=".55" '
                     f'transform="rotate({a} 540 640)"/>' for a in range(0, 360, 30))
    return _svg("#3a0a24", "#8a1c40", petals, _c(540, 640, 60, "#ffb000"), _r(0, 1230, W, 700, "#4a0e28"),
                diya(540, 1120, 1.25), diya(210, 1250, 0.8), diya(870, 1250, 0.8), diya(380, 1420, 0.6), diya(700, 1420, 0.6))


def _chai() -> str:
    glass = "M380 620 H700 L650 1080 Q540 1110 430 1080 Z"
    return _svg("#f6c66b", "#e88f3c", _c(540, 760, 420, "#fff", 'opacity=".18"'), _table(1060, "#8a4b2a", "#6b3519"),
                _e(540, 1090, 220, 38, "#000", 'opacity=".25"'), _p(glass, "#fff6e6"),
                _p("M392 730 H688 L650 1076 Q540 1104 430 1076 Z", "#b8662c"), _e(540, 730, 148, 26, "#d98a4a"),
                *[_p(f"M{430 + n * 54} 640 L{452 + n * 40} 1070", stroke="#fff", w=8, extra='opacity=".35"') for n in range(5)],
                _steam(540, 590), _e(820, 1160, 100, 30, "#ffe0a8"), _e(820, 1140, 100, 30, "#f1c27a"), _e(820, 1118, 100, 30, "#ffe0a8"))


def _lab() -> str:
    def flask(x, y, c):
        return (_p(f"M{x - 34} {y - 300} H{x + 34} V{y - 170} L{x + 130} {y} Q{x} {y + 34} {x - 130} {y} L{x - 34} {y - 170} Z",
                   "#eaf4f2", "#dfeee9", 6, 'opacity=".9"')
                + _p(f"M{x - 78} {y - 90} H{x + 78} L{x + 122} {y - 6} Q{x} {y + 26} {x - 122} {y - 6} Z", c))

    return _svg("#4a5a4e", "#2c3329", _r(260, 260, 560, 560, "#c9d6c0", 10), _r(284, 284, 244, 512, "#eef2dc"),
                _r(552, 284, 244, 512, "#eef2dc"), _table(1080, "#7a5a3c", "#553c27"), flask(270, 1080, "#c98a3a"),
                flask(820, 1080, "#6f9f7a"), *[_e(540, 1070 - n * 34, 130, 26, "#e9f0e6", 'stroke="#8fa89a" stroke-width="5"')
                                              for n in range(4)], _r(480, 700, 40, 190, "#22261f", 10),
                _r(462, 660, 76, 60, "#3a4036", 14), _p("M520 860 q90 40 40 100", stroke="#22261f", w=18))


def _dish() -> str:
    rng = random.Random(11)
    dots = ""
    for _ in range(170):
        a, d = rng.random() * math.tau, 330 * math.sqrt(rng.random())
        x, y = 540 + d * math.cos(a), 760 + d * math.sin(a)
        if math.hypot(x - 650, y - 640) > 175:  # the clear ring around the mould
            dots += _c(round(x), round(y), rng.choice((9, 12, 15)), "#e8d9a0")
    fuzz = "".join(_c(round(650 + 74 * math.cos(a)), round(640 + 74 * math.sin(a)), 24, "#dfe9e0")
                   for a in [n * math.tau / 14 for n in range(14)])
    return _svg("#2f2a24", "#171410", _c(540, 790, 410, "#000", 'opacity=".4"'), _c(540, 760, 400, "#e9e4d2"),
                _c(540, 760, 366, "#b98a4a"), dots, _c(650, 640, 80, "#dfe9e0"), fuzz, _c(650, 640, 54, "#5f8a78"),
                _p("M250 560 A 350 350 0 0 1 470 420", stroke="#fff", w=20, extra='opacity=".5"'))


def _city() -> str:
    rng = random.Random(6)
    body = ""
    for layer, (color, base, lit) in enumerate((("#1f2b52", 780, ""), ("#131b38", 960, "#ffcf7a"))):
        x = -20
        while x < W:
            w, h = rng.randint(110, 190), rng.randint(120, 460)
            body += _r(x, base - h, w, H - base + h, color)
            for wy in range(base - h + 34, 1500, 62):
                for wx in range(x + 22, x + w - 30, 44):
                    if lit and rng.random() < 0.36:
                        body += _r(wx, wy, 20, 30, lit, 3, f'opacity="{0.45 + rng.random() * 0.5:.2f}"')
            x += w + 8
    stars = "".join(_c(rng.randint(0, W), rng.randint(60, 560), rng.choice((2, 3, 4)), "#fff", 'opacity=".7"') for _ in range(60))
    return _svg("#0b1030", "#48407e", stars, _c(810, 330, 84, "#fff3cf"), _c(776, 312, 78, "#141a40"), body)


def _window() -> str:
    return _svg("#5b6b7d", "#39434f", _r(200, 260, 680, 900, "#f3ead9", 12), _r(236, 296, 608, 828, "#a9cbe0"),
                _c(690, 480, 80, "#fff4cf"), _p("M236 1124 V860 Q400 760 560 860 T844 820 V1124 Z", "#7ea38a"),
                _r(524, 296, 32, 828, "#f3ead9"), _r(236, 690, 608, 32, "#f3ead9"), _r(160, 1150, 760, 50, "#e2d5bd", 8),
                _p("M90 220 H420 Q330 620 160 1130 H90 Z", "#d98a6b"), _p("M990 220 H660 Q750 620 920 1130 H990 Z", "#d98a6b"),
                _r(70, 200, 940, 40, "#7a4e2b", 20), _r(620, 1040, 100, 112, "#c8602b", 10),
                *[_e(670 + dx, 980 - abs(dx) * 0.2, 26, 76, "#3f6b45", f'transform="rotate({dx} {670 + dx} 1040)"')
                  for dx in (-44, -16, 16, 44)])


def _mic() -> str:
    ribs = "".join(_r(420, 470 + n * 46, 240, 14, "#0d0b1e", 7, 'opacity=".55"') for n in range(8))
    waves = "".join(_r(60 + n * 34, 1330 - h / 2, 16, h, "#b69cff", 8, 'opacity=".7"')
                    for n, h in enumerate(int(40 + 150 * abs(math.sin(n * 0.9) * math.cos(n * 0.31))) for n in range(29)))
    return _svg("#251d4d", "#0d0b1e", _c(540, 640, 460, "url(#glow)", 'opacity=".22"'), _r(400, 400, 280, 480, "#c9c2ea", 140), ribs,
                _p("M340 660 V720 a200 200 0 0 0 400 0 V660", stroke="#f3f0ff", w=26), _r(526, 920, 28, 190, "#f3f0ff"),
                _r(400, 1090, 280, 34, "#f3f0ff", 17), waves)


def _sky() -> str:
    rays = "".join(_p(f"M860 330 L{x} 1920", stroke=c, w=26, extra='opacity=".35"')
                   for x, c in ((-200, "#ff5a5a"), (0, "#ffb84d"), (200, "#fff27a"), (400, "#6ddc8a"), (620, "#5aa9ff"), (840, "#8a6bff")))
    clouds = "".join(_e(x + dx, y + dy, rx, 46, "#fff", 'opacity=".92"') for x, y in ((280, 760), (760, 980), (330, 1230))
                     for dx, dy, rx in ((0, 0, 190), (-60, -44, 100), (70, -56, 120)))
    return _svg("#1f7fe0", "#bfe4ff", rays, _c(860, 330, 230, "url(#glow)"), _c(860, 330, 110, "#fff6cf"), clouds)


def _boat(x, y, k=1.0) -> str:
    return (_p(f"M{x - 120 * k} {y} H{x + 120 * k} L{x + 80 * k} {y + 56 * k} H{x - 80 * k} Z", "#ffffff")
            + _p(f"M{x} {y - 10} V{y - 230 * k} L{x + 110 * k} {y - 10} Z", "#fff6e6")
            + _p(f"M{x - 12 * k} {y - 10} V{y - 190 * k} L{x - 90 * k} {y - 10} Z", "#e4572e"))


def _sea() -> str:
    waves = "".join(_p(f"M{x} {y} q40 -22 80 0", stroke="#fff", w=7, extra='opacity=".5"')
                    for y in range(860, 1340, 78) for x in range((y // 78 % 2) * 90, W, 230))
    return _svg("#9fdcea", "#eafaf6", _c(230, 380, 90, "#fff3b0"), _hills(760, 130, "#7fb8a0", 2, 240), _r(0, 740, W, 700, "#1c9bb5"),
                _r(0, 740, W, 160, "#4dbccb"), waves, _boat(380, 880), _boat(790, 990, 1.35), _p(
                    "M0 1440 Q280 1340 560 1420 T1080 1380 V1920 H0 Z", "#f4dcab"),
                _p("M0 1440 Q280 1340 560 1420 T1080 1380", stroke="#fff", w=26, extra='opacity=".8"'))


def _sunset() -> str:
    shine = "".join(_r(540 - w / 2, 960 + n * 52, w, 18, "#ffe0a0", 9, 'opacity=".75"')
                    for n, w in enumerate((420, 330, 380, 240, 290, 170, 210, 110)))
    return _svg("#5b2a6e", "#ff8a4c", _r(0, 420, W, 520, "#ff7a4a", 0, 'opacity=".45"'), _c(540, 860, 330, "url(#warm)"),
                _c(540, 860, 190, "#ffdf8a"), _r(0, 930, W, 1000, "#7a2f5e"), _r(0, 930, W, 1000, "#ff7a4a", 0, 'opacity=".18"'), shine,
                _hills(960, 90, "#4a1f4e", 12, 300).replace(str(H), "930"),
                *[_p(f"M{x} {y} q28 -30 56 0 q28 -30 56 0", stroke="#3a1636", w=8) for x, y in ((250, 540), (380, 480), (700, 560))])


def _clock() -> str:
    def wedge(a0, a1, color, r=330):
        x0, y0 = 540 + r * math.sin(a0), 760 - r * math.cos(a0)
        x1, y1 = 540 + r * math.sin(a1), 760 - r * math.cos(a1)
        return _p(f"M540 760 L{x0:.0f} {y0:.0f} A{r} {r} 0 0 1 {x1:.0f} {y1:.0f} Z", color)

    t = math.tau / 3
    ticks = "".join(_r(534, 440, 12, 40, "#12263a", 6, f'transform="rotate({a} 540 760)"') for a in range(0, 360, 30))
    return _svg("#eef4f8", "#cfdfea", _c(540, 790, 390, "#12263a", 'opacity=".15"'), _c(540, 760, 390, "#12263a"),
                _c(540, 760, 352, "#fff"), wedge(0, t, "#2f5f8f"), wedge(t, 2 * t, "#9fbdd6"), wedge(2 * t, 3 * t, "#f26b21"), ticks,
                _p("M540 760 L540 520", stroke="#fff", w=20), _p("M540 760 L700 850", stroke="#fff", w=20), _c(540, 760, 26, "#fff"))


def _fish() -> str:
    bubbles = "".join(_c(x, y, r, "#fff", 'opacity=".55"') for x, y, r in ((760, 560, 22), (800, 480, 15), (770, 420, 10)))
    return _svg("#f3e0b8", "#dcb67c", _table(1120), _c(540, 740, 400, "#d8f0f4", 'opacity=".95"'),
                _p("M168 660 A390 390 0 1 0 912 660 Q730 700 540 660 T168 660 Z", "#7fcbdc"), _e(540, 372, 250, 40, "#eefafb"),
                _p("M330 760 q-130 -120 -110 20 q-30 130 110 30 Z", "#f26b21"), _e(480, 780, 190, 118, "#ff8a3a"),
                _p("M430 670 q60 -90 140 -4 Z", "#f26b21"), _p("M470 800 q50 60 100 10", stroke="#f26b21", w=16), _c(590, 750, 26, "#fff"),
                _c(598, 750, 13, "#1b1b1b"), _p("M640 806 q-22 18 -44 6", stroke="#a63e10", w=8), bubbles,
                _p("M260 1040 q-20 -120 20 -200 M320 1060 q30 -120 -4 -190", stroke="#3f8a5a", w=20))


def _coffee() -> str:
    return _svg("#c98f62", "#8a5633", *[_p(f"M0 {y} Q540 {y + 50} 1080 {y - 20}", stroke="#7a4826", w=6, extra='opacity=".5"')
                                     for y in range(120, 1900, 170)], _c(540, 800, 380, "#000", 'opacity=".16"'), _c(540, 770, 372, "#fffaf1"),
                _c(540, 770, 330, "#efe3d0"), _c(540, 770, 250, "#fffaf1"), _c(540, 770, 214, "#6b3a1c"), _c(540, 770, 196, "#9a5c30"),
                _p("M540 890 C400 790 420 660 500 660 Q540 662 540 710 Q540 662 580 660 C660 660 680 790 540 890 Z", "#f3dcb8"),
                _p("M770 690 q120 -30 120 70 q0 100 -120 60", stroke="#fffaf1", w=36))


def _mug() -> str:
    return _svg("#efe4d8", "#d9c5b2", _p("M0 0 H420 L900 1130 H300 Z", "#fff", extra='opacity=".35"'), _table(1130, "#cbb39c", "#b89c82"),
                _e(540, 1150, 290, 40, "#000", 'opacity=".18"'), _p("M730 760 q190 -30 190 130 q0 160 -200 130", stroke="#b5583a", w=52),
                _p("M310 660 H750 V1020 Q750 1140 630 1140 H430 Q310 1140 310 1020 Z", "#c4694a"),
                _p("M310 660 H400 V1130 Q310 1120 310 1020 Z", "#fff", extra='opacity=".16"'), _e(530, 660, 220, 46, "#a94f32"),
                _e(530, 668, 186, 32, "#3a2016"), _steam(530, 620))


def _road() -> str:
    lights = "".join(_c(x, y, r * 5, "url(#warm)") + _c(x, y, r, "#ffd9a0") for x, y, r in ((300, 640, 14), (420, 700, 9), (486, 735, 5)))
    return _svg("#060a14", "#13203a", *[_c((n * 197) % W, (n * 83) % 560 + 40, 3, "#fff", 'opacity=".6"') for n in range(46)],
                _hills(800, 150, "#0a1120", 7, 200), _r(0, 780, W, 1200, "#070b14"), _p("M530 780 H556 L1180 1920 H-120 Z", "#1a2233"),
                *[_p(f"M{543 - w / 2:.0f} {y} h{w} l{w * .3:.0f} {h} h{-w * 1.6:.0f} Z", "#f1c27a")
                  for y, w, h in ((830, 6, 30), (900, 10, 50), (1010, 18, 80), (1180, 30, 130), (1440, 52, 210))],
                _p("M300 780 V640 q0 -20 24 -20 M420 780 V702 M486 780 V736", stroke="#2a3550", w=8), lights)


def _headlights() -> str:
    beam = "".join(_p(f"M{x} 800 L{x - 330} 1920 H{x + 330} Z", "#ffdf9a", extra='opacity=".13"') for x in (380, 700))
    return _svg("#04060c", "#0d1526", _r(0, 980, W, 1000, "#0a0f1b"), _r(270, 380, 540, 540, "#1c2740", 40), _r(310, 430, 460, 190, "#0a1120", 24),
                _r(250, 690, 580, 210, "#24304c", 24), *[_r(470, 730 + n * 34, 140, 16, "#0a1120", 8) for n in range(4)],
                _r(300, 900, 90, 110, "#05070d", 14), _r(690, 900, 90, 110, "#05070d", 14), beam,
                *[_c(x, 800, 240, "url(#warm)") + _c(x, 800, 48, "#fff6dc") for x in (380, 700)],
                *[_c(x, 400, 12, "#ff9d42") for x in (400, 540, 680)])


def _train() -> str:
    arches = "".join(_p(f"M{x} 1240 V1010 a80 80 0 0 1 160 0 V1240 Z", "#3f6f78") for x in range(40, 1040, 210))
    cars = "".join(_r(x, 700, 300, 150, "#e4572e", 22) + _r(x, 776, 300, 18, "#fdf3df")
                   + "".join(_r(x + 26 + k * 66, 724, 48, 42, "#d8f0f4", 8) for k in range(4)) for x in (-60, 256, 572))
    return _svg("#a9dbe6", "#fdf0d2", _c(820, 360, 100, "#fff6cf"), _hills(760, 330, "#86b3bd", 21, 230), _hills(1050, 150, "#4f8c86", 4, 200),
                _r(0, 1100, W, 900, "#3f6f78"), _r(0, 862, W, 380, "#c9b48c"), arches, _r(0, 850, W, 26, "#5b3f28"), cars,
                _p("M888 850 V700 h80 q110 20 120 150 Z", "#c8421f"), _p("M960 724 q50 8 74 48 h-74 Z", "#d8f0f4"),
                _hills(1420, 160, "#245048", 14, 130))


def _dashboard() -> str:
    bars = "".join(_r(160 + n * 108, 1160 - h, 74, h, "#4da3ff" if n < 5 else "#ff7d5c", 12)
                   for n, h in enumerate((90, 130, 110, 180, 220, 270, 330)))
    return _svg("#e8eefb", "#c2d2f0", _window_card(90, 330, 900, 920), _r(136, 440, 380, 220, "#f1f5ff", 24),
                _r(564, 440, 380, 220, "#fff1ea", 24), _r(170, 480, 150, 20, "#8fa0c4", 10), _r(598, 480, 150, 20, "#d9a48f", 10),
                _p("M176 620 L250 580 L320 600 L400 530 L470 550", stroke="#4da3ff", w=14),
                _p("M604 540 L680 570 L750 560 L830 610 L900 620", stroke="#ff7d5c", w=14), _r(136, 700, 808, 500, "#f7f9ff", 24),
                _r(170, 740, 220, 24, "#30365e", 12), bars)


def _spices() -> str:
    rng = random.Random(2)
    bowls = ""
    for x, y, c in ((330, 520, "#e0871f"), (760, 600, "#b8321f"), (360, 960, "#7d8f3a"), (770, 1030, "#8a5a36")):
        bowls += _c(x, y + 20, 200, "#000", 'opacity=".2"') + _c(x, y, 194, "#fff6e6") + _c(x, y, 160, c)
        for _ in range(70):
            a, d = rng.random() * math.tau, 148 * math.sqrt(rng.random())
            bowls += _c(round(x + d * math.cos(a)), round(y + d * math.sin(a)), rng.choice((5, 8, 11)),
                        rng.choice(("#fff", "#000")), 'opacity=".16"')
    return _svg("#5b2414", "#7d3a1e", bowls, _p("M120 1250 L300 1310 M860 1290 L1010 1230", stroke="#a9744a", w=34),
                _e(560, 780, 40, 22, "#8fae6a", 'transform="rotate(30 560 780)"'), _e(540, 1240, 40, 22, "#8fae6a", 'transform="rotate(-20 540 1240)"'))


def _lamp() -> str:
    return _svg("#3a332c", "#221d19", _p("M560 640 L-60 1500 H700 L860 900 Z", "#ffdf9a", extra='opacity=".22"'),
                _table(1200, "#6b543f", "#4d3b2b"), _r(690, 1160, 260, 40, "#15120f", 20), _p("M820 1160 L900 820 L690 560", stroke="#e8ddcd", w=26),
                _c(900, 820, 26, "#15120f"), _p("M740 470 L800 610 L560 760 Q470 640 560 540 Z", "#ffbf5e"),
                _e(560, 652, 70, 116, "#fff6dc", 'transform="rotate(32 560 652)"'), _c(520, 690, 260, "url(#warm)", 'opacity=".7"'),
                _e(280, 1190, 130, 26, "#000", 'opacity=".3"'), _c(280, 1070, 120, "#f1b07a"), _p("M280 950 A120 120 0 0 0 280 1190 Z", "#a96a3f"))


def _shelf() -> str:
    def row(y, items):
        out = _r(110, y, 860, 34, "#7a2a18", 8)
        for x, w, h, c in items:
            out += _r(x, y - h, w, h, c, 16) + _r(x + 16, y - h + 30, w - 32, 12, "#fff", 6, 'opacity=".5"')
        return out

    return _svg("#ffd9a8", "#f7a86b", row(620, [(160, 130, 170, "#c81d25"), (320, 110, 220, "#1f7a6d"), (470, 180, 150, "#ffd23f"), (700, 200, 250, "#2447c7")]),
                row(960, [(150, 220, 240, "#fff3d6"), (410, 120, 140, "#c4694a"), (560, 120, 140, "#1f7a6d"), (730, 170, 220, "#c81d25")]),
                row(1300, [(170, 160, 200, "#2447c7"), (360, 230, 150, "#fff3d6"), (640, 110, 240, "#ffd23f"), (780, 130, 170, "#c4694a")]))


SCENES: dict[str, Callable[[], str]] = {
    "phone": _phone, "editor": _editor, "calendar": _calendar, "desk": _desk, "books": _books, "blocks": _blocks,
    "mountains": _mountains, "lamps": _lamps, "chai": _chai, "lab": _lab, "dish": _dish, "city": _city, "window": _window,
    "mic": _mic, "sky": _sky, "sea": _sea, "sunset": _sunset, "clock": _clock, "fish": _fish, "coffee": _coffee, "mug": _mug,
    "road": _road, "headlights": _headlights, "train": _train, "dashboard": _dashboard, "spices": _spices, "lamp": _lamp,
    "shelf": _shelf,
}

# ---------------------------------------------------------------- the presenter

LOOKS = [  # wall, wall light, skin, shade, hair, top, collar, hair style
    ("#2f3a56", "#5a6fa0", "#c98a5e", "#a96d45", "#231815", "#e4572e", "#fff3e2", "short"),
    ("#8a9a83", "#c9d3b8", "#e8b48c", "#cb9068", "#5b2f1c", "#f4ead6", "#d5c3a0", "long"),
    ("#4a2c5e", "#8a4f8f", "#8a5638", "#6d4028", "#15100e", "#ffd21f", "#1b1b1b", "curly"),
    ("#2d4a52", "#5f8f92", "#dba277", "#b97f55", "#2b1c16", "#38507f", "#ffffff", "bun"),
]


def presenter_html(look: int, words: list[tuple[float, float]], total: float, gsap_src: str, fps: int = 30) -> str:
    """A HyperFrames page of a drawn presenter: the mouth opens on every word, eyes blink, the head sways."""
    wall, light, skin, shade, hair, top, collar, cut = LOOKS[look % len(LOOKS)]
    back = {"long": _p("M330 760 C300 400 780 400 750 760 L790 1130 Q540 1230 290 1130 Z", hair),
            "bun": _c(540, 372, 96, hair), "short": "",
            "curly": "".join(_c(540 + 236 * math.cos(a), 660 + 236 * math.sin(a), 92, hair)
                             for a in [math.pi + n * math.pi / 8 for n in range(9)])}[cut]
    fringe = {"long": "M344 700 C340 430 740 430 736 700 C700 560 600 540 520 560 C450 575 380 600 344 700 Z",
              "bun": "M346 690 C340 420 740 420 734 690 C690 560 390 560 346 690 Z",
              "short": "M340 690 C300 400 640 380 720 480 C760 540 744 640 738 700 C700 600 660 570 560 575 C460 580 380 590 340 690 Z",
              "curly": "M346 660 C350 440 730 440 734 660 C680 560 400 560 346 660 Z"}[cut]
    body = (
        _c(850, 420, 330, light, 'opacity=".55"') + _r(90, 330, 250, 340, light, 12, 'opacity=".5"')
        + _r(112, 352, 206, 296, wall, 6) + _p("M112 648 L190 520 L246 590 L280 550 L318 648 Z", light)
        + '<g transform="translate(81 0) scale(0.85)"><g id="torso">' + _p("M120 2300 V1920 C120 1480 300 1330 540 1330 C780 1330 960 1480 960 1920 V2300 Z", top)
        + _p("M420 1350 Q540 1470 660 1350 L640 1310 H440 Z", collar) + "</g>"
        + '<g id="head">' + back + _r(462, 1000, 156, 360, shade, 70) + _e(346, 790, 34, 56, shade) + _e(734, 790, 34, 56, shade)
        + _p("M346 700 C346 500 734 500 734 700 V860 C734 1040 640 1110 540 1110 C440 1110 346 1040 346 860 Z", skin)
        + _p(fringe, hair)
        + '<g id="brows">' + _p("M408 712 q46 -26 92 -4 M580 708 q46 -22 92 4", stroke=hair, w=15) + "</g>"
        + '<g id="eyes">' + "".join(_e(x, 778, 34, 27, "#fff") + _c(x + 2, 780, 16, "#2a1a14") + _c(x + 8, 774, 5, "#fff")
                                    for x in (454, 626)) + "</g>"
        + _p("M540 800 q-26 70 4 82", stroke=shade, w=11) + _e(420, 890, 40, 22, "#e0674a", 'opacity=".22"')
        + _e(660, 890, 40, 22, "#e0674a", 'opacity=".22"')
        + '<g id="smile">' + _p("M476 966 Q540 1002 604 966", stroke="#7d3226", w=13) + "</g>"
        + '<g id="mouth">' + _e(540, 974, 54, 36, "#5b1d1a") + _p("M494 958 Q540 944 586 958 L580 970 H500 Z", "#fff")
        + _e(540, 996, 30, 13, "#c9544a") + "</g></g></g>")
    tweens = ['gsap.set("#mouth", {transformOrigin: "50% 40%", scaleY: 0.05, opacity: 0});',
              'gsap.set("#eyes", {transformOrigin: "50% 50%"});', 'gsap.set("#head", {transformOrigin: "50% 95%"});']
    spans: list[list[float]] = []
    for start, end in words:  # words that run together are one stretch of speech: the smile hides for it
        if spans and start - spans[-1][1] < 0.18:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    for start, end in spans:
        tweens += [f'tl.set("#mouth", {{opacity: 1}}, {start:.3f});', f'tl.set("#smile", {{opacity: 0}}, {start:.3f});',
                   f'tl.set("#mouth", {{opacity: 0}}, {end:.3f});', f'tl.set("#smile", {{opacity: 1}}, {end:.3f});']
    for n, (start, end) in enumerate(words):
        beats = max(1, round((end - start) / 0.17))  # about one opening per syllable
        step = (end - start) / beats
        for b in range(beats):
            wide = (1.0, 0.7, 0.88, 0.6)[(n + b) % 4]
            at = start + b * step
            tweens.append(f'tl.to("#mouth", {{scaleY: {wide}, scaleX: {1.12 - wide * 0.2:.2f}, duration: {step * 0.45:.3f}, '
                          f'ease: "sine.out"}}, {at:.3f});')
            tweens.append(f'tl.to("#mouth", {{scaleY: 0.2, duration: {step * 0.5:.3f}, ease: "sine.in"}}, {at + step * 0.47:.3f});')
    t, k = 1.1, 0
    while t < total - 0.3:  # blinks, unevenly spaced but always the same
        tweens.append(f'tl.to("#eyes", {{scaleY: 0.06, duration: 0.07, yoyo: true, repeat: 1}}, {t:.3f});')
        t += (2.3, 3.1, 1.7)[k % 3]
        k += 1
    t, k = 0.0, 0
    while t < total - 0.2:
        d = min(1.3, total - t)
        turn, lift = ((1.8, -8), (-1.4, 4), (0.8, -4), (-2.0, 2))[k % 4]
        tweens.append(f'tl.to("#head", {{rotation: {turn}, y: {lift}, x: {turn * 5:.1f}, duration: {d:.3f}, ease: "sine.inOut"}}, {t:.3f});')
        tweens.append(f'tl.to("#brows", {{y: {(-9, 0, -5, 0)[k % 4]}, duration: {d * 0.5:.3f}}}, {t:.3f});')
        tweens.append(f'tl.to("#torso", {{y: {(6, 0)[k % 2]}, duration: {d:.3f}, ease: "sine.inOut"}}, {t:.3f});')
        t += d
        k += 1
    return f"""<!doctype html>
<html lang="en" data-resolution="portrait"><head><meta charset="UTF-8" /><title>Sample presenter</title>
<script src="{gsap_src}"></script>
<style>* {{ margin: 0; }} html, body, #root {{ width: {W}px; height: {H}px; overflow: hidden; background: {wall}; }}
#root {{ position: relative; }} svg {{ position: absolute; inset: 0; }}</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="{W}" data-height="{H}" data-fps="{fps}">
<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}">{body}</svg></div>
<script>window.__timelines = window.__timelines || {{}}; const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tweens)}
tl.set({{}}, {{}}, {total:.3f}); window.__timelines["main"] = tl; tl.seek(0);</script></body></html>"""
