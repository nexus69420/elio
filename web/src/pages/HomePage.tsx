import { useCallback, useEffect, useMemo, useState } from "react";
import { Box, ChevronDown, Clapperboard, Loader2, Shapes, Sparkles, Type, Users, Video, Wand2 } from "lucide-react";
import { api, apiForm, errorText, type Art, type CastMember, type Reel, type StudioDoctor, type StudioStyle } from "../api";
import { artOf, asMember, exampleFor, namesIn, takeCast, useCast } from "../components/cast/cast";
import { CastPicker } from "../components/cast/CastPicker";
import { MusicPicker } from "../components/MusicPicker";
import { VideoThumb } from "../components/VideoThumb";
import { Segmented } from "../components/ui";
import { videoState, videoTitle } from "../lib/videos";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { FilePick } from "./home/FilePick";
import { StyleStrip } from "./home/StyleStrip";

type Kind = "edit" | "host" | "cast3d" | "motion" | "world";
type From = "script" | "idea" | "voice";
const KINDS: { id: Kind; title: string; blurb: string; icon: typeof Video }[] = [
  { id: "edit", title: "Edit my video", blurb: "You on camera", icon: Video },
  { id: "host", title: "Characters", blurb: "The drawn cast", icon: Users },
  { id: "cast3d", title: "3D characters", blurb: "A desk pet and co", icon: Box },
  { id: "motion", title: "Motion graphics", blurb: "Type, diagrams, chats", icon: Type },
  { id: "world", title: "Other art styles", blurb: "Paper, stick, pixel", icon: Shapes },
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

const LENGTHS = [15, 30, 45, 60, 90];
const WRITE_IN = [{ id: "", name: "Language of my idea" }, { id: "english", name: "English" }, { id: "hinglish", name: "Hinglish" }, { id: "hindi", name: "Hindi" }];

/** What has been filled in so far. It outlives the page, so a trip to Styles doesn't lose it. */
type Draft = { kind: Kind; from: From; pick: string; cut: string; script: string; prompt: string; source: File[]; broll: File[]; music: File[]; track: string; seconds: number; tongue: string; language: string; casts: Record<Art, CastMember[]> };
const BLANK: Draft = { kind: "edit", from: "script", pick: "", cut: "", script: "", prompt: "", source: [], broll: [], music: [], track: "", seconds: 30, tongue: "", language: "", casts: { "2d": [], "3d": [] } };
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
  const [cut, setCut] = useState(draft.cut); // an editing style on the characters; "" = the scene as it is
  const [prompt, setPrompt] = useState(draft.prompt);
  const [source, setSource] = useState(draft.source);
  const [broll, setBroll] = useState(draft.broll);
  const [music, setMusic] = useState(draft.music);
  const [track, setTrack] = useState(draft.track);
  const [seconds, setSeconds] = useState(draft.seconds);
  const [tongue, setTongue] = useState(draft.tongue);
  const [written, setWritten] = useState<{ before: string } | null>(null); // Elio just wrote the script; what was there before
  const [language, setLanguage] = useState(draft.language);
  const { cast: castList, reload: reloadCast } = useCast();
  const [casts, setCasts] = useState(() => { const sent = takeCast(); return sent ? { ...draft.casts, [sent[0].art || "2d"]: sent } : draft.casts; });
  const art = artOf(kind);
  const cast = art ? casts[art] : [];
  const [extras, setExtras] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => { draft = { kind, from, pick, cut, script, prompt, source, broll, music, track, seconds, tongue, language, casts }; }, [kind, from, pick, cut, script, prompt, source, broll, music, track, seconds, tongue, language, casts]);
  useEffect(() => {
    if (!castList) return;
    const first = (a: Art) => [asMember(castList.characters.find((c) => !c.mine && c.art === a)!)];
    setCasts((now) => ({ "2d": now["2d"].length ? now["2d"] : first("2d"), "3d": now["3d"].length ? now["3d"] : first("3d") }));
  }, [castList]);

  // only styles that work with what the creator is starting from
  const styles = useMemo(() => all.filter((s) => {
    if (s.retired) return false;
    if (!s.mine) return s.recipe?.section === kind;
    return kind === "edit" ? !!s.recipe?.modes.includes("talking_head") : kind === "world" && from === "voice" && !!s.recipe?.modes.includes("voiceover");
  }), [all, kind, from]);
  const selected = styles.find((s) => s.id === pick) || styles[0];
  const cuts = useMemo(() => all.filter((s) => !s.retired && !s.mine && s.recipe?.section === "edit" && s.recipe.kind === "look"), [all]);
  const cutting = art && cuts.some((s) => s.id === cut) ? cut : "";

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
    if (section === "host" || section === "cast3d" || section === "motion" || section === "world" || section === "edit") setKind(section);
    else if (style?.recipe?.modes.includes("talking_head")) setKind("edit");
    else { setKind("world"); setFrom("voice"); }
    setPickedStyle("");
  }, [all, pickedStyle]);

  const idea = kind !== "edit" && from === "idea";
  const fromFile = kind === "edit" || from === "voice";
  const ready = fromFile ? source.length > 0 : from === "script" ? script.trim().length >= 10 : writer && prompt.trim().length >= 3;
  const missing = kind === "edit" ? "Add your video to continue" : from === "voice" ? "Add your recording to continue" : from === "script" ? "Write your script to continue" : writer ? "Write your idea to continue" : "Connect a model, or use your own script";

  function chooseKind(next: Kind) {
    setKind(next);
    setError("");
    if (next === "edit") setSource((files) => files.filter((f) => !f.type.startsWith("audio/")));
  }

  const browse = useCallback(() => setPage("styles"), [setPage]);

  /** An idea becomes a script to read and change; nothing is made until the creator says so. */
  async function write() {
    if (!selected || !ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const made = await api<{ title: string; script: string }>("/v1/studio/script", {
        method: "POST", body: JSON.stringify({ idea: prompt.trim(), style: selected.id, seconds, language: tongue, names: art ? cast.map((m) => m.name) : [] }),
      });
      setWritten({ before: script.trim() });
      setScript(made.script);
      setFrom("script");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function make() {
    if (!selected || !ready || busy) return;
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("mode", kind === "edit" ? "talking_head" : from === "voice" ? "voiceover" : "faceless");
      form.append("style", cutting || selected.id);
      if (cutting) form.append("place", selected.id);
      if (!fromFile) form.append("script", script.trim());
      form.append("language", fromFile ? language : "");
      if (art) form.append("cast", JSON.stringify(cast));
      if (fromFile) form.append("file", source[0]);
      broll.forEach((f) => form.append("broll", f));
      if (music[0]) form.append("music", music[0]);
      else if (track) form.append("track", track);
      const made = await apiForm<Reel>("/v1/studio/projects", form);
      draft = { ...BLANK, casts }; // the same people are ready for the next video
      openVideo(made);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const names = namesIn(script);
  const example = art && cast.length ? exampleFor(cast, selected?.sample_prompt || "", styles.map((s) => s.sample_prompt)) : selected?.sample_prompt || "";
  const placeholder = cast.length > 1
    ? `Start each line with who says it:\n${cast[0].name}: Did you save anything?\n${cast[1].name}: Nothing.`
    : !art && (selected?.recipe?.speakers || 1) > 1 ? "Write what is said. For a conversation, start each line with a name:\nAsha: Did you save anything?\nRavi: Nothing."
    : "Write what is said, word for word. Each sentence becomes a moment.";
  const strangers = names.filter((n) => !cast.some((m) => m.name.toLowerCase() === n.toLowerCase()));
  const most = (art && castList?.most[art]) || 1;
  const castNote = !art || fromFile || from !== "script" || !script.trim() ? ""
    : cast.length > 1 && names.length < 2 ? `Only one person speaks so far. Start lines with ${cast.map((m) => `"${m.name}:"`).join(" or ")} to share them out.`
    : names.length > most ? `Up to ${most === 2 ? "two" : "three"} characters fit in one video, so some of these lines go to the ones that are there.`
    : strangers.length ? `${strangers.join(" and ")} ${strangers.length > 1 ? "are" : "is"} in your script but not picked, so Elio finds them a character.` : "";

  const brollPick = (label: string, hint: string) => (
    <FilePick label={label} accept="video/*,image/*" multiple files={broll} onFiles={setBroll} hint={hint} />
  );
  const pictures = kind === "edit" ? "Clips or photos to cut away to" : cutting ? "Clips or photos to cut away to" : "Shown inside the scene as the story goes";
  const added = [broll.length && "pictures", (music.length || track) && "music", fromFile && language && LANGUAGES.find((l) => l.id === language)!.name.split(" ")[0]].filter(Boolean);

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
        {art && <CastPicker key={art} cast={castList} art={art} value={cast} onChange={(m) => setCasts((now) => ({ ...now, [art]: m }))} onReload={reloadCast} />}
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
              placeholder={placeholder}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make(); }}
            />
            {example && !script && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setScript(example)}><Sparkles size={14} /> {art ? "Use an example" : "Use this style's example"}</button>
            )}
            {written && script && (
              <p className="muted home-note">Elio wrote this, about {Math.round(script.replace(/^[^\s:][^:\n]{0,24}:/gm, "").split(/\s+/).filter(Boolean).length / 2.9)} seconds long. Check any facts and numbers, and change what you like, before you make the video.
                {written.before && <> <button type="button" className="link-btn" onClick={() => { setScript(written.before); setWritten(null); }}>Bring back my earlier script</button></>}</p>
            )}
            {castNote && <p className="muted home-note">{castNote}</p>}
          </div>
        ) : (
          <div className="home-prompt">
            <textarea aria-label="What is it about?" value={prompt} maxLength={4000} onChange={(e) => setPrompt(e.target.value)} disabled={!writer}
              placeholder="What is it about? For example: why most people never save money, told as a funny story"
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) write(); }} />
            <div className="home-ask">
              <label>Length <select value={seconds} onChange={(e) => setSeconds(parseInt(e.target.value, 10))}>{LENGTHS.map((n) => <option key={n} value={n}>About {n} seconds</option>)}</select></label>
              <label>Language <select value={tongue} onChange={(e) => setTongue(e.target.value)}>{WRITE_IN.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
            </div>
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
              <FilePick label="Your own music" accept="audio/*" files={music} onFiles={(f) => { setMusic(f); if (f.length) setTrack(""); }} hint="A track you have the right to use" />
              {fromFile && (
                <select value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Spoken language">
                  {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              )}
              <div className="home-music">
                <span className="home-extras-label">Music under the voice</span>
                <MusicPicker value={track} onPick={(id) => { setTrack(id); if (id) setMusic([]); }} />
              </div>
            </div>
          )}
        </div>

        <StyleStrip title={art ? "Where are they?" : undefined} styles={styles} value={selected?.id || ""} onChange={setPick} onBrowse={browse} keys={!cutting} />
        {art && (
          <div className="home-cut">
            <Segmented label="How is it edited?" options={[{ id: "scene", label: "Acted out in the scene" }, { id: "cut", label: "Cut in an editing style" }]} value={cutting ? "cut" : "scene"} onChange={(v) => setCut(v === "cut" ? cuts[0]?.id || "" : "")} />
            {cutting && <p className="muted home-note">Elio films {cast.length > 1 ? "your characters" : cast[0]?.name || "your character"} talking there, then edits it like a video of a person. The examples show a real speaker.</p>}
          </div>
        )}
        {cutting && <StyleStrip title="Editing style" styles={cuts} value={cutting} onChange={setCut} onBrowse={browse} />}

        {error && <div className="alert" role="alert">{error}</div>}
        <div className="home-go">
          {!ready && <span className="muted" id="home-missing">{missing}</span>}
          <button type="button" className="btn btn-primary btn-lg" disabled={busy || !ready || !selected} aria-describedby={ready ? undefined : "home-missing"} onClick={idea ? write : make}>
            {busy ? <Loader2 size={17} className="spin" /> : !fromFile ? <Wand2 size={17} /> : <Clapperboard size={17} />}
            {!busy ? (kind === "edit" ? "Edit my video" : idea ? "Write the script" : "Make this video") : idea ? "Writing…" : fromFile ? "Uploading…" : "Starting…"}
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
