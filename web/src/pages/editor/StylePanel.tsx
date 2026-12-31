import { useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import { API, api, type Art, type CastMember, StudioStyle } from "../../api";
import { asMember, useCast } from "../../components/cast/cast";
import { CharacterDialog } from "../../components/cast/CharacterDialog";
import { Portrait } from "../../components/cast/Portrait";
import type { LoadedEditor } from "./useEditor";

const GROUPS = [["mine", "My styles"], ["edit", "Styles"], ["host", "Characters, by place"], ["cast3d", "3D characters, by place"], ["motion", "Motion graphics"], ["world", "Other art styles"]];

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

/** Who is in this video. Clicking someone changes them, or swaps them for somebody else. */
function VideoCast({ ed, art }: { ed: LoadedEditor; art: Art }) {
  const { cast, reload } = useCast();
  const [open, setOpen] = useState(-1);
  const people = (ed.reel.cast || []).filter((m) => m.art === art);
  if (!cast || !people.length || !ed.edit.lines.length) return null;
  const spoken = Math.max(0, ...ed.edit.lines.map((l) => l.card?.speaker || 0));
  const save = (next: CastMember[]) => { setOpen(-1); ed.saveCast(next); };
  const spare = cast.characters.find((c) => !c.mine && c.art === art && !people.some((p) => p.character === c.character))!;
  return (
    <section>
      <h4>Who is in it</h4>
      <div className="ed-cast">
        {people.map((m, n) => (
          <div key={n}>
            <button type="button" disabled={ed.busy || ed.active} title={`Change ${m.name}`} onClick={() => setOpen(n)}><Portrait who={m} /><span>{m.name}</span></button>
            {n > spoken && n === people.length - 1 && <button type="button" className="cast-remove" disabled={ed.busy || ed.active} aria-label={`Take ${m.name} out`} title="Take out" onClick={() => save(people.slice(0, -1))}><X size={12} /></button>}
          </div>
        ))}
        {people.length < cast.most[art] && <button type="button" className="ed-cast-add" disabled={ed.busy || ed.active} onClick={() => setOpen(people.length)}><Plus size={18} /><span>Add</span></button>}
      </div>
      {people.length > 1 && <p className="muted">Choose who says each line in Story.</p>}
      {open >= 0 && <CharacterDialog cast={cast} swap member={people[open] || asMember(spare)} action={(n) => `Use ${n} in this video`} onKept={reload} onClose={() => setOpen(-1)}
        onUse={(m) => save(people[open] ? people.map((p, n) => (n === open ? m : p)) : [...people, m])} />}
    </section>
  );
}

/** What reads the script aloud, for videos Elio speaks itself. Shown once ElevenLabs is connected. */
function VideoVoice({ ed }: { ed: LoadedEditor }) {
  const [connected, setConnected] = useState(false);
  useEffect(() => { api<{ connected: boolean }>("/v1/studio/elevenlabs").then((v) => setConnected(v.connected)).catch(() => undefined); }, []);
  const eleven = ed.reel.voice === "elevenlabs";
  if (ed.reel.mode === "voiceover" || ed.reel.mode === "talking_head" || !["say", "elevenlabs"].includes(ed.reel.voice) || (!connected && !eleven)) return null;
  const letters = ed.edit.words.reduce((n, w) => n + w.text.length + 1, 0);
  return (
    <section>
      <h4>Voice</h4>
      <p className="muted">{eleven ? "Read by ElevenLabs. Changing a line only pays for that line." : `Read by the Mac. ElevenLabs sounds more natural and uses about ${letters} of your credits.`}</p>
      <button type="button" className="btn btn-secondary btn-sm" disabled={ed.busy || ed.active} onClick={() => ed.readWith(eleven ? "say" : "elevenlabs")}>{eleven ? "Use the Mac's voice" : "Read it with ElevenLabs"}</button>
    </section>
  );
}

export function StylePanel({ ed }: { ed: LoadedEditor }) {
  const { styles, reel, base } = ed;
  const now = styles.find((s) => s.id === reel.style);
  const offered = styles.filter((s) => !s.retired && (!s.recipe || s.recipe.modes.includes(reel.mode || "") || (!!ed.art && s.recipe.kind === "look" && !s.mine)));
  const places = styles.filter((s) => !s.retired && ["host", "cast3d"].includes(s.recipe?.section || ""));
  const filmed = ed.kind === "look" && !ed.ownFace;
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
      {ed.art && <VideoCast ed={ed} art={ed.art} />}
      {filmed && (
        <label className="ed-field">
          <span>Place</span>
          <select value={reel.place} disabled={ed.busy || ed.active} onChange={(e) => ed.applyStyle(reel.style, e.target.value)}>
            {places.map((s) => <option key={s.id} value={s.id}>{s.name}{s.recipe?.section === "cast3d" ? " (3D)" : ""}</option>)}
          </select>
        </label>
      )}
      <VideoVoice ed={ed} />
      <p className="muted">{ed.ownFace ? "Pick one and the video is cut again in that style. Words you cut stay cut." : ed.art ? "Pick an editing style and your characters are filmed and cut that way. Pick a place and they act it out there." : "Pick one and the same words are acted out there."}</p>
      {GROUPS.map(([id, title]) => {
        const list = offered.filter((s) => group(s) === id);
        return list.length > 0 && (
          <section key={id}>
            <h4>{id === "edit" && ed.art ? "Editing styles" : title}</h4>
            <div className="ed-style-grid">
              {list.map((s) => (
                <button key={s.id} type="button" disabled={ed.busy || ed.active} className={`ed-style ${reel.style === s.id ? "on" : ""}`} aria-pressed={reel.style === s.id} title={s.recipe?.rule || s.tagline} onClick={() => ed.applyStyle(s.id)}>
                  <StylePic style={s} own={base && ed.ownFace && s.recipe?.kind === "look" ? `${base}looks/${s.id}.jpg` : ""} />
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
