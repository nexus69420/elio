import { Check, PencilLine, RotateCcw, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorText } from "../../api";
import { useToast } from "../../components/ui";
import { core, others, respell } from "./spelling";
import type { LoadedEditor } from "./useEditor";

/** The word being corrected, under its line. */
function Correct({ ed, i, onKnown, onDone }: { ed: LoadedEditor; i: number; onKnown: (known: Record<string, string>) => void; onDone: () => void }) {
  const was = ed.edit.words[i].text;
  const more = others(ed.edit, i);
  const [text, setText] = useState(was);
  const [all, setAll] = useState(true);
  const [choice, setChoice] = useState<boolean | null>(null);
  const keep = choice ?? /\p{Lu}/u.test(text); // a capital letter is usually a name; ordinary words are only right here
  const toast = useToast();
  function save() {
    if (!text.trim()) return;
    if (text.trim() !== was) {
      ed.change((d) => respell(d, i, text, all), { now: true });
      if (keep && core(text) !== core(was)) {
        api<Record<string, string>>("/v1/studio/spellings", { method: "POST", body: JSON.stringify({ was, now: text }) }).then(onKnown).catch((e) => ed.setError(errorText(e)));
      }
      toast(more && all ? `Corrected in ${more + 1} places` : "Corrected");
    }
    onDone();
  }
  return (
    <form className="ed-correct" onSubmit={(e) => { e.preventDefault(); save(); }} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onDone(); } }}>
      <input autoFocus aria-label={`Correct “${was}”`} value={text} maxLength={60} onChange={(e) => setText(e.target.value)} onFocus={(e) => e.target.select()} />
      <button type="submit" className="btn btn-primary btn-sm" disabled={!text.trim()}>Save</button>
      <button type="button" className="btn btn-ghost btn-sm" onClick={onDone}>Cancel</button>
      {more > 0 && <label><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> Everywhere it is said ({more + 1})</label>}
      <label><input type="checkbox" checked={keep} onChange={(e) => setChoice(e.target.checked)} /> Remember for my next uploads</label>
    </form>
  );
}

export function TrimPanel({ ed, time, onSeek }: { ed: LoadedEditor; time: number; onSeek: (t: number) => void }) {
  const { edit, timeline, change } = ed;
  const cuts = edit.words.filter((w) => w.cut || (w.filler && edit.cut_fillers)).length;
  const [fixing, setFixing] = useState(false);
  const [word, setWord] = useState(-1);
  const [known, setKnown] = useState<Record<string, string>>({});
  useEffect(() => { if (fixing) api<Record<string, string>>("/v1/studio/spellings").then(setKnown).catch(() => undefined); }, [fixing]);
  const forget = (was: string) => api<Record<string, string>>(`/v1/studio/spellings?was=${encodeURIComponent(was)}`, { method: "DELETE" }).then(setKnown).catch((e) => ed.setError(errorText(e)));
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
        <button type="button" className={`btn btn-sm ${fixing ? "btn-primary" : "btn-secondary"}`} aria-pressed={fixing} onClick={() => { setFixing(!fixing); setWord(-1); }}>
          {fixing ? <><Check size={14} /> Done</> : <><PencilLine size={14} /> Fix spelling</>}
        </button>
        {!fixing && edit.words.some((w) => w.cut) && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => change((d) => d.words.forEach((w) => { w.cut = false; }), { now: true })}>
            <RotateCcw size={14} /> Restore all
          </button>
        )}
      </div>
      <p className="muted">{fixing ? "Click a word to correct how it is written on screen. The sound stays the same." : `Click a word to cut it or bring it back. Double-click to play from it.${cuts ? ` ${cuts} cut.` : ""}`}</p>
      {fixing && Object.keys(known).length > 0 && (
        <div className="ed-known">
          <span className="muted">Corrected in every new upload:</span>
          {Object.entries(known).map(([was, now]) => (
            <span key={was} className="pill">{was} → {now}<button type="button" aria-label={`Stop correcting ${was}`} title="Stop correcting this" onClick={() => forget(was)}><X size={12} /></button></span>
          ))}
        </div>
      )}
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
                    key={i} role="button" tabIndex={0} aria-pressed={fixing ? undefined : gone}
                    className={`ed-word ${gone ? "cut" : ""} ${w.filler ? "filler" : ""} ${now ? "now" : ""} ${word === i ? "fixing" : ""}`}
                    onClick={(e) => (fixing ? setWord(i) : click(i, e.detail || 1))}
                    onDoubleClick={() => !fixing && t && onSeek(t[0])}
                    onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); if (fixing) setWord(i); else toggle(i); } }}
                  >{w.text}</span>
                )];
              })}
            </p>
            {fixing && word >= line.first && word <= line.last && <Correct key={word} ed={ed} i={word} onKnown={setKnown} onDone={() => setWord(-1)} />}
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
