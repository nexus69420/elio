# Elio Studio plan: code-made short video, end to end

Drafted 21 December 2026. **Status: proposed.** This changes Elio's direction. The [product plan](../ELIO_PRODUCT_PLAN.md) currently makes Gmail/Calendar the next release. Adopting this plan replaces that milestone order. The conversational foundation work stays.

## Goal

A single place for creators who publish Reels and YouTube Shorts. From a sentence, or from their own analytics, Elio researches, scripts, builds every frame as code, voices it, captions it in the creator's style, renders it, and asks for approval. It then schedules and posts, and learns from the results.

"Every frame is code" means no paid AI-video generation credits. Visuals come from HTML/CSS/JS, WebGL/Three.js and reusable assets that coding agents write and direct. Video models are an optional add-on.

### What the 14 reference reels showed

| Style family | What defines it | Build difficulty |
|---|---|---|
| **Kinetic type / tutorial** | Dark brand palette, numbered steps, big type, UI cards, "Comment X" call-to-action, progress bar | Low |
| **Mascot + floating UI** | One or two stylized 3D characters react while UI panels tell the story (dashboards, "50 ready", approve prompts); highlighted word-by-word captions | Medium (characters are reusable assets, not generated per video) |
| **Documentary** | Archival photos, paper textures, title cards, slow pans, a single 3D prop | Low–medium |
| **3D dialogue story series** | Several recurring characters, sets, dialogue subtitles (Hinglish/Devanagari), cliffhanger or "A or B?" ending, Part 2 | High: needs a character/set library, posing, lip-sync |
| **Real footage + captions** | Talking head and screen recordings, cut and captioned in a saved style | Medium |

Common traits: 1080×1920, 28–125 s, cuts every 1–3 s in fast styles, a hook in the first 2 s, word-timed captions, and a comment-keyword call-to-action.

The loop the reels describe: **research past results → script from winners → style sheet → build in code → voice + captions → self-check against rules → batch → one approval → schedule/post → learn.**

## User journeys (acceptance targets)

1. **One reel from a sentence.** "In this town, the sky opens one door a day" + a style pack → a previewable 1080×1920 MP4 with voice and captions in under 10 minutes. Then approve, change ("shorter scene 3", "punchier hook"), or reject.
2. **Style from references.** Drop 1–3 reference videos → Elio produces a reusable `style_sheet` (fonts, palette, caption treatment, transitions, zoom, sound, pacing) and a sample reel that matches it.
3. **Edit my footage.** Upload raw footage → cut, captioned, zoomed and sound-designed in a saved style.
4. **Batch and approve.** "Make 20 more like my top 3 last week" → a review grid of 20 reels. Approve all, approve some, or send notes on individual reels.
5. **Schedule and post.** Approved reels go onto a calendar per channel (YouTube Shorts, Instagram Reels) with title, caption, hashtags and thumbnail. Elio posts at the set time and reports success or failure.
6. **Learn.** Elio pulls views/retention/engagement for posted reels, ranks them, explains what worked, and feeds that into the next scripts.
7. **Series.** A recurring cast, setting and running plot ("Part 2 tomorrow") with continuity between episodes.

## How it maps onto Elio today

| Need | Reuse from Elio | New work |
|---|---|---|
| Chat to direct work | Chat UI, follow-ups, streaming, modes | Studio views: reel preview, review grid, calendar, style packs |
| Multi-agent pipeline | LangGraph plan → specialists → review → synthesize (`graph/`), agent profiles and presets (`runtime_agents.py`) | A video pipeline graph with new specialist roles (below) |
| Background jobs | Celery + Redis (`worker.py`) | Separate render queue/worker pool; Celery beat for schedules (none exists today) |
| Approvals | `hitl/queue.py`, approve/modify/reject UI | Per-reel and batch approval; approval that is required before any post |
| Tools/connectors | Tool registry, MCP bridge, local code execution | Render, TTS, transcription, FFmpeg, media analysis, YouTube/Instagram connectors |
| Persistence | Postgres tasks/approvals/audit (`db_models.py`) | Projects, reels, scenes, assets, style packs, schedules, posts, metrics |
| Diagnostics | Traces, costs, transcripts | Render time/cost per reel; QA rule results |
| Models | Ollama, OpenRouter, Anthropic, OpenAI-compatible | Coding-agent backends for scene code (below) |

Foundation gaps from the product plan that this needs first: an ordered progress timeline, cancellation, approval that is enforced *before* external writes (posting), and idempotent retries so a crash never double-posts. Also fix the known macOS worker issue (Celery prefork with `spawn`), which needs `--pool=solo` or a thread pool today.

## Architecture

### Production pipeline (a new LangGraph graph)

```
brief ─► research ─► script ─► storyboard ─► [voice] ─► scene builder ─► render ─► QA ─┬─► approval ─► schedule/post
            ▲                                    ▲                                 │
            │                                    └──── fix loop (failed rules) ◄───┘
         analytics
```

| Agent | Responsibility | Output |
|---|---|---|
| **Researcher** | Rank the channel's recent reels; find trends in the niche; pick angles | Ranked insights, angle list |
| **Scriptwriter** | Hook + beats + call-to-action in the creator's voice; dialogue for story formats | `script.json` with per-line timing targets |
| **Director / storyboard** | Split into shots (about one new shot per 1–3 s), choose camera moves, layouts, assets | `storyboard.json` (shots, durations, assets, transitions) |
| **Voice** | Text-to-speech per line or character; word timestamps | Audio + word timing |
| **Scene builder (coding agent)** | Write each shot as HyperFrames/HTML/Three.js code using the style pack and asset library | Scene source files |
| **Renderer** | Deterministic frame render + FFmpeg mux, music/SFX, loudness normalization | MP4 + thumbnail |
| **QA reviewer** | Check frames and timeline against rules (safe areas, caption sync, contrast, pacing, length, brand) by sampling rendered frames | Pass/fail list; fix requests |
| **Publisher** | Title, caption, hashtags, chapters; platform upload and scheduling | Post records |

The scene builder is where "Claude Code / Codex support" lives. Put it behind a `CoderBackend` interface with three implementations:

1. Elio's own LLM loop with file and render tools (works with any configured model).
2. **Claude Agent SDK** (Claude Code as a library) for higher-quality code with self-correction.
3. **Codex CLI** in non-interactive mode.

All three run inside a sandboxed per-reel project folder, and each run has budgets.

### Data model (new tables)

`Project` (channel/brand) · `StylePack` (style sheet + templates + fonts + palette + caption preset + rules) · `Asset` (characters, sets, props, music, SFX, fonts, with license notes) · `Series` (cast, setting, continuity notes) · `Reel` (brief, script, storyboard, status, versions) · `Scene` (code, duration, render cache key) · `Render` (file, duration, cost) · `ChannelConnection` (platform, account, tokens, scopes) · `ScheduledPost` (reel, channel, time, idempotency key, state) · `PostMetrics` (snapshots over time).

Media lives on local disk under `data/studio/` (S3-compatible storage later). Each scene is cached by a hash of its code, assets and style, so editing one scene re-renders only that scene.

### Technology choices

| Concern | Proposed | Notes |
|---|---|---|
| 2D/kinetic render | **HyperFrames** (HeyGen, Apache 2.0) | HTML/CSS/JS → deterministic MP4 via headless browser; built for coding agents; no per-render or headcount license terms |
| Alternative renderer | Remotion | React-based and mature; free only for individuals/companies with ≤3 people, otherwise a paid company license |
| 3D | Three.js / React Three Fiber scenes rendered inside the same browser pipeline | glTF characters/sets from an asset library; animation clips and blend shapes for expressions/visemes |
| Editing/muxing | FFmpeg | Cuts, concat, audio mix, loudness, encode presets per platform |
| Captions | Whisper (faster-whisper) word timestamps | Caption presets from the style pack (karaoke, keyword highlight, Devanagari fonts) |
| Voice | Pluggable TTS: a local open-source model first, an optional cloud provider for quality | Must handle Hindi/Hinglish; evaluate before choosing |
| Reference download | yt-dlp (optional) | Only for media the user has the right to use; files can also be uploaded directly |
| Scheduling | Celery beat + `ScheduledPost` table | Elio tracks platform rate limits itself |

### Platform posting constraints (verify before building, as these change)

- **Instagram Reels**: Instagram API content publishing needs a professional (Business/Creator) account. Meta's docs list a rolling 24-hour cap per account, but two of its pages disagree (50 or 100 posts). Containers expire after 24 hours. The API has no native scheduling, so Elio publishes at the scheduled time and should check `content_publishing_limit` first.
- **YouTube Shorts**: `videos.insert` with `status.publishAt` on a private video. Uploads from an **unverified API project are forced private** until the project passes Google's compliance audit, which also gates extra quota. Budget time for that audit before public posting works.
- **TikTok**: the Content Posting API requires app review. Treat it as later work.
- Never post without an approval record, and store an idempotency key per post so a retried job cannot double-post.

## Milestones

Each milestone ends with a demo of the journeys it covers, using real renders checked in the browser.

### S0: foundation for media work
- Ordered progress timeline and cancellation (from the product plan's Milestone 1).
- Approval enforced before external writes; idempotent job retries.
- Render worker queue separate from chat work; worker pool that works on macOS.
- Studio storage layout, media serving endpoint and in-app video player.

**Done when:** a dummy "render" job shows progress, can be cancelled, survives an API restart, and its MP4 plays in the UI.

### S1: one reel from a sentence (journey 1)
- Script → storyboard → TTS → captions → HyperFrames scenes → FFmpeg render.
- One built-in style pack: **kinetic type / UI cards** (the easiest family).
- Reel preview with approve / modify / reject; modify re-renders only the changed scenes.
- QA agent with a starter rule set (safe areas, caption sync, duration, contrast, shot length).

**Done when:** 5 different prompts each produce a watchable 30–60 s vertical reel without manual fixes, and a "change scene 2" request re-renders only scene 2.

### S2: style packs from references (journeys 2–3)
- Reference analysis: shot-cut detection, frame sampling, palette/font/caption extraction, pacing, transcript structure → `style_sheet` and editable templates.
- Raw footage mode: transcribe, cut silences and filler, punch-in zooms, captions, music/SFX in the style.
- Two more built-in packs: **documentary** and **real footage + captions**.

**Done when:** given 3 references of one style, a blind side-by-side shows the generated reel follows the reference style closely, and a 2-minute raw clip becomes a captioned Short.

### S3: schedule and post (journey 5)
- YouTube connector (OAuth, upload, `publishAt`, title/description/tags, thumbnail).
- Instagram connector (Instagram Login or Facebook Login for Business, Reels container → publish, caption).
- Content calendar UI; Celery beat scheduler; rate-limit tracking; failure notifications and retry.

**Done when:** an approved reel posts privately/unlisted to a test YouTube channel and to a test Instagram account at the scheduled time, exactly once, with the result visible in Elio. Public YouTube posting depends on the API audit.

### S4: analytics loop and batches (journeys 4 and 6)
- Pull post metrics (YouTube Analytics API, Instagram insights) on a schedule; ranking and "why it worked" reports.
- Batch generation (N reels from top performers) with a concurrency budget and a cost/time estimate up front.
- Review grid: approve all / some, notes per reel, bulk schedule into open calendar slots.

**Done when:** "make 10 like my top 3" produces 10 distinct reels with one approval screen, and they are spread over the calendar within platform limits.

### S5: characters and story series (journey 7)
- Asset library: rigged glTF characters, sets, props, expression/viseme blend shapes, lip-sync from TTS timing.
- **Mascot + floating UI** pack, then **3D dialogue story** pack (multi-character dialogue, cliffhanger/A-B endings).
- Series bible: cast, look, voice per character, continuity across episodes.

**Done when:** a 3-episode series with 2–3 recurring characters renders with consistent looks and voices, readable lip-sync, and episode-to-episode continuity.

### S6: editor
- Timeline view of shots, voice, captions and music; drag to retime; per-shot chat edits.
- Version history per reel; compare versions.

## Risks

| Risk | Mitigation |
|---|---|
| Render time/cost on a laptop | Scene-level caching, low-res previews, render queue concurrency limits, optional cloud render later |
| LLM-written scene code breaks or looks generic | Templates and components per style pack; the agent fills and directs rather than writing from zero; QA fix loop with a retry budget |
| 3D story quality (acting, lip-sync) | Start with the asset-library approach and stylized characters; ship 3D story last |
| Platform API approval (YouTube audit, Meta app review, TikTok review) | Start reviews early in S3; test with private/unlisted posts and test accounts |
| Copying others' work | References inform *style*; scripts, characters and assets must be original or licensed. Track asset licenses |
| Automated-posting policy and spam limits | Human approval for every post or batch; respect per-account limits; no engagement automation |
| Hindi/Hinglish voice and caption quality | Evaluate TTS voices and Devanagari caption rendering in S1/S2 before committing |

## Decisions needed from the owner

1. **Direction:** does this replace the Gmail/Calendar release, or run alongside it?
2. **Audience:** your own channels first (single workspace), or a product for other creators from the start (accounts, billing, hosting)?
3. **Coding-agent backend:** default to the Claude Agent SDK, Elio's built-in loop, or Codex? This affects cost and which subscriptions are needed.
4. **First style pack:** kinetic type/UI cards (fastest), or mascot + UI (closer to the strongest references)?
5. **Voice:** local-only TTS, or a paid cloud voice for quality? Which languages first (English, Hindi, Hinglish)?
6. **Platforms:** YouTube Shorts + Instagram Reels first, with TikTok later?
