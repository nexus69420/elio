import { useEffect, useRef, useState } from "react";
import { FlaskConical, Loader2, Volume2, VolumeX, Wand2, X } from "lucide-react";
import { API, api, errorText, StudioStyle } from "../api";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { STYLE_PICK_KEY } from "./HomePage";

const SECTIONS = ["talking_head", "faceless", "story", "tutorial", "promo"];
const BLURB: Record<string, string> = {
  talking_head: "You on camera; the edit does the rest.",
  faceless: "A voice, pictures and cards. No camera needed.",
  story: "Told in order, held a little longer.",
  tutorial: "One step at a time, easy to follow and save.",
  promo: "Launches, offers and products.",
};

function StyleCard({ style, onOpen }: { style: StudioStyle; onOpen: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const play = () => video.current?.play().catch(() => undefined);
  const stop = () => {
    if (!video.current) return;
    video.current.pause();
    video.current.load(); // back to the poster
  };
  return (
    <button type="button" className="cat-card" onClick={onOpen} onMouseEnter={play} onMouseLeave={stop} onFocus={play} onBlur={stop}
      style={{ ["--accent" as any]: style.accent }}>
      <div className="cat-media" style={{ background: style.bg }}>
        {style.example ? (
          <video ref={video} src={API + style.example.video} poster={API + style.example.poster} muted loop playsInline preload="none" />
        ) : (
          <div className="style-poster" style={{ color: style.accent }}>{style.name}</div>
        )}
        {style.recipe && <span className="cat-pace">{style.recipe.pace.label}</span>}
      </div>
      <strong>{style.name}</strong>
      <span className="muted">{style.tagline}</span>
    </button>
  );
}

function StyleDetail({ style, onClose, onUse }: { style: StudioStyle; onClose: () => void; onUse: () => void }) {
  const [muted, setMuted] = useState(false);
  const recipe = style.recipe;
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    close.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      before?.focus();
    };
  }, []);
  return (
    <div className="cat-overlay" onClick={onClose}>
      <div className="cat-detail panel" role="dialog" aria-modal="true" aria-label={style.name} onClick={(e) => e.stopPropagation()}>
        <div className="cat-player" style={{ background: style.bg }}>
          {style.example ? (
            <>
              <video src={API + style.example.video} poster={API + style.example.poster} autoPlay loop playsInline muted={muted} />
              <button type="button" className="cat-mute" onClick={() => setMuted((m) => !m)} aria-label={muted ? "Turn sound on" : "Turn sound off"}>
                {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
              </button>
            </>
          ) : (
            <div className="style-poster" style={{ color: style.accent }}>{style.name}</div>
          )}
        </div>
        <div className="cat-info">
          <button type="button" ref={close} className="cat-close" onClick={onClose} aria-label="Close"><X size={16} /></button>
          <h2>{style.name}</h2>
          <p>{style.description}</p>
          {recipe && (
            <>
              <h4>The rule</h4>
              <p>{recipe.rule}</p>
              <h4>Bring</h4>
              <p>{recipe.footage}</p>
              <h4>Good for</h4>
              <p>{recipe.fits.join(", ")}</p>
              <h4>Pace</h4>
              <p>{recipe.pace.label}: a change every {recipe.pace.shot[0]} to {recipe.pace.shot[1]} seconds</p>
              <h4>Never</h4>
              <p>{recipe.never.join("; ")}</p>
            </>
          )}
          {style.example && <p className="muted">Example edited and rendered by Elio, on footage and a presenter drawn in code.</p>}
          <button type="button" className="btn btn-primary" onClick={onUse}><Wand2 size={15} /> Use this style</button>
        </div>
      </div>
    </div>
  );
}

export function StylesPage() {
  const { setPage } = useWorkspace();
  const [styles, setStyles] = useState<StudioStyle[] | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<StudioStyle | null>(null);

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(errorText(e)));
  }, []);

  function use(style: StudioStyle) {
    sessionStorage.setItem(STYLE_PICK_KEY, style.id);
    setPage("home");
  }

  const mine = (styles || []).filter((s) => s.mine);
  const groups = SECTIONS.map((id) => ({ id, items: (styles || []).filter((s) => !s.mine && s.recipe?.section === id) }));

  return (
    <div className="page catalogue">
      <div className="topbar">
        <div>
          <h1>Styles</h1>
          <p>Each one is a way of editing, not only a look. Hover to play an example, or open it for sound.</p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={() => setPage("lab")}><FlaskConical size={15} /> Learn one from a reel</button>
      </div>
      {error && <div className="alert">{error}</div>}
      {!styles && !error && <div className="empty"><Loader2 size={16} className="spin" /> Loading styles…</div>}
      {mine.length > 0 && (
        <section>
          <h2>My styles</h2>
          <div className="cat-grid">{mine.map((s) => <StyleCard key={s.id} style={s} onOpen={() => setOpen(s)} />)}</div>
        </section>
      )}
      {groups.filter((g) => g.items.length).map((g) => (
        <section key={g.id}>
          <h2>{g.items[0].recipe!.section_name}</h2>
          <p className="muted">{BLURB[g.id]}</p>
          <div className="cat-grid">{g.items.map((s) => <StyleCard key={s.id} style={s} onOpen={() => setOpen(s)} />)}</div>
        </section>
      ))}
      {open && <StyleDetail style={open} onClose={() => setOpen(null)} onUse={() => use(open)} />}
    </div>
  );
}
