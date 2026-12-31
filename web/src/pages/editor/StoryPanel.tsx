import { useEffect, useRef } from "react";
import { Plus, Sparkles, X } from "lucide-react";
import type { EditLine, LineHit } from "../../api";
import { fmt, LAYOUT_COLOR, lineText } from "./shared";
import type { LoadedEditor } from "./useEditor";

const CLASSIC = ["face", "popin", "split", "pip", "broll", "explainer"];
const MOODS = [["", "Read from the words"], ["happy", "Happy"], ["excited", "Excited"], ["curious", "Curious"], ["worried", "Worried"], ["wow", "Amazed"]];
const LIST_LAYOUTS = ["chat", "stack", "bars", "typer"];
const indexes = (l: EditLine) => Array.from({ length: l.last - l.first + 1 }, (_, k) => l.first + k);

function LineEditor({ ed, line, n, onMedia }: { ed: LoadedEditor; line: EditLine; n: number; onMedia: () => void }) {
  const { edit, meta, broll, hasFace } = ed;
  const world = ed.kind === "world";
  const recipe = ed.styles.find((s) => s.id === ed.reel.style)?.recipe;
  const people = ed.art ? (ed.reel.cast || []).filter((m) => m.art === ed.art).map((m) => m.name) : [];
  const acted = ed.kind === "look" ? !!ed.place : world && recipe?.section !== "motion"; // somebody plays it
  const cast = people.length || (world && ed.reel.mode === "voiceover" ? recipe?.speakers || 1 : 1);
  const set = (mut: (l: EditLine) => void, now = true) => ed.changeLine(line.id, mut, { now });
  const words = indexes(line).map((i) => ({ i, text: edit.words[i].text }));
  const longest = words.reduce((a, b) => (b.text.length > a.text.length ? b : a), words[0]).i;
  const info = meta?.layouts.find((l) => l.id === line.layout);
  const card = info?.uses_card ? line.card : null;
  const hits = line.hits || [];
  const clip = broll.find((a) => a.id === line.broll);
  const span = ed.timeline?.lines.find((l) => l.id === line.id);
  const long = span ? span.end - span.start : 0;

  function pickLayout(id: EditLine["layout"], usesCard: boolean) {
    set((x) => {
      x.layout = id;
      if (usesCard && !x.card) {
        const headline = lineText(edit, line).split(/\s+/).slice(0, 7).join(" ");
        x.card = { kind: "point", kicker: "", headline, highlight: "", body: "", items: [], stat: "", voiceover: "" };
      }
      if (["broll", "pip", "wall"].includes(id) && !x.broll && broll[0]) x.broll = broll[n % broll.length].id;
      if (id === "wall" && !(x.media || []).length) x.media = broll.filter((a) => a.id !== x.broll).slice(0, 3).map((a) => a.id);
    });
  }

  function addHit(block: LineHit["block"]) {
    const number = words.find((w) => /\d/.test(w.text))?.i;
    const word = block === "counter" && number !== undefined ? number : block === "lowerthird" ? line.first : longest;
    set((x) => { x.hits = [{ block, word, text: "" }]; });
  }

  return (
    <div className="ed-line-body">
      <p className="ed-line-full">{lineText(edit, line)}</p>
      {!world && <div className="ed-layouts" role="radiogroup" aria-label={`Layout for line ${n + 1}`}>
        {(meta?.layouts || []).filter((l) => (ed.kind === "look" ? CLASSIC.includes(l.id) : hasFace || l.faceless)).map((l) => (
          <button key={l.id} type="button" role="radio" aria-checked={line.layout === l.id} title={`${l.hint} Needs ${l.needs}.`} className={line.layout === l.id ? "on" : ""} onClick={() => pickLayout(l.id, l.uses_card)}>
            <i style={{ background: LAYOUT_COLOR[l.id] }} /> {l.name}
          </button>
        ))}
      </div>}
      {cast > 1 && (
        <label className="ed-field">
          <span>Who says it</span>
          <select disabled={ed.active} value={line.card?.speaker || 0} onChange={(e) => {
            set((x) => { if (x.card) x.card.speaker = parseInt(e.target.value, 10); });
            if (people.length) ed.recordVoices(); // read out again in that person's voice, and filmed again when a style cuts it
          }}>
            {Array.from({ length: cast }, (_, k) => <option key={k} value={k}>{people[k] || `Character ${k + 1}`}</option>)}
          </select>
        </label>
      )}

      {(world || ["broll", "pip", "wall"].includes(line.layout) || (ed.kind === "look" && line.layout === "split")) && (broll.length ? (
        <label className="ed-field">
          <span>{line.layout === "wall" ? "First picture" : "Clip or photo"}</span>
          <select value={line.broll} onChange={(e) => set((x) => { x.broll = e.target.value; x.broll_start = 0; })}>
            <option value="">None</option>
            {broll.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </label>
      ) : (
        <button type="button" className="btn btn-secondary btn-sm" onClick={onMedia}><Plus size={14} /> Add clips or photos</button>
      ))}
      {line.layout === "wall" && broll.length > 0 && (
        <div className="ed-wall-picks" role="group" aria-label={`More pictures for line ${n + 1}`}>
          {broll.filter((a) => a.id !== line.broll).map((a) => {
            const on = (line.media || []).includes(a.id);
            return (
              <label key={a.id} className={`ed-chip ${on ? "on" : ""}`}>
                <input type="checkbox" checked={on} onChange={() => set((x) => {
                  const cur = x.media || [];
                  x.media = on ? cur.filter((m) => m !== a.id) : [...cur, a.id].slice(0, 3);
                })} />
                {a.name}
              </label>
            );
          })}
          {broll.length < 2 && <span className="muted">A wall needs at least two clips or photos.</span>}
        </div>
      )}

      {clip?.kind === "video" && clip.duration - long > 0.3 && (
        <label className="ed-range">
          <span>Start the clip at <b>{fmt(line.broll_start || 0)}</b></span>
          <input type="range" min={0} max={Math.floor((clip.duration - long) * 10) / 10} step={0.1} value={line.broll_start || 0} onChange={(e) => set((x) => { x.broll_start = parseFloat(e.target.value); }, false)} />
        </label>
      )}

      {card && (
        <label className="ed-field">
          <span>{world ? "Words on screen" : "Card text"}</span>
          <input value={card.headline} onChange={(e) => set((x) => { x.card!.headline = e.target.value || " "; }, false)} placeholder="Up to 7 words" />
        </label>
      )}
      {card && (LIST_LAYOUTS.includes(line.layout) || card.kind === "list") && (
        <label className="ed-field">
          <span>{line.layout === "chat" ? "Messages" : "Items"}</span>
          <textarea rows={3} value={card.items.join("\n")} onChange={(e) => set((x) => { x.card!.items = e.target.value.split("\n").slice(0, 4); }, false)}
            placeholder={line.layout === "bars" ? "Label: number, one per line" : "One per line, up to 4"} />
        </label>
      )}

      {acted && (
        <label className="ed-field">
          <span>Mood</span>
          <select value={line.mood || ""} onChange={(e) => set((x) => { x.mood = e.target.value; })}>
            {MOODS.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
      )}
      {acted && !world && line.mood && (
        <p className="muted">A new mood shows once your characters are filmed again. <button type="button" className="link-btn" disabled={ed.busy || ed.active} onClick={ed.recordVoices}>Film it now</button>, or it happens when you render.</p>
      )}

      <details className="ed-more">
        <summary>More options{hits.length ? ` · ${meta?.hits.find((h) => h.id === hits[0].block)?.name || "effect"}` : ""}</summary>
        {hasFace && info?.camera_moves && (
          <label className="ed-field">
            <span>Camera</span>
            <select value={line.camera} onChange={(e) => set((x) => {
              x.camera = e.target.value as EditLine["camera"];
              if (x.camera === "punch" && x.zoom_word < 0) x.zoom_word = longest;
            })}>
              {(meta?.cameras || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        )}
        {line.camera === "punch" && info?.camera_moves && (
          <label className="ed-field">
            <span>Zoom on</span>
            <select value={line.zoom_word} onChange={(e) => set((x) => { x.zoom_word = parseInt(e.target.value, 10); })}>
              {words.map((w) => <option key={w.i} value={w.i}>{w.text}</option>)}
            </select>
          </label>
        )}
        {card && (
          <>
            <label className="ed-field"><span>Highlight</span>
              <input value={card.highlight} onChange={(e) => set((x) => { x.card!.highlight = e.target.value; }, false)} placeholder="A word from the card" /></label>
            <label className="ed-field"><span>Small label</span>
              <input value={card.kicker} onChange={(e) => set((x) => { x.card!.kicker = e.target.value; }, false)} /></label>
            <label className="ed-field"><span>Big number</span>
              <input value={card.stat} onChange={(e) => set((x) => { x.card!.stat = e.target.value; x.card!.kind = e.target.value ? "stat" : "point"; }, false)} /></label>
          </>
        )}
        {hits.map((h, k) => {
          const name = meta?.hits.find((x) => x.id === h.block)?.name || h.block;
          return (
            <div key={k} className="ed-hit">
              <div className="ed-head">
                <strong>{name}</strong>
                <button type="button" className="icon-btn" aria-label={`Remove ${name}`} onClick={() => set((x) => { x.hits = x.hits.filter((_, j) => j !== k); })}><X size={14} /></button>
              </div>
              <label className="ed-field"><span>On the word</span>
                <select value={h.word} onChange={(e) => set((x) => { x.hits[k].word = parseInt(e.target.value, 10); })}>
                  {words.map((w) => <option key={w.i} value={w.i}>{w.text}</option>)}
                </select></label>
              {(h.block === "lowerthird" || h.block === "bigword") && (
                <label className="ed-field"><span>Text</span>
                  <input value={h.text} placeholder={h.block === "lowerthird" ? "Name | title" : "Word to show"} onChange={(e) => set((x) => { x.hits[k].text = e.target.value; }, false)} /></label>
              )}
            </div>
          );
        })}
        {!hits.length && !world && (
          <label className="ed-field">
            <span>Effect</span>
            <select value="" onChange={(e) => { if (e.target.value) addHit(e.target.value as LineHit["block"]); }}>
              <option value="">None</option>
              {(meta?.hits || []).map((h) => <option key={h.id} value={h.id}>{h.name}: {h.hint}</option>)}
            </select>
          </label>
        )}
        {line.why && <p className="muted">Why this layout: {line.why}</p>}
      </details>
    </div>
  );
}

export function StoryPanel({ ed, live, selected, onSelect, onSeek, onMedia }: {
  ed: LoadedEditor; live: string; selected: string; onSelect: (id: string) => void; onSeek: (t: number) => void; onMedia: () => void;
}) {
  const { edit, timeline, meta } = ed;
  const open = useRef<HTMLLIElement>(null);
  useEffect(() => { open.current?.scrollIntoView({ block: "nearest" }); }, [selected]);
  return (
    <>
      <div className="ed-head">
        <h3>Storyboard</h3>
        {ed.kind !== "world" && <button type="button" className="btn btn-ghost btn-sm" title="Let the Director choose new layouts for every line" onClick={() => ed.post("/edit/redirect")}>
          <Sparkles size={14} /> Redo all
        </button>}
      </div>
      <ol className="ed-lines">
        {edit.lines.map((line, n) => {
          const span = timeline?.lines.find((l) => l.id === line.id);
          const on = selected === line.id;
          return (
            <li key={line.id} ref={on ? open : undefined} className={`ed-line ${on ? "on" : ""} ${live === line.id ? "live" : ""} ${span ? "" : "gone"}`}>
              <button type="button" className="ed-line-head" aria-expanded={on} onClick={() => { onSelect(on ? "" : line.id); if (!on && span) onSeek(span.start); }}>
                <span className="ed-line-n" style={{ background: LAYOUT_COLOR[line.layout] }}>{n + 1}</span>
                <span className="ed-line-text">{on && ed.kind !== "world" ? meta?.layouts.find((l) => l.id === line.layout)?.name : lineText(edit, line)}</span>
                <span className="muted mono">{span ? fmt(span.start) : "cut"}</span>
              </button>
              {on && <LineEditor ed={ed} line={line} n={n} onMedia={onMedia} />}
            </li>
          );
        })}
      </ol>
    </>
  );
}
