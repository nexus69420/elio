import { useState, type PointerEvent, type ReactNode } from "react";
import type { StudioLayouts, StudioTimeline } from "../../api";
import { fmt, LAYOUT_COLOR } from "./shared";

export function Timeline({ timeline, meta, time, selected, says, onSeek, onPick, tools, onEdge }: {
  timeline: StudioTimeline; meta: StudioLayouts | null; time: number; selected: string; says: (id: string) => string; onSeek: (t: number) => void; onPick: (id: string) => void;
  tools?: ReactNode; onEdge?: (line: string, word: number) => void; // the next line now starts with this word
}) {
  const total = timeline.total || 1;
  const pct = (t: number) => `${(t / total) * 100}%`;
  const [drag, setDrag] = useState<{ id: string; word: number; at: number } | null>(null);
  const starts = Object.entries(timeline.words).map(([i, [s]]) => ({ word: Number(i), at: s })).sort((a, b) => a.at - b.at);
  /** The word start nearest to the pointer, with at least one word left on each side. */
  function edgeAt(e: PointerEvent<HTMLElement>, k: number) {
    const r = e.currentTarget.closest(".ed-tracks")!.getBoundingClientRect(), t = ((e.clientX - r.left) / r.width) * total;
    const a = timeline.lines[k], b = timeline.lines[k + 1];
    const room = starts.filter((w) => w.at > a.start + 0.1 && w.at < b.end - 0.05);
    const near = room.sort((x, y) => Math.abs(x.at - t) - Math.abs(y.at - t))[0];
    if (near) setDrag({ id: a.id, ...near });
  }
  function scrub(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const t = Math.min(Math.max((e.clientX - r.left) / r.width, 0), 1) * total;
    onSeek(t);
    return t;
  }
  return (
    <section className="ed-timeline" aria-label="Timeline">
      {tools}
      <div className="ed-track-labels" aria-hidden="true"><span>Lines</span><span>Words</span><span>Zooms</span></div>
      <div
        className="ed-tracks" role="slider" tabIndex={0} aria-label="Playhead" aria-valuemin={0} aria-valuemax={Math.round(total)} aria-valuenow={Math.round(time)} aria-valuetext={fmt(time)}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          const t = scrub(e);
          const line = timeline.lines.find((l) => t >= l.start && t < l.end);
          if (line) onPick(line.id);
        }}
        onPointerMove={(e) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) scrub(e); }}
        onKeyDown={(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          onSeek(Math.min(Math.max(time + (e.key === "ArrowLeft" ? -1 : 1), 0), total));
        }}
      >
        <div className="ed-track">
          {timeline.lines.map((l) => {
            const name = meta?.layouts.find((x) => x.id === l.layout)?.name || l.layout;
            return (
              <div key={l.id} className={`ed-clip ${selected === l.id ? "on" : ""}`} title={`Line ${l.n + 1}, ${name}: ${says(l.id)}`} style={{ left: pct(l.start), width: pct(l.end - l.start), background: LAYOUT_COLOR[l.layout] }}>
                {l.n + 1}<span> {says(l.id)}</span>
              </div>
            );
          })}
          {onEdge && timeline.lines.slice(0, -1).map((l, k) => (timeline.lines[k + 1].n === l.n + 1) && (
            <div key={`edge${l.id}`} className={`ed-edge ${drag?.id === l.id ? "on" : ""}`} title="Drag to move words between these lines" style={{ left: pct(drag?.id === l.id ? drag.at : l.end) }}
              onPointerDown={(e) => { e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId); }}
              onPointerMove={(e) => { if (e.currentTarget.hasPointerCapture(e.pointerId)) { e.stopPropagation(); edgeAt(e, k); } }}
              onPointerUp={(e) => { e.stopPropagation(); if (drag) onEdge(l.id, drag.word); setDrag(null); }}
              onPointerCancel={() => setDrag(null)} />
          ))}
        </div>
        <div className="ed-track">
          {Object.entries(timeline.words).map(([i, [s, e]]) => <div key={i} className="ed-wordmark" style={{ left: pct(s), width: `max(${pct(e - s)}, 1px)` }} />)}
        </div>
        <div className="ed-track">
          {timeline.zooms.map((z, i) => <div key={i} className="ed-zoom" style={{ left: pct(z) }} />)}
        </div>
        <div className="ed-playhead" style={{ left: pct(Math.min(time, total)) }} />
      </div>
    </section>
  );
}
