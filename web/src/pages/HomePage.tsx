import { useCallback, useEffect, useMemo, useState } from "react";
import { ChevronDown, Clapperboard, Film, Loader2, Mic, Sparkles, Video, Wand2 } from "lucide-react";
import { api, apiForm, errorText, type Reel, type StudioStyle, type VideoMode } from "../api";
import { VideoThumb } from "../components/VideoThumb";
import { videoState, videoTitle } from "../lib/videos";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { FilePick } from "./home/FilePick";
import { StyleStrip } from "./home/StyleStrip";

const MODES: { id: VideoMode; title: string; blurb: string; icon: typeof Video; missing: string; action: string }[] = [
  { id: "talking_head", title: "Edit my video", blurb: "You, talking to camera", icon: Video, missing: "Add your video to continue", action: "Open in the editor" },
  { id: "voiceover", title: "Voice to video", blurb: "A voice note or podcast clip", icon: Mic, missing: "Add your recording to continue", action: "Open in the editor" },
  { id: "faceless", title: "Faceless", blurb: "Just an idea, Elio makes the rest", icon: Sparkles, missing: "Write your idea to continue", action: "Make this video" },
  { id: "broll", title: "B-roll story", blurb: "An idea plus your clips", icon: Film, missing: "Write your story to continue", action: "Open in the editor" },
];

const LANGUAGES = [
  { id: "", name: "Detect language" },
  { id: "en", name: "English (also Hinglish in Latin script)" },
  { id: "hi", name: "Hindi (Devanagari)" },
  { id: "es", name: "Spanish" },
  { id: "pt", name: "Portuguese" },
  { id: "fr", name: "French" },
  { id: "de", name: "German" },
];

/** What has been filled in so far. It outlives the page, so a trip to Styles doesn't lose it. */
type Draft = { mode: VideoMode; pick: string; prompt: string; source: File[]; broll: File[]; music: File[]; language: string };
const BLANK: Draft = { mode: "talking_head", pick: "", prompt: "", source: [], broll: [], music: [], language: "" };
let draft = BLANK;

export function HomePage() {
  const { openVideo, setPage, goTo, pickedStyle, setPickedStyle } = useWorkspace();
  const [all, setStyles] = useState<StudioStyle[]>([]);
  const [recent, setRecent] = useState<Reel[]>([]);
  const [mode, setMode] = useState<VideoMode>(draft.mode);
  const [pick, setPick] = useState(pickedStyle || draft.pick);
  const [prompt, setPrompt] = useState(draft.prompt);
  const [source, setSource] = useState(draft.source);
  const [broll, setBroll] = useState(draft.broll);
  const [music, setMusic] = useState(draft.music);
  const [language, setLanguage] = useState(draft.language);
  const [extras, setExtras] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { draft = { mode, pick, prompt, source, broll, music, language }; }, [mode, pick, prompt, source, broll, music, language]);

  // only styles that work with what the creator is starting from
  const styles = useMemo(() => all.filter((s) => !s.recipe || s.recipe.modes.includes(mode)), [all, mode]);
  const selected = styles.find((s) => s.id === pick) || styles[0];

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(errorText(e)));
    api<Reel[]>("/v1/studio/reels?limit=6").then(setRecent).catch(() => undefined);
  }, []);

  useEffect(() => {
    // a style chosen on the Styles page decides how to start when it can't do the current way
    if (!all.length || !pickedStyle) return;
    const modes = all.find((s) => s.id === pickedStyle)?.recipe?.modes;
    if (modes && !modes.includes(mode)) setMode(modes[0] as VideoMode);
    setPickedStyle("");
  }, [all, pickedStyle]);

  const current = MODES.find((m) => m.id === mode)!;
  const fromFile = mode === "talking_head" || mode === "voiceover";
  const ready = fromFile ? source.length > 0 : prompt.trim().length >= 3;

  function chooseMode(next: VideoMode) {
    setMode(next);
    setError("");
    if (next === "talking_head") setSource((files) => files.filter((f) => !f.type.startsWith("audio/")));
  }

  const browse = useCallback(() => setPage("styles"), [setPage]);

  async function make() {
    if (!selected || !ready || busy) return;
    setBusy(true);
    setError("");
    try {
      if (mode === "faceless") {
        const made = await api<Reel>("/v1/studio/reels", { method: "POST", body: JSON.stringify({ prompt: prompt.trim(), style: selected.id }) });
        draft = BLANK;
        openVideo(made);
        return;
      }
      const form = new FormData();
      form.append("mode", mode);
      form.append("style", selected.id);
      form.append("prompt", fromFile ? "" : prompt.trim());
      form.append("language", fromFile ? language : "");
      if (fromFile) form.append("file", source[0]);
      broll.forEach((f) => form.append("broll", f));
      if (music[0]) form.append("music", music[0]);
      const made = await apiForm<Reel>("/v1/studio/projects", form);
      draft = BLANK;
      openVideo(made);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const brollPick = (label: string, hint: string) => (
    <FilePick label={label} accept="video/*,image/*" multiple files={broll} onFiles={setBroll} hint={hint} />
  );
  const added = [fromFile && broll.length && "B-roll", music.length && "music", fromFile && language && LANGUAGES.find((l) => l.id === language)!.name.split(" ")[0]].filter(Boolean);

  return (
    <div className="page home">
      <h1>What are we making today?</h1>

      <div className="mode-grid" role="group" aria-label="What are you starting with?">
        {MODES.map((m) => (
          <button key={m.id} type="button" aria-pressed={mode === m.id} className={`mode-card ${mode === m.id ? "on" : ""}`} onClick={() => chooseMode(m.id)}>
            <m.icon size={20} strokeWidth={1.75} />
            <span><strong>{m.title}</strong><small>{m.blurb}</small></span>
          </button>
        ))}
      </div>

      <div className="panel home-create">
        {fromFile ? (
          <FilePick
            big
            label={mode === "talking_head" ? "Drop your video here, or click to choose" : "Drop your recording here, or click to choose"}
            accept={mode === "talking_head" ? "video/*" : "audio/*,video/*"}
            files={source}
            onFiles={setSource}
            hint={mode === "talking_head" ? "MP4 or MOV, up to 10 minutes" : "WAV, MP3 or M4A. From a video, Elio keeps only the sound."}
          />
        ) : (
          <div className={`home-idea ${mode === "broll" ? "with-clips" : ""}`}>
            <div className="home-prompt">
              <textarea
                aria-label="What is it about?"
                value={prompt}
                maxLength={4000}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={selected ? `What is it about? For example: ${selected.sample_prompt}` : "What is it about?"}
                onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make(); }}
              />
              {selected && !prompt && (
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setPrompt(selected.sample_prompt)}><Sparkles size={14} /> Use this example</button>
              )}
            </div>
            {mode === "broll" && brollPick("Your clips and photos", "Elio narrates over them")}
          </div>
        )}

        {mode !== "faceless" && (
          <div className="home-extras">
            <button type="button" className="btn btn-ghost btn-sm" aria-expanded={extras} onClick={() => setExtras(!extras)}>
              <ChevronDown size={15} className={extras ? "open" : ""} />
              {added.length ? `Added: ${added.join(", ")}` : fromFile ? "Add B-roll, music or a language" : "Add music"}
            </button>
            {extras && (
              <div className="home-extras-body">
                {fromFile && brollPick("B-roll", "Clips or photos to cut away to")}
                <FilePick label="Music" accept="audio/*" files={music} onFiles={setMusic} hint="Your own track, under the voice" />
                {fromFile && (
                  <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Spoken language">
                    {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                  </select>
                )}
              </div>
            )}
          </div>
        )}

        <StyleStrip styles={styles} value={selected?.id || ""} live={mode === "faceless"} onChange={setPick} onBrowse={browse} />

        {error && <div className="alert" role="alert">{error}</div>}
        <div className="home-go">
          {!ready && <span className="muted" id="home-missing">{current.missing}</span>}
          <button type="button" className="btn btn-primary btn-lg" disabled={busy || !ready || !selected} aria-describedby={ready ? undefined : "home-missing"} onClick={make}>
            {busy ? <Loader2 size={17} className="spin" /> : mode === "faceless" ? <Wand2 size={17} /> : <Clapperboard size={17} />}
            {!busy ? current.action : mode === "faceless" ? "Starting…" : "Uploading…"}
          </button>
        </div>
      </div>

      {recent.length > 0 && (
        <section className="home-recent">
          <div className="home-look-head">
            <h2 className="section-title">Continue</h2>
            <div className="home-look-nav"><button type="button" className="btn btn-ghost btn-sm" onClick={() => goTo("studio")}>All videos</button></div>
          </div>
          <div className="home-recent-row">
            {recent.map((r) => {
              const state = videoState(r);
              return (
                <button key={r.id} type="button" className="recent-card" onClick={() => openVideo(r)}>
                  <VideoThumb reel={r} />
                  <span><strong>{videoTitle(r)}</strong><small className={state.tone}>{state.label}</small></span>
                </button>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
