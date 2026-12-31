import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { API, apiText, type StudioStyle } from "../../api";

const CARD_W = 128; // matches .style-preview in home.css
/** Stops a live preview on a readable frame, so only the chosen or hovered look moves. */
const FREEZE = `<script>setTimeout(function(){var t=window.__timelines&&window.__timelines.main;if(t)t.pause(1.6)},60)</script>`;

/** A style's example as Elio rendered it. */
function ExampleClip({ style, playing }: { style: StudioStyle; playing: boolean }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    if (playing) ref.current?.play().catch(() => undefined);
    else ref.current?.pause();
  }, [playing]);
  return <video ref={ref} src={API + style.example!.video} poster={API + style.example!.poster} muted loop playsInline preload="none" />;
}

/** The style's real composition with sample text, for styles without a rendered example. */
function LivePreview({ style, playing }: { style: StudioStyle; playing: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [html, setHtml] = useState("");
  useEffect(() => {
    if (!box.current) return;
    const seen = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { setNear(true); seen.disconnect(); }
    }, { rootMargin: "0px 200px" });
    seen.observe(box.current);
    return () => seen.disconnect();
  }, []);
  useEffect(() => {
    if (!near) return;
    let cancelled = false;
    apiText(`/v1/studio/styles/${style.id}/preview`).then((h) => !cancelled && setHtml(h)).catch(() => undefined);
    return () => { cancelled = true; };
  }, [near, style.id]);
  return (
    <div ref={box}>
      {html ? (
        <iframe title={`${style.name} preview`} srcDoc={playing ? html : html.replace("</body>", FREEZE + "</body>")} sandbox="allow-scripts" tabIndex={-1}
          style={{ width: 1080, height: 1920, transform: `scale(${CARD_W / 1080})` }} />
      ) : (
        <div className="style-poster" style={{ color: style.accent }}>{style.name}</div>
      )}
    </div>
  );
}

/** Every look that fits the video, side by side. Arrow keys move the choice from anywhere but a text field. */
export function StyleStrip({ title = "Choose a style", styles, value, onChange, onBrowse, keys = true }: {
  title?: string; styles: StudioStyle[]; value: string; onChange: (id: string) => void; onBrowse: () => void; keys?: boolean;
}) {
  const track = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState("");
  const index = Math.max(0, styles.findIndex((s) => s.id === value));
  const selected = styles[index];

  // Only ever scrolls the strip itself; scrollIntoView would also move the page.
  const center = useCallback((i: number, behavior: ScrollBehavior) => {
    const card = track.current?.children[i] as HTMLElement | undefined;
    if (card && track.current) track.current.scrollTo({ left: card.offsetLeft - (track.current.clientWidth - card.clientWidth) / 2, behavior });
  }, []);
  useEffect(() => center(index, "auto"), [styles]);

  const go = useCallback((next: number) => {
    if (!styles.length) return;
    const i = (next + styles.length) % styles.length;
    onChange(styles[i].id);
    center(i, "smooth");
    if (track.current?.contains(document.activeElement)) (track.current.children[i] as HTMLElement).focus({ preventScroll: true });
  }, [styles, onChange, center]);

  useEffect(() => {
    if (!keys) return;
    function onKey(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest?.("input, textarea, select, [role=dialog]")) return;
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      go(index + (e.key === "ArrowRight" ? 1 : -1));
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index, keys]);

  return (
    <section className="home-look" aria-label={title}>
      <div className="home-look-head">
        <h2 className="section-title">{title}</h2>
        {selected && <span className="muted">{selected.name}: {selected.tagline}</span>}
        <div className="home-look-nav">
          <button type="button" className="btn btn-ghost btn-sm" onClick={onBrowse}>All styles</button>
          <button type="button" className="icon-btn" onClick={() => go(index - 1)} aria-label="Previous style"><ChevronLeft size={18} /></button>
          <button type="button" className="icon-btn" onClick={() => go(index + 1)} aria-label="Next style"><ChevronRight size={18} /></button>
        </div>
      </div>
      <div className="carousel-track" ref={track}>
        {styles.map((s, i) => {
          const playing = hover ? hover === s.id : i === index;
          return (
            <button key={s.id} type="button" className={`style-card ${i === index ? "on" : ""}`} aria-pressed={i === index} onClick={() => go(i)}
              onMouseEnter={() => setHover(s.id)} onMouseLeave={() => setHover("")}>
              <div className="style-preview" style={{ background: s.bg }}>
                {s.example ? <ExampleClip style={s} playing={playing} /> : <LivePreview style={s} playing={playing} />}
              </div>
              <span>{s.name}</span>
            </button>
          );
        })}
        {!styles.length && Array.from({ length: 8 }, (_, i) => <div key={i} className="style-preview skeleton" />)}
      </div>
    </section>
  );
}
