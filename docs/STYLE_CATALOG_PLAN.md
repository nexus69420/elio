# Elio style catalogue: real editing styles, not AI slop

Status: C1 built 2026-12-28 (recipes in `src/orchestrator/studio/catalog/`); C2 built 2026-12-28 (blocks in `src/orchestrator/studio/blocks/`); C3 built 2026-12-28 (Style Lab in `src/orchestrator/studio/lab.py`); C4 built 2026-12-29 (30 styles; examples in `src/orchestrator/studio/catalog/examples/`); C5–C6 proposed. Builds on `docs/EDITOR_PLAN.md` (the editor, its six layouts and the HyperFrames renderer).

## 1. The problem with "styles" today

Elio's 8 styles (`src/orchestrator/studio/styles.py`) are mostly a skin: background, fonts, an accent colour and a caption look. The editing is the same for all of them: the Director picks from six layouts in a fixed cycle. That is why output can feel generic. A real editing style is mostly **grammar**:

- what is on screen when (order of shots, how long each one lasts)
- what moves, set off by which spoken word, how fast and with which easing
- how captions, cards, B-roll and sound effects behave
- what the style never does

The look (fonts, colours) is the easy part, and it should be swappable for the creator's brand.

## 2. What already exists on GitHub (researched 2026-12-28)

| Source | Licence | What it gives us | Use it? |
| --- | --- | --- | --- |
| [justlowys/claude-video-editing-skills](https://github.com/justlowys/claude-video-editing-skills) | MIT | 39 styles, each a `STYLE.md` with one rule, the order of shots, a table of moves keyed to spoken words, pace, captions, sound, "never" rules, a swappable skin, checks, plus `scan.json` (measured shot lengths and moves) and an example render. | **The model for our format.** Re-author in our own words and names; credit it. |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) registry | Apache-2.0 | 213 blocks + 239 components (transitions, kinetic type, charts, chat/UI reveals, camera moves, carousels), each with a `registry-item.json` of tags and colour params. 13 frame presets (looks). We already render with HyperFrames. | **Yes, as building blocks.** Many are 1920×1080 and need a 9:16 layout. Keep the NOTICE. |
| HyperFrames `style-sampling` and `reverse-any-video` skills | Paid (HyperFrames Pro) | Rebuilding a video frame by frame, template episodes. Need a HeyGen account, send usage events, and re-shoot people with HeyGen. | **No.** We borrow the free idea from its docs instead: take a reference's *grammar, never its content*. |
| [Viprasol-Tech/claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) | MIT | 95 skills covering formats: podcast, news desk, wedding India, regional devotional, micro-drama, UGC ad, tutorial, lyric video, Hindi/Devanagari captions. | **As a checklist** of which formats creators need, especially Indian ones. |
| [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Apache-2.0 | Over 100 shot recipe cards with motion demos (camera, typography, transitions, UI entrances). Remotion-based. | **As a vocabulary** for camera and transition moves; port ideas, not code. |
| [MakeMyClip/editor](https://github.com/MakeMyClip/editor), [social-media-skills/video-editing-skill](https://github.com/social-media-skills/video-editing-skill), [PitterLopes/ai-reels-editor-skill](https://github.com/PitterLopes/ai-reels-editor-skill) | MIT | Talking-head clean-up: retakes, punch-ins, audio clean-up, chapters, export to Premiere/Resolve/FCP, words behind the speaker. | **Ideas for the Trim step** (retake detection, export). |
| [zhuyansen/awesome-claude-video-skills](https://github.com/zhuyansen/awesome-claude-video-skills) | list | 180 repos sorted by type and security grade. | Where to look next. |
| OpenMontage | AGPL-3.0 | Large pipeline. | **Do not copy code.** AGPL would apply to Elio. |

Nothing from these repos gets executed by Elio. We read them, re-author what we use, and write our own code.

## 3. Your saved reels: yes, they help

I measured all 14 reels in the sample folder with a small scanner (cuts, shot lengths, how still the frame is, motion, brightness, colour). They fall into clearly different families:

| Family | Example | Cuts / 10 s | Typical shot | Still share | What it tells us |
| --- | --- | --- | --- | --- | --- |
| Fast code-made promo | "I fell asleep. Claude made 50 reels" | 6.5 | 1.2 s | 0.32 | A new shot every ~1 s, dark, saturated cards |
| Workflow explainer | "50 reels ready sounds like a joke" | 5.3 | 1.8 s | 0.32 | Steps as cards, quick screen inserts |
| Bright faceless story | "48M views in 9 days" | 2.1 | 3.0 s | 0.23 | Bright, saturated, narrator-led |
| Hindi illustrated story | "Mumbai–Pune Expressway…", "Raat 1:30…" | 3.4–3.5 | 2.0–2.8 s | 0.57–0.68 | Still pictures with slow moves, punchy text |
| Talking head with burned captions | "Claude ne 1 din mein…" | 1.9 | 4.0 s | 0.0 | Handheld face, few cuts, captions do the work |
| Screen tutorial | "Sab bolte hain…" | 0.2 | 28 s | 0.69 | Long screen takes; pace comes from zooms and text |

So your reels are good **references**. Each one can become a style with measured pace targets. The "how to build videos with Claude" ones also show workflows (research, then script, then edit, then post), which feed the pipeline rather than the look.

What we must not do: copy a creator's face, voice, footage, logo, exact wording or channel name. We take the grammar and measure it; the content and the skin are the creator's own.

## 4. The design

### 4.1 A style is a recipe

New file format, one folder per style under `src/orchestrator/studio/catalog/<style-id>/`:

```yaml
id: glow-behind            # our own names
name: Word behind you
section: talking_head      # talking_head | faceless | story | tutorial | promo | addon
footage: talking head, one person to camera
fits: [makers, calm confident brands]
rule: The slow thing is behind, the fast thing is in front.
shots: [face+bigword, broll, broll, card(0.2), face+bigword, wall(0.4), broll]
moves:                     # every move is set off by something heard or seen
  - on: line_start         # line_start | word:<pick> | keyword | beat | cut
    do: bigword.blur_in    # a block action from the blocks library
    secs: 0.35
    ease: none
  - on: word:emphasis
    do: phrase.lock_from_sides
    secs: 0.18
    ease: power4.out
pace: {cuts_per_10s: [3, 6], typical_shot: [0.8, 1.6], still_share: [0.2, 0.5]}
captions: {words: [1, 3], fonts: 2, role: the caption is the design}
sound: [{on: bigword, sfx: low_hit}, {on: card, sfx: shutter}]
never: [two big words at once, text over eyes or mouth]
skin:                      # swappable for the creator's brand
  fonts: [Inter 900, Instrument Serif Italic]
  colours: {glow: "#FFFBE6", accent: "#FFDF8A"}
checks: [each move starts on its word, readable with sound off]
needs: [cutout]            # cutout | screen | photos | music
example: example.mp4       # rendered by Elio on our own sample clip
```

- The **Director** stops cycling layouts. It reads the recipe and maps the creator's transcript onto the shot order, choosing which spoken words set off each move.
- The **Editor agent** and the plain-words box edit within the recipe ("slower", "more cards"), and the reviewer checks the recipe's `never` and `checks`.
- The current 8 styles become 8 recipes, so nothing breaks.

### 4.2 Blocks library

Recipes refer to blocks, not raw code. A block is one HyperFrames sub-composition with params, timing hooks (`in`, `hit`, `out`) and a 9:16 layout. Sources:

1. Elio's own six layouts and caption looks (already built).
2. A curated set of about 40 HyperFrames registry blocks re-laid for 9:16 (kinetic type, chat reveal, bar chart, counter, camera dolly, beat freeze cut, carousels).
3. New ones the recipes need: big word behind a cutout (HyperFrames `remove-background`), picture wall, stack push, mirrored word turn, evidence wall.

Each block gets a snapshot test so a HyperFrames upgrade can't silently break a style.

### 4.3 Style Lab: learn a style from a reel

The answer to "I have so many saved videos":

1. Upload a reference reel (one you have the right to use).
2. **Scan**: cuts, shot lengths, stillness, motion, colour and caption band. A contact sheet at every cut and every big move.
3. **Read**: a vision-capable model looks at the contact sheet plus the scan and writes a *draft recipe*: the rule, shot order, moves and pace. It marks what it measured apart from what it guessed, and it is told to describe grammar only, never content.
4. **Try**: Elio renders the draft on your own footage or our sample clip.
5. **Match**: scan the result and compare it with the reference ("pace 91% match: shots a bit long in the middle"). One automatic revision pass, then you decide.
6. **Save**: it joins *My styles*, and can be shared to the team catalogue.

As built (C3): the reference video is deleted after its scan and its transcript is used only for the speaking
rate. Each value in a draft is labelled measured, estimated, seen (by a vision model) or guessed. The match
weighs editing pace (typical shot, cuts per 10 s) above footage-driven numbers (motion, stillness) and the
look, and the automatic revision moves the pace numbers at most 1.6x per pass. Try footage is Elio's sample
(a generated voice and generated colour-field clips) or any of the creator's edited videos.

This also makes the catalogue grow from the creator's own taste rather than a fixed list.

As built (C4): a recipe carries an `example` (script, drawn scenes, presenter, voice). `python -m
orchestrator.studio.examples` renders any style whose recipe or skin changed and records its pace; a test fails when an
example is stale or outside its pace. The footage is drawn in `studio/samples.py`. The examples exposed engine faults that
were fixed for every video: headlines cut mid-phrase, a figure shown over another sentence's headline, big words and split
captions over the eyes, and cards that froze after their entrance. Paces are set by hand from the families measured in
section 3; the 23 new styles are not learned from particular reels.

### 4.4 Quality gates (how we avoid slop)

- **Every move is set off by something heard or seen.** No floating animations on a timer.
- **Pace within the recipe's measured range**, checked by scanning the render.
- **Mute test:** the reviewer looks at frames with no audio and asks whether the point still lands.
- **Safe zones and faces:** no text over eyes or mouth, nothing under the Reels/Shorts UI.
- **Nothing invented:** no made-up numbers, names or screens in cards; the Director may only use what was said or given.
- **Each catalogue style ships with an example render** made by Elio itself, so what you see is what you get.

### 4.5 The catalogue in the app

- **Sections:** Talking head · Faceless & explainer · Stories (Hindi/Hinglish narrative) · Tutorials & screen · Promo & launch · Add-ons (caption packs, transitions, sound packs, grades).
- **Filter by what you have** (face video, voice only, screen recording, photos, just an idea) and by pace (calm → hyper).
- Every card plays its example on hover. "Use this style" goes into the Create hub or the open Editor.
- **Add-ons stack** on top of any style, for example "Karaoke captions + Film grade + Whoosh pack".
- **My styles** from Style Lab sit at the top.

## 5. Milestones

| # | Milestone | Done when |
| --- | --- | --- |
| C1 ✅ | Recipe format, loader and validator. The 7 current styles converted. Director reads recipes. Render scan joins the reviewer. | Old styles render the same; reviewer reports pace vs recipe. |
| C2 ✅ | Blocks library v1: our six layouts plus 10 new blocks: frames (picture wall, chat reveal, bar chart, stack push, quote card, terminal typer) and hits on a word (big word, counter, beat flash, lower third). Recipes call them with `block.<id>` moves; golden HTML and real-frame snapshot tests. The big word has no background cutout yet, and no HyperFrames registry blocks are ported yet (both later). | Blocks render in 9:16 with 0 check errors. |
| C3 ✅ | Style Lab: scan → contact sheet → draft recipe → test render → match score → save. Recipes gained `pace.line_words` and `pace.min_line` so the planner cuts at the measured pace. Tested on 3 of your reels: a hyper promo (1.21 s shots) rendered at 1.17–1.33 s, a story-explainer (2.96 s) at 3.0 s, a talking head (4.0 s) at 4.46 s, all inside their pace range. Not yet: the vision reader is built but untried without a model key; caption placement is an estimate; motion and stillness depend on the footage. | One of your saved reels becomes a working style whose render scans within its pace range. |
| C4 ✅ | First 30 catalogue styles: 6 each for talking head, faceless, stories, tutorials and promo. Add-ons moved to C5, since they stack on a style rather than being one. Each has its own rule, shot order, pace, skin and script, and an example rendered by Elio on drawn footage. | Catalogue page shows 30 playable styles. |
| C5 | Catalogue UI with sections, filters, add-on stacking and My styles. | Pick a style, make a video, swap the skin to your brand in one click. |
| C6 | Grow to 80+ styles, including Indian formats (wedding, devotional, micro-drama, Hinglish story, news desk). | |

## 6. Constraints

- Licences: MIT and Apache sources only for anything we adapt, credited in `catalog/CREDITS.md` with HyperFrames' NOTICE kept. No AGPL code.
- Never use another creator's face, voice, footage, logo, name or exact wording; the catalogue uses our own names.
- Music and SFX stay licensed or generated in code.
- No HyperFrames Pro features, HeyGen account or usage beacon required.
- Style Lab only learns from videos the creator has the right to use, and says so on upload.

## 7. The 2026-12-29 rebuild

A check of the first 30 styles on a real clip showed that most differed only in colour: 63 of their 103 recipe moves were
never read by the engine. They were replaced, not patched.

- **Edit my video (10 styles):** each has its own way of drawing the creator (`studio/looks/`). The speaker's face and
  outline are found on this computer, so captions stay off the face and graphics can go behind it.
- **Characters:** one cast of eight in one art style (`studio/cast.py`, `world2d_js/cast.js`). A creator picks one to three,
  renames them, changes outfit, colour and voice, and puts them in any of eight places (`places.js`). A changed character is
  kept for the next video. In the editor anyone can be swapped, and lines are read again when the voice changes.
- **Other art styles (8):** 3D, paper, stick, pixel and the pocket creature, each with its own characters (`studio/worlds.py`,
  `worlds2d.py`, `worlds3d.py`).
- **One editor:** every new video, animated ones included, opens in the same editor. Picking a style cuts the video again.
- **The first 30** are retired: hidden from the catalogue, still working for videos already made with them.
- **Renderer:** still HyperFrames, with three.js for the 3D stories.
- **Previews:** `python -m orchestrator.studio.examples` renders any that are out of date.

### 3D characters

A second cast in its own group, drawn in 3D: Dabbu (the box pet), Momo, Nila, Kiki, Bolt and Kabir. It works like the
drawn cast (pick, rename, recolour, voice, keep for later) with one extra to wear instead of an outfit, one or two in a
video, and two places: Desk Pet and Night Desk. The two casts never share a video (`art` in `cast.py`); switching a
video from one group to the other puts the new group's characters in and records the lines again.

Dabbu is Elio's own answer to the talking desk-pet videos people make about AI tools. It is not Anthropic's Claude Code
mascot, which is their trademark: do not ship that character, its name or a copy of it.
