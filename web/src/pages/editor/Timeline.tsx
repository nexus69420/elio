import type { PointerEvent } from "react";
import type { StudioLayouts, StudioTimeline } from "../../api";
import { fmt, LAYOUT_COLOR } from "./shared";

export function Timeline({ timeline, meta, time, selected, onSeek, onPick }: {
  timeline: StudioTimeline; meta: StudioLayouts | null; time: number; selected: string; onSeek: (t: number) => void; onPick: (id: string) => void;
}) {
  const total = timeline.total || 1;
  const pct = (t: number) => `${(t / total) * 100}%`;
  function scrub(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const t = Math.min(Math.max((e.clientX - r.left) / r.width, 0), 1) * total;
    onSeek(t);
    return t;
  }
  return (
    <section className="ed-timeline" aria-label="Timeline">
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
              <div key={l.id} className={`ed-clip ${selected === l.id ? "on" : ""}`} title={`Line ${l.n + 1}: ${name}`} style={{ left: pct(l.start), width: pct(l.end - l.start), background: LAYOUT_COLOR[l.layout] }}>
                {l.n + 1}<span> {name}</span>
              </div>
            );
          })}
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
