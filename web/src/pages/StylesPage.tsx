import { useEffect, useMemo, useRef, useState } from "react";
import { Search, Volume2, VolumeX, X } from "lucide-react";
import { API, api, type Art, errorText, type Character, StudioStyle } from "../api";
import { artOf, asMember, sendCastHome, useCast } from "../components/cast/cast";
import { CharacterDialog } from "../components/cast/CharacterDialog";
import { Portrait } from "../components/cast/Portrait";
import { Dialog, EmptyState, Segmented } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { StylesHead } from "./styles/StylesHead";

const GROUPS = [
  { id: "edit", label: "Edit my video", about: "For a video of you talking. Elio cuts it, frames you, and adds the graphics and captions." },
  { id: "host", label: "Characters", about: "One cast in one art style. Pick one to three, rename and dress them, then choose where they are." },
  { id: "cast3d", label: "3D characters", about: "A small 3D cast, box pet included. Pick one or two, rename and recolour them, then choose where they are." },
  { id: "motion", label: "Motion graphics", about: "No characters: big moving type, drawn explanations and told-in-messages stories." },
  { id: "world", label: "Other art styles", about: "Paper, stick, pixel and 3D story worlds, each with its own characters." },
];
const groupOf = (s: StudioStyle) => (s.mine ? "mine" : s.recipe?.section || "");
const NEEDS: Record<string, string> = { edit: "Needs a video of you", host: "Needs a script or a recording", cast3d: "Needs a script or a recording", motion: "Needs a script or a recording", world: "Needs a script or a recording" };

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
      <span className="muted">{style.mine || style.recipe?.section === "edit" ? style.recipe?.rule : style.tagline}</span>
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
            {style.example.footage && <span className="cat-footage">{style.example.footage}</span>}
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
            {recipe.kind !== "world" && <><dt>Pace</dt><dd>{recipe.pace.label}, a change every {recipe.pace.shot[0]} to {recipe.pace.shot[1]} seconds</dd></>}
            {recipe.speakers > 1 && <><dt>Characters</dt><dd>Up to {recipe.speakers}. Start a line with a name, like "Asha: Hello", to give it to someone.</dd></>}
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

/** The cast behind a group of places. */
function CastShelf({ art, onUse }: { art: Art; onUse: () => void }) {
  const { cast, reload } = useCast();
  const [open, setOpen] = useState<Character | null>(null);
  const [hover, setHover] = useState("");
  return (
    <>
      <div className="cast-shelf">
        {cast?.characters.filter((c) => c.art === art).map((c) => (
          <button key={c.id} type="button" onClick={() => setOpen(c)} onMouseEnter={() => setHover(c.id)} onMouseLeave={() => setHover("")}>
            <Portrait who={c} live={hover === c.id && !calm()} />
            <strong>{c.name}</strong>
            <span className="muted">{c.about}</span>
          </button>
        ))}
      </div>
      <h3>Places</h3>
      {open && cast && <CharacterDialog cast={cast} member={asMember(open)} action={(n) => `Make a video with ${n}`} onKept={reload} onClose={() => setOpen(null)}
        onUse={(m) => { sendCastHome([m]); onUse(); }} />}
    </>
  );
}

export function StylesPage() {
  const { setPage, setPickedStyle } = useWorkspace();
  const [styles, setStyles] = useState<StudioStyle[] | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<StudioStyle | null>(null);
  const [group, setGroup] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(errorText(e)));
  }, []);

  const offered = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    return (styles || []).filter((s) => {
      if (s.retired) return false;
      const text = [s.name, s.tagline, s.description, ...(s.recipe?.fits || [])].join(" ").toLowerCase();
      return words.every((w) => text.includes(w));
    });
  }, [styles, query]);
  const mine = !!styles?.some((s) => s.mine);
  const groups = [...(mine ? [{ id: "mine", label: "My styles", about: "Learned in Style Lab from reels you gave Elio." }] : []), ...GROUPS]
    .filter((g) => !group || g.id === group)
    .map((g) => ({ ...g, styles: offered.filter((s) => groupOf(s) === g.id) }))
    .filter((g) => g.styles.length);

  function clear() {
    setGroup("");
    setQuery("");
  }

  return (
    <div className="page">
      <StylesHead tab="styles" />
      <div className="cat-filters">
        <Segmented label="Kind of style" options={[{ id: "", label: "All" }, ...GROUPS, ...(mine ? [{ id: "mine", label: "My styles" }] : [])]} value={group} onChange={setGroup} />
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
      {styles && (groups.length ? groups.map((g) => (
        <section key={g.id} className="cat-group">
          <h2>{g.label}</h2>
          <p className="muted">{g.about}{NEEDS[g.id] && <span className="cat-needs">{NEEDS[g.id]}</span>}</p>
          {artOf(g.id) && !query && <CastShelf art={artOf(g.id)!} onUse={() => { setPickedStyle(g.styles[0].id); setPage("home"); }} />}
          <div className="cat-grid">{g.styles.map((s) => <StyleCard key={s.id} style={s} onOpen={() => setOpen(s)} />)}</div>
        </section>
      )) : (
        <EmptyState icon={Search} title="No styles match" actions={<button type="button" className="btn btn-secondary" onClick={clear}>Clear filters</button>}>
          Try another word, or teach Elio the look you want in Style Lab.
        </EmptyState>
      ))}
      {open && <StyleDetail style={open} onClose={() => setOpen(null)} onUse={() => { setPickedStyle(open.id); setPage("home"); }} />}
    </div>
  );
}
