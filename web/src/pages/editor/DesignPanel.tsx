import { MusicPicker } from "../../components/MusicPicker";
import { Music, Plus, Trash2 } from "lucide-react";
import type { LoadedEditor } from "./useEditor";

const ACCENTS: [string, string][] = [
  ["", "Style colour"], ["#ff5a36", "Orange"], ["#ffd400", "Yellow"], ["#39ff88", "Green"], ["#3aa0ff", "Blue"],
  ["#b388ff", "Purple"], ["#ff4fa3", "Pink"], ["#ffffff", "White"],
];

const PLACES = [["", "Where the style puts them"], ["top", "Top"], ["middle", "Middle"], ["bottom", "Bottom"]];
const OWN = "as_music_"; // Elio's own tracks, once they are in a video

export function DesignPanel({ ed }: { ed: LoadedEditor }) {
  const { edit, meta, base, broll, change, reel } = ed;
  const now = { now: true };
  const tracks = (reel.assets || []).filter((a) => a.role === "music");
  const accent = ed.styles.find((s) => s.id === reel.style)?.accent || "#888";
  return (
    <>
      <h3>Look and sound</h3>
      <h4>Captions</h4>
      <label className="ed-field">
        <span>Look</span>
        <select value={edit.caption} onChange={(e) => change((d) => { d.caption = e.target.value; }, now)}>
          {(meta?.captions || []).filter((c) => (ed.kind === "world" ? ["style", "none"].includes(c.id) : ed.kind === "look" || c.id !== "style")).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </label>
      {ed.kind !== "world" && <label className="ed-range">
        <span>Words at a time <b>{edit.caption_words}</b></span>
        <input type="range" min={1} max={6} value={edit.caption_words} onChange={(e) => change((d) => { d.caption_words = parseInt(e.target.value, 10); })} />
      </label>}
      {edit.caption !== "none" && <>
        <label className="ed-field">
          <span>Place</span>
          <select value={ed.kind === "world" && edit.caption_place !== "bottom" ? "" : edit.caption_place || ""} onChange={(e) => change((d) => { d.caption_place = e.target.value; }, now)}>
            {PLACES.filter(([id]) => ed.kind !== "world" || id === "" || id === "bottom").map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
        <label className="ed-range">
          <span>Size <b>{Math.round((edit.caption_size || 1) * 100)}%</b></span>
          <input type="range" min={0.7} max={1.4} step={0.05} value={edit.caption_size || 1} onChange={(e) => change((d) => { d.caption_size = parseFloat(e.target.value); })} />
        </label>
      </>}
      <div className="ed-swatches" role="radiogroup" aria-label="Highlight colour">
        {ACCENTS.map(([c, name]) => (
          <button key={name} type="button" role="radio" aria-checked={edit.accent === c} aria-label={name} title={name} className={`ed-swatch ${edit.accent === c ? "on" : ""}`} style={{ background: c || accent }} onClick={() => change((d) => { d.accent = c; }, now)}>
            {!c && "A"}
          </button>
        ))}
      </div>

      {ed.kind !== "world" && <><h4>Colour</h4>
      <div className="ed-grades">
        {(meta?.grades || []).map((g) => (
          <button key={g.id} type="button" aria-pressed={edit.grade === g.id} className={`ed-grade ${edit.grade === g.id ? "on" : ""}`} onClick={() => change((d) => { d.grade = g.id; }, now)}>
            <span><i className={`grade-${g.id}`} style={ed.hasFace && base ? { backgroundImage: `url(${base}thumb.jpg)` } : undefined} /></span>
            {g.name}
          </button>
        ))}
      </div></>}

      <h4>Sound</h4>
      <label className="switch ed-row">
        <span>Sound effects</span>
        <input type="checkbox" checked={edit.sfx} onChange={(e) => change((d) => { d.sfx = e.target.checked; }, now)} />
      </label>
      <MusicPicker value={edit.music.startsWith(OWN) ? edit.music.slice(OWN.length) : ""} disabled={ed.busy || ed.active} onPick={(id) => (id ? ed.post("/music", { track: id }) : change((d) => { d.music = ""; }, now))} />
      {tracks.some((a) => !a.id.startsWith(OWN)) && (
          <label className="ed-field">
            <span>Your music</span>
            <select value={edit.music.startsWith(OWN) ? "" : edit.music} onChange={(e) => change((d) => { d.music = e.target.value; }, now)}>
              <option value="">None</option>
              {tracks.filter((a) => !a.id.startsWith(OWN)).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          </label>
      )}
          {edit.music && (
            <label className="ed-range">
              <span>Music volume <b>{Math.round(edit.music_volume * 100)}%</b></span>
              <input type="range" min={0} max={0.5} step={0.01} value={edit.music_volume} onChange={(e) => change((d) => { d.music_volume = parseFloat(e.target.value); })} />
            </label>
          )}
      <label className="btn btn-secondary btn-sm file-btn">
        <Music size={14} /> Use my own music
        <input type="file" accept="audio/*" aria-label="Add music" onChange={(e) => { ed.upload("music", e.target.files); }} />
      </label>

      <h4 id="ed-clips">Clips and photos</h4>
      <div className="ed-broll">
        {broll.map((a) => (
          <div key={a.id} className="ed-broll-item" title={a.name}>
            {a.kind === "image" ? <img src={`${base}${a.path}`} alt={a.name} /> : <video src={`${base}${a.path}`} muted playsInline preload="metadata" />}
            <button type="button" className="icon-btn" onClick={() => ed.removeAsset(a)} aria-label={`Remove ${a.name}`}><Trash2 size={13} /></button>
          </div>
        ))}
        <label className="ed-broll-add file-btn">
          <Plus size={18} /> Add
          <input type="file" accept="video/*,image/*" multiple aria-label="Add clips or photos" onChange={(e) => { ed.upload("broll", e.target.files); }} />
        </label>
      </div>
    </>
  );
}
