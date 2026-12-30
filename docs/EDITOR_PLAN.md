# Elio Studio — one place for every kind of short video

Status: building · 2026-12-28 · branch `feat/studio`

## 0. Scope: every kind of video, one editor

| You start with | Elio makes | Path |
|---|---|---|
| **Your talking-head video** | trimmed, captioned, zoomed, with cards, split screens, picture-in-picture, B-roll cutaways, grade, music, SFX | upload → transcribe → cut → storyboard (6 layouts) → design → render |
| **A voice recording** | a faceless video timed to your voice: explainer cards + B-roll | upload audio → same editor, layouts B-roll / explainer |
| **Just a prompt** | a fully generated faceless reel (script, voice, motion design) | existing Studio pipeline, 7+ designs |
| **A prompt + your B-roll clips/photos** | a narrated B-roll story: generated script + voice over your clips, cards in between | script → TTS → same editor |

Every path ends in the same place: a reviewed render, a post kit and Publish/Schedule. Designs are grouped in sections (talking head, faceless, B-roll, add-ons), and every design works in every mode, because the cards, captions and colours come from the style pack.

## 1. What we looked at

**contentcreatoros.online ("Content Creator OS 4.0")**: a paid kit (₹1,999 once) that installs into Claude, ChatGPT, Codex or Antigravity. You drop in *your own* talking-head video or a voice recording. A local studio opens in the browser, the chat AI does the editing work, and the user directs from the studio. Its 7 steps:

| Step | What the user does |
|---|---|
| 1 Style | Picks from 82 looks: 23 talking-head, 23 faceless, 21 add-ons, 7 extras; shelves for 9:16 and 16:9; filters by niche. |
| 2 Style Lab | Main colour, the style's layouts (A–F), "full motion graphics" vs "simple: you, captions, zooms", up to 3 add-ons (hook, map flight, photo ring). |
| 3 Trim | The word-level transcript: tap a word to cut it, pauses are auto-removed, and a multi-track timeline shows Lines / Captions / Zooms / Effects / Music / Notes. |
| 4 Storyboard | Every line gets a layout letter (A Face · B Screen only · C Split · D Screen + you · E Explainer · F Face + pop-in), a camera move, a card, a zoom word, and a one-line *why*. One tap swaps a layout, with a live preview. |
| 5 Design & Sound | Colour grade presets (Night green, Clean, Creator punch, Warm, Cool tech, Film, Vivid), caption look, music, about 11 sound effects. |
| 6 Prototype | A fast low-res render after approval. |
| 7 Final | A full-quality render plus a **post kit**: title, caption, hashtags and covers ready to paste. |

Each step also has a box for describing a change in plain words; the AI then applies that change. Nothing renders until the user approves.

**The reel (52 s, a promo for that tool):** it walks through the same story. A wall of 80+ style cards → "pick one style + one colour" → "editing your video in exactly that style" → motion graphics, sound effects and captions "all generated" → the storyboard with 6 layouts → a timeline where you "drag, split, cut" → a comment-to-DM call to action. The visual language: dark blue glow, glassy floating cards, 3D card walls, word-by-word captions low in the frame.

## 2. Where Elio stands vs that

| Capability | Elio today | Gap |
|---|---|---|
| Faceless text → reel | ✅ 7 styles, TTS, captions, HyperFrames render | — |
| **Your own footage** (talking head / voice) | ❌ | the core of the revamp |
| Transcript-based trim (cut words, kill pauses) | ❌ | new |
| Per-line storyboard with layouts | partial (scenes, not layouts) | layouts A–F, swap per line |
| Live preview, no render | ✅ iframe preview of the composition | needs footage plus edits |
| Timeline | ❌ | new (read-mostly first, then drag/split) |
| Colour grade, music, SFX | ❌ | new |
| Prototype vs final render | single render | 2 quality tiers |
| Post kit | partial (caption + hashtags at publish) | title, covers, copy buttons |
| Posting / scheduling | ✅ YouTube + Instagram + Celery ETA | **ahead of them** |
| Agent crew with editable prompts | ✅ | ahead of them |
| Works *inside* Claude/ChatGPT | ❌ | MCP server |

Elio already does the parts they don't: posting and scheduling, a reviewer, and the crew. The revamp adds the part they do best, which is **editing your own footage**.

## 3. Key technical finding

HyperFrames, the engine we already ship, handles footage natively:

- `<video class="clip" data-start data-duration data-media-start>`: each kept segment of the raw clip is one element with its own in-point, so **a cut list maps directly to HTML**. Jump cuts are free.
- Zooms and push-ins are GSAP `scale`/`x`/`y` on the footage wrapper (deterministic). Colour grade is a CSS `filter` stack per preset (or an FFmpeg LUT pre-pass for the final).
- `hyperframes transcribe video.mp4 --model small --json` gives **word-level timestamps**, with whisper bundled and no extra Python dependency. Hinglish/Hindi works with the `small`/`medium` multilingual models.
- Render flags `--crf`/`--video-bitrate` and `--gpu` (VideoToolbox) give us the prototype (540p, fast) vs final (1080×1920) tiers.

So no new rendering stack is needed: one engine, an edit model on top, and a studio UI.

## 4. The edit model (single source of truth)

A new `Edit` record lives next to `Reel`. Both the UI and the agents edit **only this JSON**, and the composition is regenerated from it every time.

```
Edit
  source: {path, kind: video|audio, duration, width, height, fps}
  words: [{i, text, start, end, cut: bool}]            # from transcribe
  cuts:  derived → kept segments [{media_start, start, duration}]
  lines: [{id, word_span, layout: A–F, camera: hold|push_in|pull_out|pan,
           card: {kind, text, value}?, zoom_words: [i], why}]
  style_id, color: accent, intensity: full|simple, addons: [≤3]
  grade: preset id, caption: {preset, words_per_group, position}
  music: {track, volume, duck: true}, sfx: [{t, kind}]
  notes: [{t, text}]                                   # plain-words change requests
  stage: style|lab|trim|storyboard|design|prototype|final
```

Pause removal: drop any gap between kept words longer than `max_pause` (default 0.35 s) plus filler words (um, uh, matlab, basically…), which the user can toggle.

## 5. Layouts (per line, per style)

Every style declares which of the six it supports:

- **A Face**: footage full-frame and bold captions.
- **B Screen only**: a B-roll image, screen recording or generated card fills the frame while the voice continues.
- **C Split**: a card or screen on top, the face below.
- **D Screen + you**: the screen fills the frame, with the face in a rounded corner bubble.
- **E Explainer**: a full-screen animated list, numbers or comparison (re-uses today's faceless scene builder).
- **F Face + pop-in**: the face plus a card, logo or number that pops in.

A voice-only upload simply has no A/C/D/F, so every line becomes B or E. That makes it the existing faceless path, which unifies both modes.

## 6. Studio UI (replaces the current Studio page)

A left rail with 7 steps and locks, like their flow, but in Elio's own look:

1. **Style**: the Home carousel becomes the full style shelf (face / faceless / add-ons tabs, 9:16 | 16:9, niche filter), plus "Same as my references", which analyses uploaded reference reels into a style.
2. **Lab**: colour swatches, the style's layout cards, the intensity toggle, add-ons.
3. **Trim**: a live preview, a click-to-cut transcript, and the multi-track timeline (Lines, Captions, Zooms, SFX, Music, Notes). The first version is click/scrub; drag-split comes in E4.
4. **Storyboard**: line cards with A–F buttons, a camera select, a card select, zoom-word chips and the *why*. Each card has "Play this line".
5. **Design & Sound**: grade thumbnails rendered on the user's own frame, caption presets, music, SFX density.
6. **Prototype**: a fast render, a reviewer report, approve.
7. **Final**: a full render, the **post kit** (title, caption, hashtags, 3 cover frames, copy buttons), and **Publish / Schedule** (the existing panel).

Every step has a bottom bar: *"Anything to change? (plain words)"*. The **Editor agent** turns that into an edit-model patch and the preview updates. The preview is always the HyperFrames HTML in an iframe pointing at the source video, so changes show instantly with no render.

## 7. Agents (the crew grows)

| Agent | Job |
|---|---|
| Transcriber | `hyperframes transcribe` → words, language detect |
| **Cutter** (new) | filler/pause removal, picks the best take, proposes cuts |
| Director | splits into lines, picks a layout/camera/card/zoom per line + *why* |
| Scene builder | builds the B/E cards (existing Claude Agent SDK builder) |
| **Editor** (new) | applies plain-words change requests to the edit model |
| Captioner | caption groups, position kept off the face |
| **Sound designer** (new) | music pick, ducking, SFX on beats |
| Reviewer | checks + critique (existing) |
| **Packager** (new) | post kit: title, caption, hashtags, covers |
| Publisher / Analyst | existing / planned |

## 8. "Inside your AI" — Elio MCP server

Add `mcp_servers/elio_studio_server.py` exposing `studio_open(video_path)`, `edit_get`, `edit_patch`, `render(prototype|final)`, `post_kit` and `publish`. Then in Claude Code, Claude Desktop or Codex, *"edit my video with Elio"* opens the local studio and the chat AI can act as the editor with no Elio API key needed. That matches their core idea, while Elio still runs standalone with its own crew.

## 9. Milestones

| # | Slice | Done when |
|---|---|---|
| **E1** | Upload + transcribe + trim | Upload an MP4 → word transcript → auto pause/filler removal → click words to cut → live preview of the cut footage with captions → render. A real talking-head reel out. |
| **E2** | Storyboard + layouts | A–F layouts for 3 styles (one per family), a Director agent that assigns them, per-line swap with live preview. |
| **E3** | Design & Sound + post kit | 6 grade presets, caption presets, music with ducking, an SFX set, the 2-tier render, the post kit and covers, wired into Publish. |
| **E4** | Timeline editing + Editor agent | A drag/split/delete timeline and the plain-words change box on every step. |
| **E5** | Style library + references + MCP | Grow to ~20 styles (face + faceless + add-ons), "Same as my references", and the MCP server. |

E1 is the foundation, and every later slice edits the same model.

**Status, 30 December 2026.** E1 to E4 are built. The editor has undo and redo, split / join / cut / bring back on the timeline, draggable line edges, clip start points, caption place and size, six music tracks made in code (`music.py`), copies and downloads. Videos Elio reads aloud have a Script step instead of Trim: lines can be typed, added, moved, repeated or removed, then recorded again (`PUT /reels/{id}/script`). An idea is turned into a script the creator reads first (`POST /studio/script`), with a length and a language.
Not built: the MCP server (section 8), wide 16:9 videos, and music that dips under the voice (it plays about 18 dB below it instead).

## 10. Decisions and constraints

- **Original styles only.** We don't copy Content Creator OS's style names, layouts' artwork or branding. We take the workflow ideas (style → trim → storyboard → design → prototype → final), which are common editing concepts.
- **Music/SFX must be licensed.** We ship only assets we generate or that carry clear free-use licences, plus "bring your own".
- **Local-first.** Footage stays on the machine; only the LLM prompts (transcript text) leave it.
- **Upload limits:** MP4/MOV/WAV/MP3, up to ~3 min and 1080p for E1.
