import { useCallback, useEffect, useMemo, useState } from "react";
import { Bot, ChevronDown, Clapperboard, Loader2, Sparkles, Video, Wand2 } from "lucide-react";
import { api, apiForm, errorText, type Reel, type StudioDoctor, type StudioStyle } from "../api";
import { VideoThumb } from "../components/VideoThumb";
import { Segmented } from "../components/ui";
import { videoState, videoTitle } from "../lib/videos";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { FilePick } from "./home/FilePick";
import { StyleStrip } from "./home/StyleStrip";

type Kind = "edit" | "host" | "world";
type From = "script" | "idea" | "voice";
const KINDS: { id: Kind; title: string; blurb: string; icon: typeof Video }[] = [
  { id: "edit", title: "Edit my video", blurb: "You, talking to camera", icon: Video },
  { id: "host", title: "Animated host", blurb: "A character says it for you", icon: Bot },
  { id: "world", title: "Animated story", blurb: "Characters act it out", icon: Clapperboard },
];
const FROMS: { id: From; label: string }[] = [
  { id: "script", label: "My script" }, { id: "idea", label: "Just an idea" }, { id: "voice", label: "My recording" },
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
type Draft = { kind: Kind; from: From; pick: string; script: string; prompt: string; source: File[]; broll: File[]; music: File[]; language: string };
const BLANK: Draft = { kind: "edit", from: "script", pick: "", script: "", prompt: "", source: [], broll: [], music: [], language: "" };
let draft = BLANK;

export function HomePage() {
  const { openVideo, setPage, goTo, pickedStyle, setPickedStyle } = useWorkspace();
  const [all, setStyles] = useState<StudioStyle[]>([]);
  const [recent, setRecent] = useState<Reel[]>([]);
  const [kind, setKind] = useState<Kind>(draft.kind);
  const [from, setFrom] = useState<From>(draft.from);
  const [script, setScript] = useState(draft.script);
  const [writer, setWriter] = useState(true);
  const [pick, setPick] = useState(pickedStyle || draft.pick);
  const [prompt, setPrompt] = useState(draft.prompt);
  const [source, setSource] = useState(draft.source);
  const [broll, setBroll] = useState(draft.broll);
  const [music, setMusic] = useState(draft.music);
  const [language, setLanguage] = useState(draft.language);
  const [extras, setExtras] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { draft = { kind, from, pick, script, prompt, source, broll, music, language }; }, [kind, from, pick, script, prompt, source, broll, music, language]);

  // only styles that work with what the creator is starting from
  const styles = useMemo(() => all.filter((s) => {
    if (s.retired) return false;
    if (!s.mine) return s.recipe?.section === kind;
    return kind === "edit" ? !!s.recipe?.modes.includes("talking_head") : kind === "world" && from === "voice" && !!s.recipe?.modes.includes("voiceover");
  }), [all, kind, from]);
  const selected = styles.find((s) => s.id === pick) || styles[0];

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(errorText(e)));
    api<StudioDoctor>("/v1/studio/doctor").then((d) => setWriter(d.writer !== false)).catch(() => undefined);
    api<Reel[]>("/v1/studio/reels?limit=6").then(setRecent).catch(() => undefined);
  }, []);

  useEffect(() => {
    // a style chosen on the Styles page decides how to start when it can't do the current way
    if (!all.length || !pickedStyle) return;
    const style = all.find((s) => s.id === pickedStyle);
    const section = style?.recipe?.section;
    if (section === "host" || section === "world" || section === "edit") setKind(section);
    else if (style?.recipe?.modes.includes("talking_head")) setKind("edit");
    else { setKind("world"); setFrom("voice"); }
    setPickedStyle("");
  }, [all, pickedStyle]);

  const fromFile = kind === "edit" || from === "voice";
  const ready = fromFile ? source.length > 0 : from === "script" ? script.trim().length >= 10 : writer && prompt.trim().length >= 3;
  const missing = kind === "edit" ? "Add your video to continue" : from === "voice" ? "Add your recording to continue" : from === "script" ? "Write your script to continue" : writer ? "Write your idea to continue" : "Connect a model, or use your own script";

  function chooseKind(next: Kind) {
    setKind(next);
    setError("");
    if (next === "edit") setSource((files) => files.filter((f) => !f.type.startsWith("audio/")));
  }

  const browse = useCallback(() => setPage("styles"), [setPage]);

  async function make() {
    if (!selected || !ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("mode", kind === "edit" ? "talking_head" : from === "voice" ? "voiceover" : "faceless");
      form.append("style", selected.id);
      if (!fromFile) form.append(from === "script" ? "script" : "prompt", (from === "script" ? script : prompt).trim());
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
  const pictures = kind === "edit" ? "Clips or photos to cut away to" : "Shown inside the scene as the story goes";
  const added = [broll.length && "pictures", music.length && "music", fromFile && language && LANGUAGES.find((l) => l.id === language)!.name.split(" ")[0]].filter(Boolean);

  return (
    <div className="page home">
      <h1>What are we making today?</h1>

      <div className="mode-grid" role="group" aria-label="What are you starting with?">
        {KINDS.map((k) => (
          <button key={k.id} type="button" aria-pressed={kind === k.id} className={`mode-card ${kind === k.id ? "on" : ""}`} onClick={() => chooseKind(k.id)}>
            <k.icon size={20} strokeWidth={1.75} />
            <span><strong>{k.title}</strong><small>{k.blurb}</small></span>
          </button>
        ))}
      </div>

      <div className="panel home-create">
        {kind !== "edit" && <Segmented label="What do you have?" options={FROMS} value={from} onChange={(f) => { setFrom(f); setError(""); }} />}
        {fromFile ? (
          <FilePick
            big
            label={kind === "edit" ? "Drop your video here, or click to choose" : "Drop your recording here, or click to choose"}
            accept={kind === "edit" ? "video/*" : "audio/*,video/*"}
            files={source}
            onFiles={setSource}
            hint={kind === "edit" ? "MP4 or MOV, up to 10 minutes. One person talking works best." : "WAV, MP3 or M4A. From a video, Elio keeps only the sound."}
          />
        ) : from === "script" ? (
          <div className="home-prompt">
            <textarea
              aria-label="Your script"
              value={script}
              maxLength={6000}
              onChange={(e) => setScript(e.target.value)}
              placeholder={(selected?.recipe?.speakers || 1) > 1 ? "Write what is said. For a conversation, start each line with a name:\nAsha: Did you save anything?\nRavi: Nothing." : "Write what is said, word for word. Each sentence becomes a moment."}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make(); }}
            />
            {selected?.sample_prompt && !script && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setScript(selected.sample_prompt)}><Sparkles size={14} /> Use this style's example</button>
            )}
          </div>
        ) : (
          <div className="home-prompt">
            <textarea aria-label="What is it about?" value={prompt} maxLength={4000} onChange={(e) => setPrompt(e.target.value)} disabled={!writer}
              placeholder="What is it about? For example: why most people never save money, told as a funny story"
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make(); }} />
            {!writer && <p className="muted">Elio needs an AI model to write for you. <button type="button" className="link-btn" onClick={() => setPage("settings")}>Connect one in Settings</button>, or paste your own script.</p>}
          </div>
        )}

        <div className="home-extras">
          <button type="button" className="btn btn-ghost btn-sm" aria-expanded={extras} onClick={() => setExtras(!extras)}>
            <ChevronDown size={15} className={extras ? "open" : ""} />
            {added.length ? `Added: ${added.join(", ")}` : fromFile ? "Add pictures, music or a language" : "Add pictures or music"}
          </button>
          {extras && (
            <div className="home-extras-body">
              {brollPick("Clips and photos", pictures)}
              <FilePick label="Music" accept="audio/*" files={music} onFiles={setMusic} hint="Your own track, under the voice" />
              {fromFile && (
                <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Spoken language">
                  {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              )}
            </div>
          )}
        </div>

        <StyleStrip styles={styles} value={selected?.id || ""} onChange={setPick} onBrowse={browse} />

        {error && <div className="alert" role="alert">{error}</div>}
        <div className="home-go">
          {!ready && <span className="muted" id="home-missing">{missing}</span>}
          <button type="button" className="btn btn-primary btn-lg" disabled={busy || !ready || !selected} aria-describedby={ready ? undefined : "home-missing"} onClick={make}>
            {busy ? <Loader2 size={17} className="spin" /> : !fromFile ? <Wand2 size={17} /> : <Clapperboard size={17} />}
            {!busy ? (kind === "edit" ? "Edit my video" : "Make this video") : fromFile ? "Uploading…" : "Starting…"}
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
