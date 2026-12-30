"""Animated 2D worlds: hosts who talk to camera and illustrated stories, drawn in code (SVG and canvas).

A world gets the script as timed beats (acting.py) and fills in a page. Python decides what happens when: it cuts
beats into shots, picks the stressed words, icons, moods and captions. The JavaScript in world2d_js/ only draws:
every frame is a pure function of the timeline's time, so the renderer can seek anywhere and always gets the same picture.
All characters, places and props are Elio's own designs.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

from orchestrator.studio import icons
from orchestrator.studio.acting import Beat, Page
from orchestrator.studio.blocks.base import plays
from orchestrator.studio.cast import Member
from orchestrator.studio.cast import seats as cast_seats
from orchestrator.studio.schemas import Asset

JS_DIR = Path(__file__).with_name("world2d_js")
W, H = 1080, 1920
HINDI = "'Kohinoor Devanagari'"

PEOPLE = ["human.js", "cast.js", "rooms.js"]
SCENE = [*PEOPLE, "places.js", "scene.js"]

WORLDS: dict[str, dict[str, Any]] = {
    # ---- places: any of the cast can be in any of them (cast.py)
    "studio-host": {
        "name": "Night Studio", "tagline": "A cosy late-night set", "group": "host", "speakers": 3, "art": "2d", "place": "studio", "cast": ["nora"],
        "description": "A wooden desk, a big window over the city and a board that drops in with what is being said.",
        "sample_prompt": "Your phone is stealing two hours from you every day. I know, because I checked mine. "
                         "Here is the fix that finally worked. Put the charger in the kitchen, not next to your bed. "
                         "Buy a cheap alarm clock. Then keep one book on your pillow. The first night feels strange. "
                         "By Friday you will read 20 pages without thinking about it. Try it tonight, and tell me "
                         "what you read.",
        "bg": "#17324a", "accent": "#ffb938", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "news-host": {
        "name": "News Desk", "tagline": "Your topic as very serious news", "group": "host", "speakers": 3, "art": "2d", "place": "news", "cast": ["victor"],
        "description": "A newsroom with a picture panel, a lower third and a ticker. Great for updates, myths and funny takes.",
        "sample_prompt": "Breaking news from the kitchen tonight. A local man has opened the fridge for the 9th time. "
                         "Experts confirm that no new food has appeared. Our team asked him why. He was not hungry, he "
                         "was bored. Doctors suggest a glass of water, a short walk, and one phone call to a friend. "
                         "We will keep watching the fridge. Follow for more serious reporting.",
        "bg": "#0d1f4f", "accent": "#ff3b4e", "js": SCENE, "font": "'Futura'", "faces": ["Futura", "Avenir Next", "Kohinoor Devanagari"]},
    "kitchen-table": {
        "name": "Kitchen Table", "tagline": "Home truths over coffee", "group": "host", "speakers": 3, "art": "2d", "place": "kitchen", "cast": ["asha", "dev"],
        "description": "A warm kitchen with fruit on the table and coffee on the go. Good for food, family and money talk.",
        "sample_prompt": "Asha: Did you save anything this month?\n"
                         "Dev: I saved a seat at the cafe.\n"
                         "Asha: Be serious. Where did the money go?\n"
                         "Dev: Food delivery. 14 times.\n"
                         "Asha: Then cook two dinners a week. Just two.\n"
                         "Dev: And the rest goes in the bank?\n"
                         "Asha: The same day. Before you see it.\n"
                         "Dev: Fine. What are you cooking tonight?",
        "bg": "#e6bd84", "accent": "#c8452f", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "gaming-den": {
        "name": "The Den", "tagline": "Screens, neon and strong opinions", "group": "host", "speakers": 3, "art": "2d", "place": "den", "cast": ["dev"],
        "description": "A dark room lit by monitors, with a microphone and a glowing keyboard. Good for tech, games and hot takes.",
        "sample_prompt": "I tried five AI tools this week. Four of them wasted my time. Here is the one I kept. "
                         "It reads my messy notes and gives me a plan. Not an essay, a plan. It takes 30 seconds. "
                         "The trick is to give it one real example first. Then ask for the next step only. "
                         "Try it with your worst notes, and tell me what happened.",
        "bg": "#26264f", "accent": "#8f7bff", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "living-room": {
        "name": "Living Room", "tagline": "A relaxed chat at home", "group": "host", "speakers": 3, "art": "2d", "place": "living", "cast": ["mei", "leo"],
        "description": "A bright living room with plants and books. Good for habits, wellbeing and everyday stories.",
        "sample_prompt": "Mei: You look tired. Did you sleep?\n"
                         "Leo: I slept at three. I was on my phone.\n"
                         "Mei: Every night?\n"
                         "Leo: Only the ones that end in Y.\n"
                         "Mei: Leave it in the kitchen for 7 days.\n"
                         "Leo: What do I do before bed then?\n"
                         "Mei: Read ten pages. You will not finish them.\n"
                         "Leo: Okay. Starting tonight.",
        "bg": "#ecd3c6", "accent": "#e8645a", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "library": {
        "name": "The Library", "tagline": "Stories worth sitting down for", "group": "host", "speakers": 3, "art": "2d", "place": "library", "cast": ["theo"],
        "description": "Tall shelves, a lamp and old books. Good for history, lessons and longer stories.",
        "sample_prompt": "In 1928 a scientist went on holiday and left his dishes dirty. When he came back, something was growing on one of them. "
                         "A blue mould. Around it, the bacteria had died. Most people would have washed the dish. "
                         "He looked closer. That mould became penicillin, the first antibiotic. It has saved millions of lives. "
                         "So before you throw away a mistake, look at it once more.",
        "bg": "#5a3a2a", "accent": "#e0a02e", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "street-corner": {
        "name": "Street Corner", "tagline": "Out where people are", "group": "host", "speakers": 3, "art": "2d", "place": "street", "cast": ["zoya", "leo"],
        "description": "Shop fronts, awnings and sky. Good for opinions, local news and quick questions.",
        "sample_prompt": "Zoya: Quick question. What is one thing you stopped buying?\n"
                         "Leo: Coffee. I make it at home now.\n"
                         "Zoya: How much did that save you?\n"
                         "Leo: 60 dollars a month.\n"
                         "Zoya: And what do you do with it?\n"
                         "Leo: I buy better coffee.\n"
                         "Zoya: I should have seen that coming.",
        "bg": "#8fc7e6", "accent": "#ff7a3d", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "park-bench": {
        "name": "Park Picnic", "tagline": "Fresh air and easy talk", "group": "host", "speakers": 3, "art": "2d", "place": "park", "cast": ["zoya"],
        "description": "A picnic table by a pond, with trees and flowers. Good for travel, health and lighter topics.",
        "sample_prompt": "You do not need a gym to feel better this week. You need 20 minutes outside. Leave your phone in your pocket. "
                         "Walk slowly for the first five minutes. Then walk like you are late. On the way back, count three things you never noticed before. "
                         "That is it. Do it three times this week. Your sleep will thank you first. Where will you walk today?",
        "bg": "#9ed4ee", "accent": "#e8604f", "js": SCENE, "font": "'Avenir Next'", "faces": ["Avenir Next", "Kohinoor Devanagari"]},
    "creature-host": {
        "name": "Pocket Creature", "tagline": "Small, loud and full of facts", "group": "story", "speakers": 1,
        "description": "A fuzzy little know-it-all lives in a jacket pocket and pops out to explain things, pulling "
                       "props out as it talks. Fast, bouncy and funny.",
        "sample_prompt": "Hey! Down here, in the pocket! Want to know a secret about money? You lose it in tiny pieces. "
                         "A coffee here. A game there. A gift you forgot to return. I counted, and it was 90 dollars "
                         "a month! So do this. Every time you buy something small, write it in your phone. That is it. "
                         "No app, no maths. Next month you will be shocked. Follow me, I live here.",
        "bg": "#2b4a7f", "accent": "#ffd23e", "js": ["creature.js"], "font": "'Arial Rounded MT Bold'",
        "faces": ["Arial Rounded MT Bold", "Kohinoor Devanagari"]},
    "paper-theatre": {
        "name": "Paper Theatre", "tagline": "A story in a cut-paper stage", "group": "story", "speakers": 2,
        "description": "Layers of cut paper fold up into a village, a city, the sea or a night sky while jointed paper "
                       "puppets act out your story and the camera glides past.",
        "sample_prompt": "In a village by the mountain, there was one tree nobody would sit under. They said it ate time. "
                         "One day a boy fell asleep there with a book. When he woke up, the sun had not moved. He ran home "
                         "to tell his mother. She smiled and took out her own old book. The same tree was drawn inside. "
                         "Every night after that, they sat there together. Would you sit under it?",
        "bg": "#f3dcb4", "accent": "#e2502f", "js": ["story.js", "paper.js"], "font": "'Rockwell'",
        "faces": ["Rockwell", "Kohinoor Devanagari"]},
    "stick-fable": {
        "name": "Stick Fable", "tagline": "Simple people, big lessons", "group": "story", "speakers": 2,
        "description": "Ink figures with huge reactions walk, run, carry and drop things through richly drawn places. "
                       "Each sentence is acted out.",
        "sample_prompt": "A man carried a heavy box every day. Nobody asked him what was inside. One night the road was "
                         "dark and he fell. The box broke open. It was full of old letters he never sent. He sat down and "
                         "read every one. Then he picked up his phone and called his brother. They talked for 3 hours. "
                         "The next morning he walked to work with empty hands. What are you still carrying?",
        "bg": "#f7edd8", "accent": "#e8442e", "js": ["story.js", "stick.js"], "font": "'Marker Felt'",
        "faces": ["Marker Felt", "Kohinoor Devanagari"]},
    "pocket-arcade": {
        "name": "Pocket Arcade", "tagline": "Your lesson as a tiny game", "group": "story", "speakers": 1,
        "description": "A pixel hero runs through your idea: key words are coins, problems are monsters and numbers "
                       "become the score.",
        "sample_prompt": "Learning to save money is a game, and most people skip level 1. Level 1 is simple. Write down "
                         "what you spend for one week. Then find the monster. For me it was food delivery at night. "
                         "Beat it once and you win 40 dollars. Put that money in a separate account on the same day. "
                         "Do it again next week. After 10 weeks you have a real trip. Press start today.",
        "bg": "#5ec7f2", "accent": "#ffcf33", "js": ["story.js", "arcade.js"], "font": "'Menlo'",
        "faces": ["Menlo", "Kohinoor Devanagari"]},
}

# ------------------------------------------------------------------------------------------ reading the script

_WEAK = frozenset("a an the and or but so if then than that this these those there here i you he she it we they me him her us them "
                  "my your his its our their is are was were be been am do does did done have has had will would can could should "
                  "to of in on at by for from with without into out up down as not no yes just very really about after before when "
                  "while what why how who which one some any every all more most again next own only also too now even still get got "
                  "make made take took put keep know think say said tell going want need like thing things because inside outside under nobody somebody everybody everyone there here where "
                  "said says told asked would two first last one's let lets it's that's i'm you're i'll we'll don't didn't".split())
_WEAK_HI = frozenset("लेकिन फिर बाद जब तब अगर उस इस उसने इसने मैंने कुछ बहुत सब क्या क्यों आज एक हर रोज़ रोज देखते देखो लिए रहता रहती करता करती करते करो "
                     "lekin phir baad jab tab agar usne maine kuch bahut sab kya kyun aaj har roz dekhte dekho liye rehta karta karte karo aise sirf "
                     "है हैं था थी थे और का की के को से में पर ने यह वह ये वो एक तो भी ही कि जो हो गया गई कर रहा रही रहे नहीं मैं तुम आप हम "
                     "hai hain tha thi the aur ka ki ke ko se mein par ne yeh woh ek toh bhi hi ki jo ho gaya kar raha rahi nahi main tum aap hum".split())
_BAD = re.compile(r"\b(no|not|never|nobody|nothing|without|wrong|bad|worst|lose|loses|lost|losing|fail|failed|fails|problem|stealing|stole|steal|fell|"
                  r"fall|broke|broken|dark|afraid|scared|fear|dead|died|sad|cry|cried|angry|monster|mistake|stop|hate|tired|bored|sick|debt|"
                  r"nahi|nahin|mat|dar|galat|problem|dukh|ro|gir|toot|kho)\b|नहीं|(?<![\u0900-\u097F])मत(?![\u0900-\u097F])|डर|गलत|दुख|गिर|टूट|खोया|खो गय|रोया|रोने|रोता|रोती", re.I)
_GOOD = re.compile(r"\b(win|won|best|love|loved|happy|smile|smiled|laugh|great|good|amazing|finally|worked|free|easy|together|success|celebrate|"
                   r"khush|pyaar|jeet|accha|badhiya|mast)\b|खुश|प्यार|जीत|अच्छ|साथ", re.I)


# Everyday Hindi and Hinglish words for things the icon set only knows in English.
_SAME = {hindi: english for english, words in {
    "phone": "फोन फ़ोन मोबाइल", "moon": "रात चाँद चांद raat chaand", "money": "पैसा पैसे रुपये रुपए paisa paise rupaye rupay", "book": "किताब पढ़ाई kitab padhai",
    "time": "समय वक्त घंटे घंटा samay waqt ghante ghanta", "house": "घर मकान ghar makaan", "heart": "दिल प्यार dil pyaar", "coffee": "चाय कॉफी chai", "food": "खाना रोटी khana roti",
    "car": "गाड़ी कार gaadi gadi", "friends": "दोस्त दोस्तों dost doston yaar", "idea": "आइडिया तरीका tarika", "sun": "सूरज सुबह दिन suraj subah din", "sleep": "नींद सोना neend",
    "target": "लक्ष्य", "fire": "आग aag", "key": "चाबी chaabi", "brain": "दिमाग dimaag dimag", "win": "जीत जीता जीतना jeet jeeta", "leaf": "पेड़ पौधा ped", "question": "सवाल sawaal"}.items() for hindi in words.split()}


def _icon(word: str) -> str:
    return icons.find(word) or icons.find(_SAME.get(_bare(word), ""))


def _bare(word: str) -> str:
    return re.sub(r"[^\w\u0900-\u097F%$₹]", "", word).lower()


def _weight(word: str) -> float:
    bare = _bare(word)
    if not bare or bare in _WEAK or bare in _WEAK_HI:
        return 0
    return len(bare) + (6 if re.search(r"\d", bare) else 0) + (4 if _icon(word) else 0)


def _mood(text: str, kind: str) -> str:
    if kind == "stat":
        return "wow"
    if _BAD.search(text):
        return "worried"
    if "?" in text:
        return "curious"
    if kind == "cta" or _GOOD.search(text):
        return "happy"
    return "excited" if kind == "hook" or "!" in text else ""


def _pieces(beat: Beat) -> list[tuple[int, int]]:
    """A beat as one to four shots of about 1.5-3 seconds, cut between words and rather after a comma or a stop."""
    n = len(beat.words)
    count = min(max(1, round(beat.duration / 2.3)), max(1, n // 2))
    if count == 1:
        return [(0, n)]
    cuts, last = [], 0
    for k in range(1, count):
        ideal = beat.start + beat.duration * k / count
        options = [i for i in range(last + 2, n - 1)]
        if not options:
            break
        cut = min(options, key=lambda i: abs(beat.words[i][1] - ideal)
                  - (0.7 if re.search(r"[,;:.!?।]$", beat.words[i - 1][0]) else 0))
        cuts.append(cut)
        last = cut
    edges = [0, *cuts, n]
    return list(zip(edges, edges[1:]))


def _captions(words: list[tuple[str, float, float]], first: int) -> list[list[int]]:
    """Two to four short words at a time, never across a stop."""
    out: list[list[int]] = []
    room = 0
    for i, (word, _, _) in enumerate(words):
        fresh = not out or room + len(word) > 15 or len(out[-1]) >= 4 or re.search(r"[.!?।,;:]$", words[i - 1][0])
        if fresh:
            out.append([])
            room = 0
        out[-1].append(first + i)
        room += len(word) + 1
    if len(out) > 1 and len(out[-1]) == 1 and len(out[-2]) < 4 and not re.search(r"[.!?।]$", words[-2][0]) \
            and sum(len(words[i - first][0]) + 1 for i in out[-2] + out[-1]) < 20:
        tail = out.pop()
        out[-1] += tail
    return out


def plan(beats: list[Beat], total: float) -> dict[str, Any]:
    """Everything the drawing needs, as plain data: words, shots, captions and the icons they use."""
    words: list[list] = []
    shots: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    used: set[str] = set()
    beats = [b for b in beats if b.words]
    for n, beat in enumerate(beats):
        base = len(words)
        weights = [_weight(w[0]) for w in beat.words]
        for (word, start, end), _ in zip(beat.words, weights):
            words.append([word, round(start, 3), round(max(end, start + 0.04), 3), 0, _icon(word)])
        for a, b in _pieces(beat):
            part = beat.words[a:b]
            text = " ".join(w[0] for w in part)
            key = max(range(a, b), key=lambda i: weights[i])
            strong = sorted((i for i in range(a, b) if weights[i] > 3), key=lambda i: -weights[i])[:2]
            for i in strong or [key]:
                words[base + i][3] = 1
            number = next((i for i in range(a, b) if re.search(r"\d", beat.words[i][0])), None)
            found = next((i for i in sorted(range(a, b), key=lambda i: -weights[i]) if words[base + i][4] and weights[i] > 0), None)
            icon = words[base + found][4] if found is not None else ""
            stat = ""
            if number is not None:
                stat = beat.words[number][0].strip(".,!?;:")
            elif beat.stat and a == 0:
                stat = beat.stat
            show = ("image" if beat.image else "list" if len(beat.items) > 1 else "stat" if stat else "icon" if icon else "word")
            if beat.kind == "cta" and b == len(beat.words) and show in ("icon", "word"):
                show = "cta"
            at = number if show == "stat" and number is not None else found if show == "icon" else key
            if icon:
                used.add(icon)
            shots.append({"a": round(beat.words[a][1], 3), "b": round(beat.words[b - 1][2], 3), "w0": base + a, "w1": base + b,
                          "beat": n, "first": a == 0, "last": b == len(beat.words), "kind": beat.kind, "sp": max(0, beat.speaker),
                          "name": beat.name, "mood": beat.mood or _mood(text, beat.kind if stat or beat.kind != "stat" else ""), "bad": bool(_BAD.search(text)),
                          "show": show, "icon": icon, "stat": stat, "text": text, "key": beat.words[found if show == "icon" else key][0].strip(".,!?;:।\"“”"),
                          "at": round(beat.words[at if at is not None else a][1], 3)})
            groups += [{"i": g} for g in _captions(part, base + a)]
    if not shots:
        raise ValueError("An animated video needs a script")
    for one, two in zip(shots, shots[1:]):  # every moment belongs to a shot
        one["b"] = two["a"]
    shots[0]["a"], shots[-1]["b"] = 0.0, round(total, 3)
    for g, group in enumerate(groups):
        group["a"] = 0.0 if g == 0 else words[group["i"][0]][1]
        after = words[groups[g + 1]["i"][0]][1] if g + 1 < len(groups) else total
        group["b"] = round(min(after, words[group["i"][-1]][2] + 0.6), 3)
    info = []
    for beat in beats:
        listed = []
        for item in beat.items[:4]:
            name = next((i for i in map(_icon, item.split()) if i), "")
            if name:
                used.add(name)
            first = _bare(item.split()[0]) if item.split() else ""
            said = next((w[1] for w in beat.words if _bare(w[0]) == first and w[1] >= (listed[-1]["at"] if listed else 0)), None)
            step = beat.duration / (len(beat.items) + 1)
            listed.append({"t": item, "i": name, "at": round(said if said is not None else beat.start + step * (len(listed) + 0.6), 3)})
        info.append({"a": round(beat.start, 3), "b": round(beat.end, 3), "head": beat.headline or beat.text, "items": listed,
                     "kicker": beat.kicker, "image": bool(beat.image)})
    for info_one, info_two in zip(info, info[1:]):
        info_one["b"] = info_two["a"]
    info[-1]["b"] = round(total, 3)
    drawings = {name: re.sub(r"^<svg[^>]*>|</svg>$", "", icons.svg(name, 24)) for name in sorted(used)}
    return {"total": round(total, 3), "words": words, "shots": shots, "caps": groups, "beats": info, "icons": drawings}


def _embed(data: Any) -> str:
    """JSON that is safe inside a script element, whatever the script text says."""
    return json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _media(beats: list[Beat], total: float) -> str:
    """The creator's own photos and clips; the world moves the frame, the renderer plays what is inside."""
    out = []
    beats = [b for b in beats if b.words]
    for n, beat in enumerate(beats):
        if not beat.image:
            continue
        end = beats[n + 1].start if n + 1 < len(beats) else total
        start = 0.0 if n == 0 else beat.start
        common = (f'id="w2m{n}" class="clip w2-media" data-start="{start:.3f}" data-duration="{max(end - start, 0.1):.3f}" '
                  f'data-track-index="{3 + n % 2}" src="{html.escape(beat.image, quote=True)}"')
        el = f'<img {common} alt="" />'
        if beat.image_kind == "video":
            clip = Asset(path=beat.image, duration=beat.image_secs, begin=beat.image_start)
            el = "".join(f'<video id="w2m{n}{f"r{k}" if k else ""}" class="clip w2-media" data-start="{at:.3f}" data-duration="{secs:.3f}" data-track-index="{3 + n % 2}" '
                         f'src="{html.escape(beat.image, quote=True)}" data-media-start="{begin:g}" muted playsinline></video>'
                         for k, (at, secs, begin) in enumerate(plays(clip, start, max(end - start, 0.1))))
        out.append(f'<div class="w2-photo" id="w2p{n}">{el}</div>')
    return "".join(out)


def build(world_id: str, beats: list[Beat], total: float, *, accent: str = "", captions: bool = True,
          cast: list[Member] | None = None) -> Page:
    world = WORLDS[world_id]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent or ""):
        accent = world["accent"]
    data = plan(beats, total)
    data.update(accent=accent, captions=captions, font=f"{world['font']}, {HINDI}, sans-serif", world=world_id)
    if "place" in world:
        data.update(place=world["place"], cast=[_wear(m) for m in seats(world_id, beats, cast or [])])
    return _page(data, world["js"], world["bg"], world["faces"], _media(beats, total))


def seats(world_id: str, beats: list[Any], cast: list[Member]) -> list[Member]:
    return cast_seats(WORLDS[world_id], beats, cast)


def _wear(member: Member) -> dict[str, str]:
    m = member.full()
    return {"character": m.character, "name": m.name, "outfit": m.outfit, "color": m.color}


def portrait(member: Member, *, live: bool = False) -> str:
    """One character drawn alone, for the picker."""
    words = [(w, 0.3 + n * 0.32, 0.58 + n * 0.32) for n, w in enumerate("Hello there, this is how I look and talk.".split())]
    data = plan([Beat(0.0, 4.0, words)], 4.0)
    data.update(accent="#e8a21f", captions=False, font="sans-serif", world="portrait", wear=_wear(member), live=live)
    code = "\n".join((JS_DIR / name).read_text(encoding="utf-8") for name in ["kit.js", *PEOPLE, "portrait.js"])
    return ("<!doctype html><meta charset=utf-8><style>*{margin:0}html,body{height:100%;overflow:hidden}svg{display:block;width:100%;height:100%}</style>"
            f"<body><script>(function () {{\nconst D = {_embed(data)};\n{code}\n}})();</script></body>")


def _page(data: dict[str, Any], files: list[str], bg: str, faces: list[str], media: str = "") -> Page:
    code = "\n".join((JS_DIR / name).read_text(encoding="utf-8") for name in ["kit.js", *files])
    css = f"""
      #w2 {{ position: absolute; inset: 0; overflow: hidden; background: {bg}; }}
      #w2 > svg, #w2 > canvas, #w2 .w2-layer {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; overflow: hidden; }}
      #w2 text, #w2cap {{ font-family: {data["font"]}; }}
      .w2-photo {{ position: absolute; left: 0; top: 0; overflow: hidden; display: none; background: #111; }}
      .w2-media {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
      #w2cap {{ position: absolute; left: 90px; width: 840px; display: flex; flex-wrap: wrap; justify-content: center;
                align-items: center; gap: 0 20px; text-align: center; font-weight: 800; line-height: 1.12; }}
      #w2cap span {{ display: inline-block; }}"""
    body = (f'<div id="w2"><div id="w2back" class="w2-layer"></div>{media}'
            f'<div id="w2front" class="w2-layer"></div><div id="w2cap"></div></div>')
    script = f"(function () {{\nconst D = {_embed(data)};\n{code}\nrun();\n}})();"
    return Page(css=css, body=body, script=script, fonts=list(faces))


# One person talking to their own camera: stand-in footage to show what a talking-head look does.
PRESENTERS = ("asha", "dev", "mei", "theo")


def presenter(who: str, words: list[tuple[str, float, float]], total: float, *, screen: str = "") -> Page:
    """A webcam-style shot of one person saying `words`. `screen` swaps the room for a flat colour and changes nothing else."""
    if who not in PRESENTERS:
        raise ValueError(f"Unknown presenter: {who}")
    if screen and not re.fullmatch(r"#[0-9a-fA-F]{6}", screen):
        raise ValueError("The screen colour must look like #00ff00")
    beats: list[Beat] = []
    said: list[tuple[str, float, float]] = []
    for word in words or [("m", 0.0, max(total, 0.1))]:
        said.append(tuple(word))
        if re.search(r"[.!?।]$", word[0]):
            beats.append(Beat(said[0][1], said[-1][2], said))
            said = []
    if said:
        beats.append(Beat(said[0][1], said[-1][2], said))
    data = plan(beats, total)
    data.update(accent="#e8a21f", captions=False, font=f"Avenir Next, {HINDI}, sans-serif", world="presenter", who=who, wear=_wear(Member(character=who)), screen=bool(screen))
    return _page(data, [*PEOPLE, "people.js"], screen or "#d8c8b0", [])


def presenter_face(who: str) -> list[float]:
    """Where the face is: centre x, centre y and height (chin to hairline), as fractions of the frame."""
    if who not in PRESENTERS:
        raise ValueError(f"Unknown presenter: {who}")
    return [0.5, 0.396, 0.25]
