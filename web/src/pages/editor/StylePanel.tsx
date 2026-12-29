import { useEffect, useState } from "react";
import { API, StudioStyle } from "../../api";
import type { LoadedEditor } from "./useEditor";

const GROUPS = [["mine", "My styles"], ["edit", "Styles"], ["host", "Animated hosts"], ["world", "Animated stories"]];

/** The style on this very video. The stills are drawn after an upload, so until one exists the style's example shows. */
function StylePic({ style, own }: { style: StudioStyle; own: string }) {
  const [tries, setTries] = useState(0);
  const [drawn, setDrawn] = useState(false);
  useEffect(() => { setTries(0); setDrawn(false); }, [own]);
  const example = style.example ? API + style.example.poster : "";
  return (
    <span className="ed-style-pic" style={{ background: style.bg, color: style.accent }}>
      {own && tries < 40 && (
        <img key={tries} src={`${own}?${tries}`} alt="" hidden={!drawn} onLoad={() => setDrawn(true)} onError={() => window.setTimeout(() => setTries((n) => n + 1), 4000)} />
      )}
      {!drawn && (example ? <img src={example} alt="" loading="lazy" /> : "Aa")}
    </span>
  );
}

export function StylePanel({ ed }: { ed: LoadedEditor }) {
  const { styles, reel, base } = ed;
  const now = styles.find((s) => s.id === reel.style);
  const offered = styles.filter((s) => !s.retired && (!s.recipe || s.recipe.modes.includes(reel.mode || "")));
  const group = (s: StudioStyle) => (s.mine ? "mine" : s.recipe?.section || "edit");
  return (
    <>
      <h3>Style</h3>
      {now && (
        <div className="ed-card">
          <strong>{now.name}</strong>
          <p>{now.recipe?.rule || now.description}</p>
          {now.retired && <p className="muted">This is an older style. It keeps working, and any style below replaces it.</p>}
        </div>
      )}
      <p className="muted">{ed.hasFace ? "Pick one and the video is cut again in that style. Words you cut stay cut." : "Pick one and the same words are acted out there."}</p>
      {GROUPS.map(([id, title]) => {
        const list = offered.filter((s) => group(s) === id);
        return list.length > 0 && (
          <section key={id}>
            <h4>{title}</h4>
            <div className="ed-style-grid">
              {list.map((s) => (
                <button key={s.id} type="button" disabled={ed.busy} className={`ed-style ${reel.style === s.id ? "on" : ""}`} aria-pressed={reel.style === s.id} title={s.recipe?.rule || s.tagline} onClick={() => ed.applyStyle(s.id)}>
                  <StylePic style={s} own={base && ed.hasFace && s.recipe?.kind === "look" ? `${base}looks/${s.id}.jpg` : ""} />
                  {s.name}
                </button>
              ))}
            </div>
          </section>
        );
      })}
    </>
  );
}
