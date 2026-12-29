import { useEffect, useMemo, useRef, useState } from "react";
import { Search, Volume2, VolumeX, X } from "lucide-react";
import { API, api, errorText, StudioStyle } from "../api";
import { Dialog, EmptyState, Segmented } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { StylesHead } from "./styles/StylesHead";

const STARTS = [
  { id: "", label: "All" },
  { id: "talking_head", label: "My video" },
  { id: "voiceover", label: "My voice" },
  { id: "faceless", label: "Just an idea" },
  { id: "broll", label: "My B-roll" },
];
const SECTIONS = ["talking_head", "faceless", "story", "tutorial", "promo"];

const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function StyleCard({ style, onOpen }: { style: StudioStyle; onOpen: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const play = () => { if (!calm()) video.current?.play().catch(() => undefined); };
  const stop = () => {
    if (!video.current || video.current.paused) return;
    video.current.pause();
    video.current.load(); // back to the poster
  };
  return (
    <button type="button" className="cat-card" onClick={onOpen} onMouseEnter={play} onMouseLeave={stop} onFocus={play} onBlur={stop}>
      <div className="cat-media" style={{ background: style.bg }}>
        {style.example ? (
          <video ref={video} src={API + style.example.video} poster={API + style.example.poster} muted loop playsInline preload="none" tabIndex={-1} />
        ) : (
          <div className="cat-poster" style={{ color: style.accent }}>{style.name}</div>
        )}
      </div>
      <strong>{style.name}</strong>
      <span className="muted">{style.tagline}</span>
    </button>
  );
}

function StyleDetail({ style, onClose, onUse }: { style: StudioStyle; onClose: () => void; onUse: () => void }) {
  const [muted, setMuted] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const recipe = style.recipe;
  useEffect(() => {
    const v = video.current;
    if (!v) return;
    let open = true;
    v.play().catch(() => {
      if (!open) return;
      setMuted(true); // the browser refused sound: play silently, the button turns it on
      v.muted = true;
      v.play().catch(() => undefined);
    });
    return () => { open = false; };
  }, []);
  return (
    <Dialog label={style.name} onClose={onClose} className="dialog cat-detail">
      <button type="button" className="icon-btn cat-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
      <div className="cat-player" style={{ background: style.bg }}>
        {style.example ? (
          <>
            <video ref={video} src={API + style.example.video} poster={API + style.example.poster} loop playsInline muted={muted} />
            <button type="button" className="cat-mute" onClick={() => setMuted((m) => !m)} aria-label={muted ? "Turn sound on" : "Turn sound off"}>
              {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>
          </>
        ) : (
          <div className="cat-poster" style={{ color: style.accent }}>{style.name}</div>
        )}
      </div>
      <div className="cat-info">
        <h2>{style.name}</h2>
        <p>{style.description}</p>
        {recipe && (
          <dl>
            <dt>How it edits</dt>
            <dd>{recipe.rule}</dd>
            <dt>Pace</dt>
            <dd>{recipe.pace.label}, a change every {recipe.pace.shot[0]} to {recipe.pace.shot[1]} seconds</dd>
            <dt>You bring</dt>
            <dd>{recipe.footage}</dd>
            {recipe.fits.length > 0 && <><dt>Good for</dt><dd>{recipe.fits.join(", ")}</dd></>}
            {recipe.never.length > 0 && <><dt>Avoids</dt><dd>{recipe.never.join(", ")}</dd></>}
          </dl>
        )}
        <button type="button" className="btn btn-primary btn-lg" onClick={onUse}>Use this style</button>
      </div>
    </Dialog>
  );
}

export function StylesPage() {
  const { setPage, setPickedStyle } = useWorkspace();
  const [styles, setStyles] = useState<StudioStyle[] | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<StudioStyle | null>(null);
  const [start, setStart] = useState("");
  const [kind, setKind] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(errorText(e)));
  }, []);

  const kinds = useMemo(() => {
    const names = new Map((styles || []).map((s) => [s.recipe?.section, s.recipe?.section_name]));
    return SECTIONS.filter((id) => names.has(id)).map((id) => ({ id, name: names.get(id) }));
  }, [styles]);

  const shown = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    return (styles || [])
      .filter((s) => {
        if (start && s.recipe && !s.recipe.modes.includes(start)) return false;
        if (kind === "mine" ? !s.mine : kind && s.recipe?.section !== kind) return false;
        const text = [s.name, s.tagline, s.description, s.recipe?.section_name, ...(s.recipe?.fits || [])].join(" ").toLowerCase();
        return words.every((w) => text.includes(w));
      })
      .sort((a, b) => Number(!!b.mine) - Number(!!a.mine));
  }, [styles, start, kind, query]);

  function clear() {
    setStart("");
    setKind("");
    setQuery("");
  }

  return (
    <div className="page">
      <StylesHead tab="styles" />
      <div className="cat-filters">
        <Segmented label="What you start from" options={STARTS} value={start} onChange={setStart} />
        <select value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Kind of video">
          <option value="">Every kind</option>
          {styles?.some((s) => s.mine) && <option value="mine">My styles</option>}
          {kinds.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
        </select>
        <label className="cat-search">
          <Search size={15} />
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search styles" aria-label="Search styles" />
        </label>
      </div>
      {error && <div className="alert">{error}</div>}
      {!styles && !error && (
        <div className="cat-grid" aria-label="Loading styles">
          {Array.from({ length: 12 }, (_, i) => <div key={i} className="cat-media skeleton" />)}
        </div>
      )}
      {styles && (shown.length ? (
        <div className="cat-grid">{shown.map((s) => <StyleCard key={s.id} style={s} onOpen={() => setOpen(s)} />)}</div>
      ) : (
        <EmptyState icon={Search} title="No styles match" actions={<button type="button" className="btn btn-secondary" onClick={clear}>Clear filters</button>}>
          Try another word, or teach Elio the look you want in Style Lab.
        </EmptyState>
      ))}
      {open && <StyleDetail style={open} onClose={() => setOpen(null)} onUse={() => { setPickedStyle(open.id); setPage("home"); }} />}
    </div>
  );
}
