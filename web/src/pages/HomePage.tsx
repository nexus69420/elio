import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Clapperboard, Film, Loader2, Mic, Sparkles, Upload, Video, Wand2 } from "lucide-react";
import { API, api, apiForm, apiText, errorText, Reel, StudioStyle, VideoMode } from "../api";
import { useWorkspace } from "../workspace/WorkspaceContext";

export const STUDIO_FOCUS_KEY = "elio.studio.focus";
export const EDITOR_FOCUS_KEY = "elio.editor.focus";
export const STYLE_PICK_KEY = "elio.style.pick";

const MODES: { id: VideoMode; title: string; blurb: string; icon: typeof Video }[] = [
  { id: "talking_head", title: "Edit my video", blurb: "Your talking head: cuts, captions, zooms, cards, split screens, B-roll.", icon: Video },
  { id: "voiceover", title: "Voice to video", blurb: "A voice note or podcast clip becomes a faceless video timed to you.", icon: Mic },
  { id: "faceless", title: "Faceless from a prompt", blurb: "Elio writes, voices and animates the whole reel from one idea.", icon: Sparkles },
  { id: "broll", title: "B-roll story", blurb: "A prompt plus your clips and photos: narrated, cut and captioned.", icon: Film },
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

function FilePick({ label, accept, multiple, files, onFiles, hint }: {
  label: string; accept: string; multiple?: boolean; files: File[]; onFiles: (f: File[]) => void; hint?: string;
}) {
  const [over, setOver] = useState(false);
  return (
    <label
      className={`dropzone ${over ? "over" : ""} ${files.length ? "has" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const list = Array.from(e.dataTransfer.files);
        onFiles(multiple ? [...files, ...list] : list.slice(0, 1));
      }}
    >
      <input
        type="file"
        accept={accept}
        multiple={multiple}
        onChange={(e) => {
          const list = Array.from(e.target.files || []);
          onFiles(multiple ? [...files, ...list] : list.slice(0, 1));
          e.target.value = "";
        }}
      />
      <Upload size={16} />
      <div>
        <strong>{label}</strong>
        <span className="muted">
          {files.length ? files.map((f) => f.name).join(", ") : hint || "Drop a file here or click to choose"}
        </span>
      </div>
      {files.length > 0 && (
        <button type="button" className="dz-clear" onClick={(e) => { e.preventDefault(); onFiles([]); }}>
          Clear
        </button>
      )}
    </label>
  );
}
const PREVIEW_W = 252;
const SCALE = PREVIEW_W / 1080;

/** A style's example as Elio rendered it; it plays (muted) while its card is the selected one. */
function ExampleClip({ style, playing }: { style: StudioStyle; playing: boolean }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    if (playing) v.play().catch(() => undefined);
    else v.pause();
  }, [playing]);
  return (
    <div className="style-preview" style={{ background: style.bg }}>
      <video ref={ref} src={API + style.example!.video} poster={API + style.example!.poster} muted loop playsInline preload="none" />
    </div>
  );
}

/** Live, looping preview of a style: the real composition template with sample text. */
function StylePreview({ style, live }: { style: StudioStyle; live: boolean }) {
  const [html, setHtml] = useState("");
  useEffect(() => {
    if (!live || html) return;
    let cancelled = false;
    apiText(`/v1/studio/styles/${style.id}/preview`)
      .then((h) => !cancelled && setHtml(h))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [live, style.id, html]);
  return (
    <div className="style-preview" style={{ background: style.bg }}>
      {live && html ? (
        <iframe
          title={`${style.name} preview`}
          srcDoc={html}
          sandbox="allow-scripts"
          tabIndex={-1}
          style={{ width: 1080, height: 1920, transform: `scale(${SCALE})` }}
        />
      ) : (
        <div className="style-poster" style={{ color: style.accent }}>
          {style.name}
        </div>
      )}
    </div>
  );
}

export function HomePage() {
  const { setPage } = useWorkspace();
  const [all, setStyles] = useState<StudioStyle[]>([]);
  const [index, setIndex] = useState(0);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<Reel[]>([]);
  const [mode, setMode] = useState<VideoMode>("talking_head");
  const [source, setSource] = useState<File[]>([]);
  const [broll, setBroll] = useState<File[]>([]);
  const [music, setMusic] = useState<File[]>([]);
  const [language, setLanguage] = useState("");
  const track = useRef<HTMLDivElement>(null);
  const [pick, setPick] = useState(() => sessionStorage.getItem(STYLE_PICK_KEY) || "");

  // only styles that work with what the creator is starting from
  const styles = useMemo(() => all.filter((s) => !s.recipe || s.recipe.modes.includes(mode)), [all, mode]);

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(String(e.message || e)));
    api<Reel[]>("/v1/studio/reels?limit=6").then(setRecent).catch(() => undefined);
  }, []);

  const selected = styles[index];

  useEffect(() => {
    // keep the chosen style (from the Styles page, or the last card) when the list changes with the mode
    if (!all.length) return;
    const chosen = all.find((s) => s.id === pick);
    if (chosen?.recipe && !chosen.recipe.modes.includes(mode) && sessionStorage.getItem(STYLE_PICK_KEY)) {
      setMode(chosen.recipe.modes[0] as VideoMode);
      return;
    }
    sessionStorage.removeItem(STYLE_PICK_KEY);
    const i = Math.max(0, styles.findIndex((s) => s.id === pick));
    setIndex(i);
    const card = track.current?.children[i] as HTMLElement | undefined;
    card?.scrollIntoView({ inline: "center", block: "nearest" });
  }, [all, styles]);

  const go = useCallback(
    (next: number) => {
      if (!styles.length) return;
      const i = (next + styles.length) % styles.length;
      setIndex(i);
      setPick(styles[i].id);
      const card = track.current?.children[i] as HTMLElement | undefined;
      card?.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
    },
    [styles]
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "TEXTAREA" || tag === "INPUT") return;
      if (e.key === "ArrowRight") go(index + 1);
      if (e.key === "ArrowLeft") go(index - 1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index]);

  async function make() {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      if (mode === "faceless") {
        if (prompt.trim().length < 3) return;
        const reel = await api<Reel>("/v1/studio/reels", {
          method: "POST",
          body: JSON.stringify({ prompt: prompt.trim(), style: selected.id }),
        });
        sessionStorage.setItem(STUDIO_FOCUS_KEY, reel.id);
        setPage("studio");
        return;
      }
      const form = new FormData();
      form.append("mode", mode);
      form.append("style", selected.id);
      form.append("prompt", prompt.trim());
      form.append("language", language);
      if (source[0]) form.append("file", source[0]);
      broll.forEach((f) => form.append("broll", f));
      if (music[0]) form.append("music", music[0]);
      const reel = await apiForm<Reel>("/v1/studio/projects", form);
      sessionStorage.setItem(EDITOR_FOCUS_KEY, reel.id);
      setPage("editor");
    } catch (e: any) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const ready =
    mode === "faceless" ? prompt.trim().length >= 3
    : mode === "broll" ? prompt.trim().length >= 3
    : source.length > 0;

  function openReel(r: Reel) {
    if (r.mode && r.mode !== "faceless") {
      sessionStorage.setItem(EDITOR_FOCUS_KEY, r.id);
      setPage("editor");
      return;
    }
    sessionStorage.setItem(STUDIO_FOCUS_KEY, r.id);
    setPage("studio");
  }

  return (
    <div className="page home">
      <div className="home-hero">
        <h1>What are we making today?</h1>
        <p>Start from your footage, your voice, or just an idea. Then pick a look: every style below plays live.</p>
      </div>

      <div className="mode-grid" role="tablist" aria-label="What are you starting with?">
        {MODES.map((m) => (
          <button
            key={m.id}
            type="button"
            role="tab"
            aria-selected={mode === m.id}
            className={`mode-card ${mode === m.id ? "on" : ""}`}
            onClick={() => setMode(m.id)}
          >
            <m.icon size={20} />
            <strong>{m.title}</strong>
            <span>{m.blurb}</span>
          </button>
        ))}
      </div>

      <div className="carousel">
        <button type="button" className="carousel-arrow left" onClick={() => go(index - 1)} aria-label="Previous style">
          <ChevronLeft size={20} />
        </button>
        <div className="carousel-track" ref={track}>
          {styles.map((s, i) => (
            <button
              key={s.id}
              type="button"
              className={`style-card ${i === index ? "on" : ""}`}
              onClick={() => go(i)}
              style={{ ["--accent" as any]: s.accent }}
            >
              {s.example && mode !== "faceless" ? (
                <ExampleClip style={s} playing={i === index} />
              ) : (
                <StylePreview style={s} live={Math.abs(i - index) <= 2} />
              )}
              <div className="style-card-meta">
                <strong>{s.name}</strong>
                <span>{s.tagline}</span>
              </div>
            </button>
          ))}
          {!styles.length && !error && (
            <div className="empty">
              <Loader2 size={16} className="spin" /> Loading styles…
            </div>
          )}
        </div>
        <button type="button" className="carousel-arrow right" onClick={() => go(index + 1)} aria-label="Next style">
          <ChevronRight size={20} />
        </button>
      </div>

      {selected && (
        <div className="panel home-compose" style={{ ["--accent" as any]: selected.accent }}>
          <div className="home-compose-head">
            <span className="style-dot" style={{ background: selected.accent }} />
            <div>
              <strong>{selected.name}</strong>
              <p className="muted">{selected.description}</p>
            </div>
          </div>
          {(mode === "talking_head" || mode === "voiceover") && (
            <div className="compose-files">
              <FilePick
                label={mode === "talking_head" ? "Your video" : "Your voice recording"}
                accept={mode === "talking_head" ? "video/*" : "audio/*,video/*"}
                files={source}
                onFiles={setSource}
                hint={mode === "talking_head" ? "MP4 or MOV, up to 10 minutes. Stays on this computer." : "WAV, MP3 or M4A (or a video: we keep the sound)."}
              />
              <div className="compose-row">
                <FilePick label="B-roll (optional)" accept="video/*,image/*" multiple files={broll} onFiles={setBroll} hint="Clips or photos to cut away to" />
                <FilePick label="Music (optional)" accept="audio/*" files={music} onFiles={setMusic} hint="Your own track; it sits under your voice" />
              </div>
              <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Language">
                {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
              </select>
            </div>
          )}
          {(mode === "faceless" || mode === "broll") && (
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder={`What is it about? e.g. ${selected.sample_prompt}`}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make();
              }}
            />
          )}
          {mode === "broll" && (
            <div className="compose-row">
              <FilePick label="Your B-roll" accept="video/*,image/*" multiple files={broll} onFiles={setBroll} hint="Clips and photos; Elio narrates over them" />
              <FilePick label="Music (optional)" accept="audio/*" files={music} onFiles={setMusic} />
            </div>
          )}
          <div className="home-compose-actions">
            {(mode === "faceless" || mode === "broll") && (
              <button type="button" className="btn btn-secondary" onClick={() => setPrompt(selected.sample_prompt)}>
                <Sparkles size={15} /> Try the sample idea
              </button>
            )}
            <button type="button" className="btn btn-primary" disabled={busy || !ready} onClick={make}>
              {busy ? <Loader2 size={15} className="spin" /> : mode === "faceless" ? <Wand2 size={15} /> : <Clapperboard size={15} />}
              {busy && mode !== "faceless" ? " Uploading…" : mode === "faceless" ? " Make this reel" : " Open in the editor"}
            </button>
          </div>
          {error && <div className="alert">{error}</div>}
        </div>
      )}

      {recent.length > 0 && (
        <div className="home-recent">
          <h3>Recent videos</h3>
          <div className="home-recent-row">
            {recent.map((r) => (
              <button key={r.id} type="button" className="recent-card" onClick={() => openReel(r)}>
                <strong>{r.storyboard?.title || r.prompt}</strong>
                <span className="muted">
                  {all.find((s) => s.id === r.style)?.name || r.style} · {r.status}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
