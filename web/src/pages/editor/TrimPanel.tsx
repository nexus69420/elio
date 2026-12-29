import { RotateCcw } from "lucide-react";
import { useRef } from "react";
import type { LoadedEditor } from "./useEditor";

export function TrimPanel({ ed, time, onSeek }: { ed: LoadedEditor; time: number; onSeek: (t: number) => void }) {
  const { edit, timeline, change } = ed;
  const cuts = edit.words.filter((w) => w.cut || (w.filler && edit.cut_fillers)).length;
  const before = useRef<{ cut: boolean; filler: boolean } | null>(null);
  /** A double-click plays from the word, so its second click puts back what the first one changed. */
  const click = (i: number, count: number) => {
    if (count === 1) { before.current = { cut: edit.words[i].cut, filler: edit.words[i].filler }; toggle(i); }
    else if (count === 2 && before.current) { const was = before.current; change((d) => { Object.assign(d.words[i], was); }); }
  };
  const toggle = (i: number) => change((d) => {
    const word = d.words[i];
    if (word.filler && d.cut_fillers && !word.cut) { word.filler = false; return; }
    word.cut = !word.cut;
  });
  return (
    <>
      <div className="ed-head">
        <h3>Trim</h3>
        {edit.words.some((w) => w.cut) && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => change((d) => d.words.forEach((w) => { w.cut = false; }), { now: true })}>
            <RotateCcw size={14} /> Restore all
          </button>
        )}
      </div>
      <p className="muted">Click a word to cut it or bring it back. Double-click to play from it.{cuts ? ` ${cuts} cut.` : ""}</p>
      <div className="ed-words">
        {edit.lines.map((line, n) => (
          <div key={line.id} className="ed-wline">
            <button type="button" className="ed-wline-n" aria-label={`Play line ${n + 1}`} onClick={() => {
              const span = timeline?.lines.find((l) => l.id === line.id);
              if (span) onSeek(span.start);
            }}>{n + 1}</button>
            <p>
              {edit.words.slice(line.first, line.last + 1).map((w, k) => {
                const i = line.first + k;
                const gone = w.cut || (w.filler && edit.cut_fillers);
                const t = timeline?.words[String(i)];
                const now = t && time >= t[0] && time < t[1];
                return [" ", (
                  <span
                    key={i} role="button" tabIndex={0} aria-pressed={gone}
                    className={`ed-word ${gone ? "cut" : ""} ${w.filler ? "filler" : ""} ${now ? "now" : ""}`}
                    onClick={(e) => click(i, e.detail || 1)}
                    onDoubleClick={() => t && onSeek(t[0])}
                    onKeyDown={(e) => { if (e.key === "Enter") toggle(i); }}
                  >{w.text}</span>
                )];
              })}
            </p>
          </div>
        ))}
      </div>
      <h4>Clean up</h4>
      <label className="switch ed-row">
        <span>Remove ums and uhs</span>
        <input type="checkbox" checked={edit.cut_fillers} onChange={(e) => change((d) => { d.cut_fillers = e.target.checked; })} />
      </label>
      <label className="ed-range">
        <span>Longest pause <b>{edit.max_pause.toFixed(2)}s</b></span>
        <input type="range" min={0.15} max={1.5} step={0.05} value={edit.max_pause} onChange={(e) => change((d) => { d.max_pause = parseFloat(e.target.value); })} />
      </label>
    </>
  );
}
