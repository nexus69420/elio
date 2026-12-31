"""Animated 3D worlds: our own cast acts out a script, shot by shot.

Python directs (who looks where, which shot, what the in-world screen says); world_js/ draws it with three.js (MIT).
Every frame is a pure function of the timeline's time, so a render and the preview show the same thing.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path

from . import icons
from .acting import Beat, Page
from .cast import Member, seats
from .edit import turn

THREE_SRC = "https://cdn.jsdelivr.net/npm/three@0.160.1/build/three.min.js"  # the last release line with a classic build
FONT = "'Avenir Next Heavy','Kohinoor Devanagari Bold',Montserrat,sans-serif"
FONTS = ["Avenir Next Heavy", "Kohinoor Devanagari Bold"]
WIDTH, HEIGHT = 1080, 1920

WORLDS: dict[str, dict] = {
    # ---- the 3D cast can be in either of these (cast.py)
    "desk-pet": {
        "name": "Desk Pet", "tagline": "A tiny talking pet that lives on your desk",
        "description": "A small character stands among the mugs and pencils of a sunny desk and says it straight to camera, or argues about it with a friend. The computer behind them shows your facts and pictures.",
        "sample_prompt": "", "bg": "#cfe3da", "accent": "#ff8a4c", "caption": "#ffd23f", "speakers": 2,
        "group": "cast3d", "art": "3d", "cast": ["dabbu"], "fits": ["Relatable jokes", "Tech and work life", "Quick tips"],
    },
    "night-desk": {
        "name": "Night Desk", "tagline": "Clay friends explain it after dark",
        "description": "Your characters talk at a warm desk while the big screen behind them shows your facts, lists and pictures.",
        "group": "cast3d", "art": "3d", "cast": ["nila", "momo"], "least": 2, "fits": ["Explainers", "Facts and lists", "Friendly debates"],
        "sample_prompt": (
            "Nila: You check your phone 96 times a day. Momo: That cannot be right. "
            "Nila: It is. That is once every ten minutes. Momo: So what do we do?\n"
        ), "bg": "#0a0f2a", "accent": "#ffb347", "speakers": 2,
    },
    "ink-room": {
        "name": "Ink Cartoon Room", "tagline": "A cartoon where every word drops in",
        "description": "Golu tells your story in an ink-outlined room, and the things you mention bounce in around him.",
        "sample_prompt": "", "bg": "#ffd98a", "accent": "#ef5d4c", "caption": "#ffd23f", "speakers": 1,
    },
    "block-town": {
        "name": "Block Town", "tagline": "Fast cuts in a toy town that listens",
        "description": "Boxy toy people, crash zooms and a crowd that turns to stare. Made for strange facts and what-ifs.",
        "sample_prompt": "", "bg": "#ffc9a0", "accent": "#ffd23f", "speakers": 2,
    },
    "dilemma": {
        "name": "Dilemma Drama", "tagline": "An Indian family, a problem, your choice",
        "description": "A train, a car or a kitchen, picked from your words. Two people disagree, and the viewer decides.",
        "sample_prompt": "", "bg": "#141a3c", "accent": "#ffd23f", "speakers": 3,
    },
}
WORLDS["desk-pet"]["sample_prompt"] = (
    "I live on your desk, and I have seen things. "
    "You opened 47 tabs today. You read two of them. "
    "You said five more minutes at 9 pm. It is now 1 am. "
    "Your coffee has been cold since lunch. I checked. "
    "So here is the deal. Close the tabs, drink some water, and go to bed. "
    "The work will still be here tomorrow. Sadly, so will I. "
    "Follow me. I have nowhere else to be."
)
WORLDS["night-desk"]["sample_prompt"] = (
    "Nila: You check your phone 96 times a day.\n"
    "Momo: No way. That is not me.\n"
    "Nila: It is everyone. Once every ten minutes.\n"
    "Momo: So how do I stop?\n"
    "Nila: Three small things. Turn off notifications, charge it outside the bedroom, and keep a book on your desk.\n"
    "Momo: A book? Like, with paper?\n"
    "Nila: Try it for 7 days. You get two hours back, every single day.\n"
    "Momo: Fine. Comment DESK and I will do it with you."
)
WORLDS["ink-room"]["sample_prompt"] = (
    "Golu wanted to save money. So he bought a book about saving money. "
    "The book said wake up early, so he bought an alarm clock. "
    "The clock made him tired, so he bought coffee. "
    "The coffee kept him awake, so he bought things on his phone all night. "
    "By Sunday he had spent 9,400 rupees. "
    "The lesson? Saving is not a thing you buy. It is a thing you skip. "
    "Follow for more lessons Golu learned the hard way."
)
WORLDS["block-town"]["sample_prompt"] = (
    "What if everyone in town could hear your thoughts? "
    "Day one, it is funny. The baker knows you hate his bread. "
    "Day two, nobody talks. Everyone just stares. "
    "By day seven, 90% of people have left their jobs. "
    "Then something strange happens. People start to think kinder things, because somebody is listening. "
    "Crime drops. Friends come back. "
    "So would you turn it off, or keep it on? Tell me in the comments."
)
WORLDS["dilemma"]["sample_prompt"] = (
    "Didi: Bhaiya, yeh meri seat hai. Lower berth, 42.\n"
    "Papa: Beta, meri wife ke ghutne mein dard hai. Please adjust kar lo.\n"
    "Didi: Uncle, maine do mahine pehle book ki thi.\n"
    "Mummy: Sirf ek raat ki baat hai, beta.\n"
    "Didi: Meri bhi kal subah surgery hai.\n"
    "Papa: Toh ab kya karein?\n"
    "Didi: Aap batao. Seat de doon, ya apni seat rakhoon?"
)

# ---------------------------------------------------------------- reading the words
_MOODS = [
    ("worry", "worried problem pain dard hurt lost lose lonely sad fear scared afraid tired mushkil dukh surgery hospital debt broke cannot can't darr pareshan दर्द डर मुश्किल"),
    ("cross", "hate angry never wrong stop worst galat gussa nahi mat lie lied fight unfair गलत गुस्सा"),
    ("wow", "wow what suddenly secret strange crazy shocking million billion crore lakh kya impossible insane believe everyone nobody क्या"),
    ("happy", "love best win won free good great happy friend friends kinder easy save back fine mast accha khush achha follow comment अच्छा खुश"),
]
_MOOD = {w: mood for mood, words in _MOODS for w in words.split()}
_SETS = {
    "train": "train berth seat station coach platform railway ticket ट्रेन सीट स्टेशन",
    "car": "car petrol drive driver road highway traffic cab taxi pump parking gaadi गाड़ी कार पेट्रोल",
    "kitchen": "kitchen khana food roti cook dinner lunch ghar chai rasoi dal wedding shaadi खाना रोटी घर रसोई चाय",
}
_ROLES = {
    "papa": "papa uncle dad father bapu dada chacha baba husband pati sir पापा अंकल",
    "mummy": "mummy mum mom ma maa aunty mother dadi chachi wife patni saas मम्मी माँ आंटी",
    "didi": "didi sister daughter beti behen girl bahu priya asha meera nila दीदी बेटी",
    "bhai": "bhai brother son beta boy ravi arjun rohan bhaiya friend भाई बेटा",
}
_PROPS = {
    "banknote": "cash", "wallet": "cash", "piggy-bank": "cash", "clock": "clock", "hourglass": "clock", "calendar": "clock", "smartphone": "phone", "laptop": "laptop",
    "code": "laptop", "terminal": "laptop", "coffee": "coffee", "book-open": "book", "graduation-cap": "book", "pencil": "book", "heart": "heart", "thumbs-up": "heart",
    "star": "star", "sparkles": "star", "trophy": "trophy", "medal": "trophy", "target": "trophy", "lightbulb": "bulb", "brain": "bulb", "zap": "bulb", "package": "box",
    "shopping-cart": "box", "gift": "gift", "party-popper": "gift", "house": "house", "building-2": "house", "car": "car", "leaf": "plant", "camera": "camera", "video": "camera",
    "mic": "mic", "music": "mic", "utensils": "food", "bell": "bell", "key": "key", "lock": "key", "mail": "mail", "message-circle": "mail", "trending-up": "chart",
    "trending-down": "chart", "chart-column": "chart", "dumbbell": "weights", "bot": "bot",
}
_SMALL = set("a an the is are was were be of to in on at it its and or but so for with you your i my we he she his her they that this not do did had has have will would by as if hai ho ki ka ke ko se mein main toh yeh woh aur ya bhi kar because something thing things then there".split())
_NUMBER = re.compile(r"(?<!\w)([₹$€£]?\d[\d,]*(?:\.\d+)?\s?(?:%|x|k|m|b|cr)?)(?!\w)", re.I)


def _bare(word: str) -> str:
    return re.sub(r"[^\w\u0900-\u097f']", "", word.lower())


def _weight(word: str) -> int:
    """How much a word matters: numbers most, then long words, then small ones."""
    w = _bare(word)
    return 12 if re.search(r"\d", w) else 0 if w in _SMALL else len(w)


_SOUND = {**dict.fromkeys("aअआाहhक", "a"), **dict.fromkeys("eiyसsszcxtdnlrgkjइईिीएऐेैय", "e"), **dict.fromkeys("ouwqओऔोौउऊुूव", "o"), **dict.fromkeys("mbpमबपभ", "m"), **dict.fromkeys("fvफ", "f")}
_VOWEL = set("aeiouyअआइईउऊएऐओऔािीुूेैोौ")


def mouth(words: list[tuple[str, float, float]]) -> list[tuple[float, str]]:
    """Mouth shapes for spoken words: vowels open it, m/b/p close it, f/v bite the lip, silence rests."""
    keys: list[tuple[float, str]] = [(0.0, "rest")]
    for n, (word, start, end) in enumerate(words):
        letters = [c for c in _bare(word) if c in _SOUND or c in _VOWEL or c.isalnum()]
        shapes: list[str] = []
        for c in letters:
            shape = _SOUND.get(c, "a" if c > "\u0900" else "e")
            if (c in _VOWEL or shape in "mf" or c > "\u0900" or c.isdigit()) and (not shapes or shapes[-1] != shape):
                shapes.append(shape)
        shapes = shapes or ["e"]
        room = max(1, int((end - start) / 0.075))
        if len(shapes) > room:
            shapes = [shapes[int(i * len(shapes) / room)] for i in range(room)]
        each = (end - start) / len(shapes)
        keys += [(round(start + i * each, 3), s) for i, s in enumerate(shapes)]
        if n + 1 == len(words) or words[n + 1][1] - end > 0.1:
            keys.append((round(end, 3), "rest"))
    return keys


def _mood(beat: Beat) -> str:
    if beat.mood:
        return {"excited": "happy", "curious": "ask", "worried": "worry"}.get(beat.mood, beat.mood)
    for word in beat.words:
        if (m := _MOOD.get(_bare(word[0]))):
            return m
    return "ask" if beat.text.rstrip().endswith("?") else "happy" if beat.kind == "cta" else "calm"


def _emphasis(beat: Beat) -> list[float]:
    """The words worth a gesture: about one a second, heaviest first."""
    picked: list[float] = []
    for _, start, _ in sorted(beat.words, key=lambda w: (-_weight(w[0]), w[1])):
        if all(abs(start - p) > 0.75 for p in picked):
            picked.append(start)
        if len(picked) >= max(1, round(beat.duration)):
            break
    return sorted(picked)


# ---------------------------------------------------------------- directing
_CROWD = set("everyone everybody nobody people town crowd friends world log sab duniya लोग सब दुनिया".split())
DESKS = ("desk-pet", "night-desk")  # where the 3D cast is
_LONGEST = {"desk-pet": 2.4, "night-desk": 2.6, "ink-room": 2.3, "block-town": 1.45, "dilemma": 2.5}


def _pieces(beat: Beat, most: float) -> list[tuple[float, float]]:
    """A long beat cut into shots at word starts, none shorter than about 0.8 s."""
    count = max(1, round(beat.duration / most + 0.2))
    cuts = [beat.start]
    for n in range(1, count):
        want = beat.start + beat.duration * n / count
        near = min((w[1] for w in beat.words[1:]), key=lambda s: abs(s - want), default=want)
        if near - cuts[-1] >= 0.8 and beat.end - near >= 0.8:
            cuts.append(near)
    return list(zip(cuts, [*cuts[1:], beat.end]))


def _has_fact(beat: Beat) -> bool:
    return bool(beat.stat or beat.items or beat.image or beat.kind in ("stat", "list"))


def _shots(world: str, beats: list[Beat], total: float, props: list[dict], count: int = 2) -> list[dict]:
    talk = {
        "desk-pet": ["close", "low", "wide", "tight"] if count == 1 else ["close", "over", "two", "low"],
        "night-desk": ["close", "over", "tight", "two"], "ink-room": ["mid", "close", "wide"],
        "block-town": ["crash", "street", "low", "crowd", "crash", "wide", "low", "top"], "dilemma": ["close", "over", "tight", "two"],
    }[world]
    if world == "night-desk" and count == 1:
        talk = ["close", "tight", "two"]
    fact = {"desk-pet": "screen", "night-desk": "screen", "ink-room": "board", "block-town": "sign", "dilemma": "screen"}[world]
    out: list[dict] = []
    turn, before = 0, ""
    for n, beat in enumerate(beats):
        for i, (s, e) in enumerate(_pieces(beat, _LONGEST[world])):
            here = [k for k, p in enumerate(props) if s - 0.15 <= p["at"] < e - 0.25 and p["at"] > 0.01]
            facts = _has_fact(beat) and (world != "dilemma" or bool(beat.image or beat.items))
            if beat.image and i == 0:  # a picture the creator added is always seen, whichever line it is on
                cam = fact
            elif n == 0 and i == 0:
                cam = {"ink-room": "wide", "block-town": "street", "desk-pet": "wide" if count == 1 else "two"}.get(world, "two")
            elif facts and i == (1 if beat.items and world != "ink-room" and beat.duration > 4 else 0) and before != fact:
                cam = fact
            elif world == "block-town" and before != "crowd" and _CROWD & {_bare(w[0]) for w in beat.words if s <= w[1] < e}:
                cam = "crowd"
            elif here and before != "prop":
                cam = "prop"
            elif facts and beat.items and i % 2 == 0 and before != fact:
                cam = fact
            else:
                cam = talk[turn % len(talk)]
                while cam == before:
                    turn += 1
                    cam = talk[turn % len(talk)]
                turn += 1
            shot = {"s": round(s, 3), "e": round(e, 3), "cam": cam, "who": beat.speaker}
            if cam == "prop":
                shot["prop"] = here[0]
            out.append(shot)
            before = cam
    if len(out) > 1:
        if not (beats[-1].image and out[-1]["cam"] == fact):
            out[-1]["cam"] = {"ink-room": "wide", "block-town": "crowd", "desk-pet": "close" if count == 1 else "two"}.get(world, "two")
        out[-1]["last"] = True
    for a, b in zip(out, out[1:]):
        a["e"] = b["s"]
    out[-1]["e"] = round(total, 3)
    return out


def _acts(world: str, beats: list[Beat], shots: list[dict], count: int, total: float, props: list[dict]) -> list[dict]:
    """What each actor does: mouth, mood, gaze, gesture and blinks as [time, value] keys."""
    stand = "hip" if world == "ink-room" else "stand" if world in ("block-town", "desk-pet") else "rest"
    talk = {"calm": ["half", "open", "point"], "ask": ["shrug", "half"], "happy": ["open", "show", "wave"], "worry": ["hold", "half"], "cross": ["stop", "fist"], "wow": ["open", "panic"]}
    if world == "block-town":
        talk = {"calm": ["pointS", "halfS", "open"], "ask": ["shrug", "halfS"], "happy": ["cheer", "open"], "worry": ["panic", "hip"], "cross": ["hip", "pointS"], "wow": ["panic", "cheer"]}
    if world == "desk-pet":  # on their feet, so no gesture leans on a table
        talk = {"calm": ["halfS", "open", "pointS"], "ask": ["shrug", "halfS"], "happy": ["cheer", "open"], "worry": ["hold", "panic"], "cross": ["hip", "pointS"], "wow": ["panic", "open"]}
    if world == "dilemma":
        talk["wow"], talk["happy"] = ["open", "shrug"], ["open", "half"]
    acts = []
    for me in range(count):
        mood, gaze, gest, stress, said = [(0.0, "calm")], [(0.0, "cam" if me == 0 or world in DESKS else "a0")], [(0.0, stand)], [], []
        for n, beat in enumerate(beats):
            t0, hits, m = beat.start, _emphasis(beat), _mood(beat)
            other = 1 - me if count == 2 else (beats[n - 1].speaker if n and beats[n - 1].speaker != me else (me + 1) % count)
            facts = _has_fact(beat)
            if beat.speaker == me:
                said += beat.words
                stress += hits
                mood.append((t0, m))
                options = talk[m]
                for i, hit in enumerate(hits):
                    move = "show" if facts and i == 0 and world == "night-desk" else "cheer" if beat.kind == "cta" and i == 0 and world == "desk-pet" else "wave" if beat.kind == "cta" and i == 0 and world != "block-town" else options[(n + i) % len(options)]
                    gest.append((max(t0, hit - 0.16), move))
                if beat.end - hits[-1] > 1.3 if hits else True:
                    gest.append((beat.end - 0.35, stand))
                alone = count == 1 or beat.kind in ("hook", "cta")
                gaze.append((t0, "cam" if alone else f"a{other}"))
                if facts and world != "dilemma":
                    gaze.append((t0 + min(0.5, beat.duration * 0.3), "screen"))
                    gaze.append((t0 + beat.duration * 0.62, "cam"))
                elif not alone and beat.duration > 1.6:
                    gaze.append((t0 + beat.duration * 0.55, "down" if m == "worry" else "cam" if world in DESKS else "up" if m == "ask" else "side"))
                    gaze.append((t0 + beat.duration * 0.55 + 0.5, f"a{other}"))
            else:
                gaze.append((t0 + 0.14 + 0.05 * me, f"a{beat.speaker}"))
                gest.append((t0 + 0.2, stand))
                if facts and world in DESKS:
                    gaze.append((t0 + min(0.7, beat.duration * 0.4), "screen"))
                react = {"wow": "wow", "worry": "worry", "cross": "worry", "ask": "ask", "happy": "happy"}.get(m, "calm")
                mood.append((t0 + 0.25, react))
                if hits:  # the listener answers the line's biggest word with their face, and sometimes their hands
                    big = max(beat.words, key=lambda w: _weight(w[0]))[1]
                    mood.append((max(big + 0.18, t0 + 0.3), "wow" if facts or m == "wow" else react if react != "calm" else "sly" if n % 2 else "ask"))
                    if n % 2 == 0 and world != "dilemma":
                        gest.append((max(big + 0.2, t0 + 0.3), "think" if m in ("calm", "ask") and world not in ("block-town", "desk-pet") else "shrug"))
        if world == "ink-room":
            for k, prop in enumerate(props):  # look at what lands, then back
                if prop["at"] > 0.01:
                    gaze += [(prop["at"] - 0.05, f"p{k}"), (prop["at"] + 0.62, "cam")]
                    mood.append((prop["at"] + 0.2, "wow" if k % 2 == 0 else "happy"))
                    gest.append((prop["at"] + 0.05, ["show", "open", "shrug"][k % 3]))
        blinks, t, k = [], 0.9 + me * 0.55, me * 5
        while t < total:
            blinks.append(round(t, 3))
            t += [2.3, 3.4, 0.32, 2.8, 1.9, 3.1][k % 6]
            k += 1
        for keys in (mood, gaze, gest):
            keys.sort(key=lambda x: x[0])
        # after a held look, the first key at 0 is what the opening frame shows
        acts.append({"mouth": mouth(said), "mood": _clean(mood), "gaze": _clean(gaze), "gest": _clean(gest), "stress": sorted(stress), "blink": blinks})
    return acts


def _clean(keys: list[tuple[float, str]]) -> list[tuple[float, str]]:
    """Drop repeats and anything overwritten at once, so moves have time to land."""
    out: list[tuple[float, str]] = []
    for t, v in keys:
        t = round(max(t, 0.0), 3)
        if out and t - out[-1][0] < 0.12:
            out[-1] = (out[-1][0], v)
        elif not out or out[-1][1] != v:
            out.append((t, v))
    return [k for i, k in enumerate(out) if i == 0 or k[1] != out[i - 1][1]]


def _props(beats: list[Beat]) -> list[dict]:
    """The things that drop into the ink room: a 3D prop for a word we can draw, a sign for a number."""
    out: list[dict] = []
    for beat in beats:
        for word, start, _ in beat.words:
            name = _PROPS.get(icons.find(word), "")
            if name and name not in [p["prop"] for p in out] and (not out or start - out[-1]["at"] > 0.7):
                out.append({"prop": name, "word": "", "at": round(start, 3), "spot": len(out)})
        if beat.stat and (not out or beat.start - out[-1]["at"] > 0.4):
            out.append({"prop": "sign", "word": beat.stat, "at": round(beat.start + 0.1, 3), "spot": len(out)})
    return out[:8]


def _short(text: str, most: int = 7) -> str:
    """A line for the screen when the beat has no headline of its own."""
    first = re.split(r"(?<=[.!?।])\s+", text.strip())[0]
    words = first.split()
    if len(words) > most + 2:
        words = words[:most]
        while len(words) > 2 and _bare(words[-1]) in _SMALL:
            words.pop()
    return " ".join(words).rstrip(".,;:।")


def _board(beat: Beat, first: bool) -> dict:
    stat = beat.stat
    if not stat and (hit := _NUMBER.search(beat.text)) and beat.kind in ("stat", "hook", "point") and not beat.items:
        stat = hit[1].strip()
    headline = beat.headline or _short(beat.text)
    if stat and not beat.headline:  # the number is already huge: say what it counts
        after = beat.text.split(stat, 1)[-1].strip(" .,!?।")
        headline = _short(after, 6) if after else headline
    words = [w[0] for w in beat.words]
    items = []
    for item in beat.items[:4]:
        key = next((_bare(w) for w in item.split() if len(_bare(w)) > 3), _bare(item))
        said = next((w[1] for w in beat.words if _bare(w[0]) == key), None)
        items.append([item, round(max((said if said is not None else beat.start + 0.35 * len(items)) - beat.start - 0.1, 0), 3), _icon(item.split())])
    hot = beat.highlight or max(headline.split() or [""], key=_weight)
    return {
        "headline": headline, "titled": bool(beat.headline), "highlight": hot, "items": items, "stat": stat, "kicker": beat.kicker, "first": first,
        "icon": _icon(headline.split()) or _icon(words), "settle": round(max([1.4, *[i[1] + 0.8 for i in items]]), 3),
    }


def _icon(words: list[str]) -> str:
    found = icons.find_all(words, 1)
    return icons._load()[0].get(found[0][1], "") if found else ""


def pick_set(text: str) -> str:
    words = {_bare(w) for w in text.split()}
    score = {name: len(words & set(ws.split())) for name, ws in _SETS.items()}
    return max(score, key=lambda n: score[n]) if any(score.values()) else "kitchen"


def cast_for(names: list[str], count: int) -> list[str]:
    """Which of our family plays each speaker: by role when the name says one, otherwise whoever is free."""
    out: list[str] = []
    for name in names:
        role = next((r for r, ws in _ROLES.items() if any(p in ws.split() for p in name.lower().split())), "")
        out.append(role if role and role not in out else "")
    free = [r for r in ("didi", "papa", "mummy", "bhai") if r not in out]
    out = [r or free.pop(0) for r in out]
    while len(out) < count:
        out.append(free.pop(0))
    return out[:3]


# ---------------------------------------------------------------- type on top of the picture
_VOICES = ["#ffffff", "#8fe3ff", "#ffb3c7"]


def _chunks(beat: Beat, most: int = 15) -> list[list[tuple[str, float, float]]]:
    """Captions of one to three words, never split across a sentence end."""
    out: list[list[tuple[str, float, float]]] = []
    for word in beat.words:
        row = out[-1] if out else []
        length = sum(len(w[0]) + 1 for w in row) + len(word[0])
        if not row or len(row) == 3 or length > most or row[-1][0][-1:] in ".!?।,:" or word[1] - row[-1][2] > 0.5:
            out.append([word])
        else:
            row.append(word)
    return out


def _options(beats: list[Beat]) -> tuple[str, str] | None:
    """The A and B of a closing question: "stay, or go?", "de doon, ya rakhoon?"."""
    for beat in reversed(beats[-3:]):
        for part in re.split(r"(?<=[.!?।])\s+", beat.text):
            if part.endswith("?") and (m := re.search(r"^(.*?)[,\s]+(?:or|ya|या)\s+(.+)\?$", part, re.I)):
                left = re.sub(r"^(?:so\s+)?(?:would|will|should|do|could|can)\s+(?:you|i|we)\s+|^(?:so|toh)\s+", "", m[1].strip(" ,"), flags=re.I)
                a, b = (" ".join(x.split()[-5:]) for x in (left, m[2]))
                if a and b:
                    return a[0].upper() + a[1:], b[0].upper() + b[1:]
    return None


def _stake(beats: list[Beat]) -> str:
    """What is at stake, in a few words: the opening beat's own headline, else its shortest telling line."""
    opening = beats[0]
    if opening.kicker:
        return opening.kicker
    asked = _options(beats)
    return f"{asked[0]} / {asked[1]}" if asked and len(asked[0] + asked[1]) < 38 else _short(opening.headline or opening.text, 5)


def _overlay(world: str, beats: list[Beat], total: float, count: int, captions: bool) -> tuple[str, list[str]]:
    body, moves = [], []
    esc = html.escape

    def show(sel: str, start: float, end: float | None) -> None:
        moves.append(f'tl.set("{sel}",{{autoAlpha:1}},{start:.3f});')
        if end is not None and end < total - 0.01:
            moves.append(f'tl.set("{sel}",{{autoAlpha:0}},{end:.3f});')

    asked = _options(beats) if world == "dilemma" else None
    if captions:
        rows = [(b, c) for b in beats for c in _chunks(b)]
        for n, (beat, row) in enumerate(rows):
            start = 0.0 if n == 0 else row[0][1]
            end = min(rows[n + 1][1][0][1] if n + 1 < len(rows) else total, row[-1][2] + 0.7)
            name = f'<i style="background:{_voice(beat.speaker)}">{esc(beat.name)}</i>' if beat.name and count > 1 else ""
            words = " ".join(f'<b id="w3c{n}w{k}">{esc(w[0])}</b>' for k, w in enumerate(row))
            body.append(f'<div class="w3cap" id="w3c{n}">{name}<p>{words}</p></div>')
            show(f"#w3c{n}", start, end)
            if n:
                moves.append(f'tl.fromTo("#w3c{n} p",{{scale:.86}},{{scale:1,duration:.16,ease:"back.out(2.4)"}},{start:.3f});')
            for k, w in enumerate(row):
                moves.append(f'tl.set("#w3c{n}w{k}",{{color:"var(--hot)"}},{0.0 if n == 0 and k == 0 else w[1]:.3f});')
                if k + 1 < len(row):
                    moves.append(f'tl.set("#w3c{n}w{k}",{{color:"#fff"}},{row[k + 1][1]:.3f});')
    if world == "dilemma":
        opening = beats[0].headline or _short(beats[0].text, 8)
        stake = _stake(beats)
        body.append(f'<div class="w3stake" id="w3stake"><u></u>{esc(stake)}</div>')
        if opening.startswith(stake):  # do not say the same thing twice at once
            moves.append(f'tl.set("#w3stake",{{autoAlpha:0}},0);tl.set("#w3stake",{{autoAlpha:1}},{min(beats[0].end, 2.6):.3f});')
        gone = min(beats[0].end, 2.6)
        if not beats[0].image:  # an opening picture is its own hook
            body.append(f'<div class="w3hook" id="w3hook">{_marked(opening, beats[0].highlight)}</div>')
            moves.append(f'tl.set("#w3hook",{{autoAlpha:1}},0);tl.to("#w3hook",{{autoAlpha:0,y:-40,duration:.2,ease:"power2.in"}},{gone - 0.2:.3f});')
        if asked:
            last = next(b for b in reversed(beats) if "?" in b.text and _options([b]))
            split = next((w[1] for w in last.words if _bare(w[0]) in ("or", "ya", "या")), last.start + last.duration / 2)
            ask = next((w[1] for w in last.words if _bare(w[0]) == _bare(asked[0].split()[0])), last.start)
            body.append(f'<div class="w3ab"><div id="w3a"><b>A</b><span>{esc(asked[0])}</span></div><div id="w3b"><b>B</b><span>{esc(asked[1])}</span></div></div>')
            for sel, t in (("#w3a", ask), ("#w3b", split)):
                show(sel, t, None)
                moves.append(f'tl.fromTo("{sel}",{{scale:.7,rotation:{-5 if sel == "#w3a" else 5}}},{{scale:1,rotation:0,duration:.36,ease:"back.out(2)"}},{t:.3f});')
    return "\n".join(body), moves


def _voice(speaker: int) -> str:
    return _VOICES[speaker % len(_VOICES)]


def _marked(text: str, hot: str) -> str:
    key = {_bare(w) for w in (hot or max(text.split() or [""], key=_weight)).split()}
    return " ".join(f"<em>{html.escape(w)}</em>" if _bare(w) in key else html.escape(w) for w in text.split())


_CSS = """
#w3{position:absolute;inset:0;width:1080px;height:1920px;display:block}
.w3cap{position:absolute;left:70px;right:70px;top:1330px;height:240px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;visibility:hidden;opacity:0;font-family:%FONT%;text-align:center}
.w3cap p{margin:0;font-weight:800;font-size:92px;line-height:1.08;color:#fff;letter-spacing:-.01em;-webkit-text-stroke:16px #16101c;paint-order:stroke fill;text-shadow:0 10px 26px #0007}
.w3cap b{font-weight:800}
.w3cap i{font-style:normal;font-weight:700;font-size:34px;color:#1a1420;padding:6px 22px;border-radius:30px}
.w3stake{position:absolute;left:60px;top:236px;max-width:760px;background:#16101cee;color:#fff;font:700 36px/1.2 %FONT%;padding:18px 30px 18px 24px;border-radius:20px;display:flex;align-items:center;gap:18px}
.w3stake u{width:20px;height:20px;border-radius:50%;background:var(--hot);flex:none}
.w3hook{position:absolute;left:60px;right:60px;top:336px;font:800 104px/1.04 %FONT%;color:#fff;letter-spacing:-.02em;-webkit-text-stroke:18px #16101c;paint-order:stroke fill;text-wrap:balance}
.w3hook em{font-style:normal;color:var(--hot)}
.w3ab{position:absolute;left:60px;right:60px;top:336px;display:grid;grid-template-columns:1fr 1fr;gap:28px}
.w3ab div{visibility:hidden;opacity:0;background:#fff;border-radius:30px;padding:26px 28px 30px;font:800 50px/1.12 %FONT%;color:#1a1420;min-height:190px}
.w3ab b{display:grid;place-items:center;width:66px;height:66px;border-radius:18px;font-size:44px;margin-bottom:14px;background:#ff6b5e;color:#fff}
.w3ab div+div b{background:#2f7be0}
"""


@lru_cache(maxsize=1)
def _kit() -> str:
    home = Path(__file__).with_name("world_js")
    return "\n".join((home / name).read_text() for name in ("kit.js", "sets.js", "play.js"))


def _json(value: object) -> str:
    """JSON that cannot close a script tag."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def direct(world_id: str, beats: list[Beat], total: float, accent: str = "", cast: list[Member] | None = None) -> dict:
    """The whole performance as data: shots, acting, props and what the screen says."""
    world = WORLDS[world_id]
    beats = [b for b in beats if b.words] or [Beat(0, max(total, 1), [("…", 0, max(total, 1))])]
    names: dict[int, str] = {}
    for b in beats:
        names.setdefault(b.speaker, b.name)
    voices = max(names) + 1
    people = seats(world, beats, cast or []) if world_id in DESKS else []
    count = len(people) or {"ink-room": 1, "block-town": min(max(voices, 1), 3), "dilemma": min(max(voices, 2), 3)}[world_id]
    if people:  # like their voices: a line from someone there is no room for goes to the first character
        beats = [Beat(**{**b.__dict__, "speaker": b.speaker if b.speaker < count else 0}) for b in beats]
    beats = [Beat(**{**b.__dict__, "speaker": b.speaker % count, "name": people[b.speaker].name if people else b.name}) for b in beats]
    props = _props(beats) if world_id == "ink-room" else []
    shots = _shots(world_id, beats, total, props, count)
    return {
        "world": world_id, "total": round(total, 3), "hot": accent or world["accent"], "shots": shots, "props": props,
        "beats": [{"s": round(b.start, 3), "mood": _mood(b), "image": b.image, "imageKind": b.image_kind, "from": b.image_start, "board": _board(b, n == 0)} for n, b in enumerate(beats)],
        "acts": _acts(world_id, beats, shots, count, total, props),
        "cast": [wear(m) for m in people] or (cast_for([names.get(i, "") for i in range(voices)][:3], count) if world_id == "dilemma" else []),
        "set": pick_set(" ".join(b.text for b in beats)) if world_id == "dilemma" else "",
    }


def wear(member: Member) -> dict[str, str]:
    m = member.full()
    return {"character": m.character, "outfit": m.outfit, "color": m.color}


def portraits() -> str:
    """The page that draws the 3D cast for the pickers. One page draws every card, since a browser allows few 3D canvases."""
    words = [(w, 0.3 + n * 0.32, 0.58 + n * 0.32) for n, w in enumerate("Hello there, this is how I look and talk.".split())]
    home = Path(__file__).with_name("world_js")
    code = "\n".join((home / name).read_text(encoding="utf-8") for name in ("kit.js", "sets.js", "portrait.js"))
    return (f'<!doctype html><meta charset=utf-8><script src="{THREE_SRC}"></script><body><script>(() => {{\nconst FONT = {_json(FONT)};\n'
            f'const SAID = {_json(mouth(words))};\n{code}\n}})();</script></body>')


def build(world_id: str, beats: list[Beat], total: float, *, accent: str = "", captions: bool = True, cast: list[Member] | None = None) -> Page:
    data = direct(world_id, beats, total, accent, cast)
    said = [b for b in beats if b.words] or [Beat(0, max(total, 1), [("…", 0, max(total, 1))])]
    if not re.fullmatch(r"#[0-9a-fA-F]{3,8}", data["hot"]):
        data["hot"] = WORLDS[world_id]["accent"]
    if world_id in DESKS:  # captions carry the name the character has now
        people = seats(WORLDS[world_id], said, cast or [])
        said = [Beat(**{**b.__dict__, "speaker": (k := b.speaker if 0 <= b.speaker < len(people) else 0), "name": people[k].name}) for b in said]
    over, moves = _overlay(world_id, said, total, len(data["acts"]), captions)
    return Page(
        css=f'#root{{--hot:{accent and data["hot"] or WORLDS[world_id].get("caption", data["hot"])};background:{WORLDS[world_id]["bg"]}}}' + _CSS.replace("%FONT%", FONT),
        body=f'<canvas id="w3" width="{WIDTH}" height="{HEIGHT}"></canvas>\n{over}',
        head=f'<script src="{THREE_SRC}"></script>',
        script=f'(() => {{\nconst FONT = {_json(FONT)};\n{_kit()}\nplay({_json(data)}, tl);\n}})();\n' + "\n".join(moves),
        fonts=FONTS,
    )


def film(world_id: str, beats: list[Beat], total: float, cast: list[Member], *, matte: bool = False) -> Page:
    """Whoever is talking, close up in this place, for an editing style to work on (see filming.py)."""
    beats = [Beat(**{**b.__dict__, "image": "", "items": [], "stat": ""}) for b in beats]
    data = direct(world_id, beats, total, "", cast)
    count = len(data["acts"])
    data["shots"] = [{"s": round(s, 3), "e": round(e, 3), "cam": "film", "who": b.speaker if b.speaker < count else 0} for b in beats for s, e in _pieces(b, 3.2)]
    for a, b in zip(beats, beats[1:]):  # an editing style changes its framing on this frame
        if a.speaker != b.speaker:
            one, two = next((x, y) for x, y in zip(data["shots"], data["shots"][1:]) if y["s"] == round(b.start, 3))
            one["e"] = two["s"] = round(turn(a.words[-1][2], b.start) - 0.001, 3)
    data["shots"][0]["s"], data["shots"][-1]["e"] = 0.0, round(total, 3)
    data["acts"] = _acts(world_id, [Beat(**{**b.__dict__, "speaker": b.speaker if b.speaker < count else 0}) for b in beats], data["shots"], count, total, [])
    for act in data["acts"]:  # this close, hands on the face would hide the talking
        act["gest"] = [(at, {"hold": "halfS", "panic": "shrug", "think": "halfS"}.get(move, move)) for at, move in act["gest"]]
        act["gaze"] = [(0.0, "cam")]  # nobody else is in shot to look at
    data["film"] = "matte" if matte else "take"
    return Page(css=f"#root{{background:#000}}{_CSS.replace('%FONT%', FONT)}", body=f'<canvas id="w3" width="{WIDTH}" height="{HEIGHT}"></canvas>',
                head=f'<script src="{THREE_SRC}"></script>', script=f"(() => {{\nconst FONT = {_json(FONT)};\n{_kit()}\nplay({_json(data)}, tl);\n}})();\n", fonts=FONTS)


def film_face(cast: list[Member]) -> list[float]:
    return [0.5, 0.42, 0.27]
