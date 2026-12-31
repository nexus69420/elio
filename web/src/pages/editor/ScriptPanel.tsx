import { ArrowDown, ArrowUp, Copy, Mic, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import type { ScriptLine } from "../../api";
import { cutLine, isCut } from "./lines";
import { fmt, lineText } from "./shared";
import type { LoadedEditor } from "./useEditor";

type Row = ScriptLine & { key: string };
let made = 0;
const newKey = () => `new${made++}`;

/** The words Elio reads aloud, line by line. Nothing is recorded until the creator says so. */
export function ScriptPanel({ ed, live, onSeek }: { ed: LoadedEditor; live: string; onSeek: (t: number) => void }) {
  const { edit, timeline, reel } = ed;
  const saved: Row[] = edit.lines.map((l) => ({ key: l.id, id: l.id, say: lineText(edit, l), speaker: l.card?.speaker || 0 }));
  const print = JSON.stringify(saved);
  const [rows, setRows] = useState(saved);
  useEffect(() => { setRows(JSON.parse(print)); }, [print]); // recorded, undone or changed by Elio: show that
  const people = (reel.cast || []).filter((m) => !ed.art || m.art === ed.art).map((m) => m.name);
  const voices = Math.max(people.length, ...edit.lines.map((l) => (l.card?.speaker || 0) + 1));
  const nameOf = (n: number) => people[n] || edit.lines.find((l) => l.card?.speaker === n && l.card.name)?.card?.name || `Speaker ${n + 1}`;
  const plain = (list: Row[]) => JSON.stringify(list.filter((r) => r.say.trim()).map((r) => [r.id, r.say.trim().replace(/\s+/g, " "), r.speaker]));
  const changed = plain(rows) !== plain(saved);
  const words = rows.reduce((n, r) => n + r.say.split(/\s+/).filter(Boolean).length, 0);
  const letters = rows.filter((r) => !saved.some((s) => s.say === r.say.trim() && s.speaker === r.speaker)).reduce((n, r) => n + r.say.length, 0);
  const off = ed.busy || ed.active;
  const put = (n: number, part: Partial<Row>) => setRows(rows.map((r, k) => (k === n ? { ...r, ...part } : r)));
  const insert = (n: number, row: Omit<Row, "key">) => setRows([...rows.slice(0, n), { ...row, key: newKey() }, ...rows.slice(n)]);
  const move = (n: number, by: number) => { const next = [...rows]; [next[n], next[n + by]] = [next[n + by], next[n]]; setRows(next); };

  return (
    <>
      <div className="ed-head"><h3>Script</h3><span className="muted">About {Math.round(words / 2.9)}s</span></div>
      <p className="muted">Write exactly what is said. Record it when you are happy, and the scene follows the new words.</p>
      <ol className="ed-script">
        {rows.map((r, n) => {
          const line = edit.lines.find((l) => l.id === r.id), cut = !!line && isCut(edit, line);
          const span = timeline?.lines.find((l) => l.id === r.id);
          return (
            <li key={r.key} className={`${r.id && r.id === live ? "live" : ""} ${cut ? "cut" : ""}`}>
              <div className="ed-script-head">
                <button type="button" className="ed-wline-n" aria-label={`Play line ${n + 1}`} disabled={!span} title={span ? `Play from ${fmt(span.start)}` : "Not recorded yet"} onClick={() => span && onSeek(span.start)}>{n + 1}</button>
                {voices > 1 && (
                  <select aria-label={`Who says line ${n + 1}`} value={r.speaker} disabled={off} onChange={(e) => put(n, { speaker: parseInt(e.target.value, 10) })}>
                    {Array.from({ length: voices }, (_, k) => <option key={k} value={k}>{nameOf(k)}</option>)}
                  </select>
                )}
                {cut && <button type="button" className="link-btn" disabled={off || changed} onClick={() => ed.change((e) => cutLine(e, r.id, false), { now: true })}>Cut. Bring it back</button>}
                <span className="ed-script-tools">
                  <button type="button" className="icon-btn" disabled={off || !n} aria-label={`Move line ${n + 1} up`} title="Move up" onClick={() => move(n, -1)}><ArrowUp size={14} /></button>
                  <button type="button" className="icon-btn" disabled={off || n === rows.length - 1} aria-label={`Move line ${n + 1} down`} title="Move down" onClick={() => move(n, 1)}><ArrowDown size={14} /></button>
                  <button type="button" className="icon-btn" disabled={off || rows.length >= 80} aria-label={`Repeat line ${n + 1}`} title="Repeat this line" onClick={() => insert(n + 1, { id: r.id, say: r.say, speaker: r.speaker })}><Copy size={13} /></button>
                  <button type="button" className="icon-btn" disabled={off || rows.length === 1} aria-label={`Remove line ${n + 1}`} title="Remove" onClick={() => setRows(rows.filter((_, k) => k !== n))}><Trash2 size={13} /></button>
                </span>
              </div>
              <textarea aria-label={`Line ${n + 1}`} value={r.say} maxLength={600} disabled={off} autoFocus={r.key.startsWith("new") && !r.say} placeholder="What is said here"
                rows={Math.max(1, Math.ceil(r.say.length / 34))} onChange={(e) => put(n, { say: e.target.value.replace(/\n/g, " ") })} />
              <button type="button" className="ed-script-add" disabled={off || rows.length >= 80} aria-label={`Add a line after line ${n + 1}`} onClick={() => insert(n + 1, { id: "", say: "", speaker: voices > 1 ? (r.speaker + 1) % voices : 0 })}><Plus size={12} /> Add a line</button>
            </li>
          );
        })}
      </ol>
      {changed && (
        <div className="ed-script-save">
          <button type="button" className="btn btn-primary btn-sm" disabled={off || !rows.some((r) => r.say.trim())} onClick={() => ed.saveScript(rows.filter((r) => r.say.trim()).map(({ id, say, speaker }) => ({ id, say, speaker })))}><Mic size={14} /> Record it</button>
          <button type="button" className="btn btn-ghost btn-sm" disabled={off} onClick={() => setRows(saved)}>Discard</button>
          {reel.voice === "elevenlabs" && letters > 0 && <span className="muted">Uses about {letters} ElevenLabs credits</span>}
        </div>
      )}
    </>
  );
}
