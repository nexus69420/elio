import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Loader2, Sparkles, Wand2 } from "lucide-react";
import { api, apiText, Reel, StudioStyle } from "../api";
import { useWorkspace } from "../workspace/WorkspaceContext";

export const STUDIO_FOCUS_KEY = "elio.studio.focus";
const PREVIEW_W = 252;
const SCALE = PREVIEW_W / 1080;

/** Live, looping preview of a style: the real composition template with sample text. */
function StylePreview({ style, live }: { style: StudioStyle; live: boolean }) {
  const [html, setHtml] = useState("");
  useEffect(() => {
    if (!live || html) return;
    let cancelled = false;
    apiText(`/v1/studio/styles/${style.id}/preview`)
      .then((h) => !cancelled && setHtml(h))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [live, style.id, html]);
  return (
    <div className="style-preview" style={{ background: style.bg }}>
      {live && html ? (
        <iframe
          title={`${style.name} preview`}
          srcDoc={html}
          sandbox="allow-scripts"
          tabIndex={-1}
          style={{ width: 1080, height: 1920, transform: `scale(${SCALE})` }}
        />
      ) : (
        <div className="style-poster" style={{ color: style.accent }}>
          {style.name}
        </div>
      )}
    </div>
  );
}

export function HomePage() {
  const { setPage } = useWorkspace();
  const [styles, setStyles] = useState<StudioStyle[]>([]);
  const [index, setIndex] = useState(0);
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [recent, setRecent] = useState<Reel[]>([]);
  const track = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch((e) => setError(String(e.message || e)));
    api<Reel[]>("/v1/studio/reels?limit=6").then(setRecent).catch(() => undefined);
  }, []);

  const selected = styles[index];

  const go = useCallback(
    (next: number) => {
      if (!styles.length) return;
      const i = (next + styles.length) % styles.length;
      setIndex(i);
      const card = track.current?.children[i] as HTMLElement | undefined;
      card?.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
    },
    [styles.length]
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "TEXTAREA" || tag === "INPUT") return;
      if (e.key === "ArrowRight") go(index + 1);
      if (e.key === "ArrowLeft") go(index - 1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index]);

  async function make() {
    if (!selected || prompt.trim().length < 3) return;
    setBusy(true);
    setError("");
    try {
      const reel = await api<Reel>("/v1/studio/reels", {
        method: "POST",
        body: JSON.stringify({ prompt: prompt.trim(), style: selected.id }),
      });
      sessionStorage.setItem(STUDIO_FOCUS_KEY, reel.id);
      setPage("studio");
    } catch (e: any) {
      setError(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  function openReel(id: string) {
    sessionStorage.setItem(STUDIO_FOCUS_KEY, id);
    setPage("studio");
  }

  return (
    <div className="page home">
      <div className="home-hero">
        <h1>What are we making today?</h1>
        <p>Pick a look. Every style below is playing live, exactly as it renders.</p>
      </div>

      <div className="carousel">
        <button type="button" className="carousel-arrow left" onClick={() => go(index - 1)} aria-label="Previous style">
          <ChevronLeft size={20} />
        </button>
        <div className="carousel-track" ref={track}>
          {styles.map((s, i) => (
            <button
              key={s.id}
              type="button"
              className={`style-card ${i === index ? "on" : ""}`}
              onClick={() => go(i)}
              style={{ ["--accent" as any]: s.accent }}
            >
              <StylePreview style={s} live={Math.abs(i - index) <= 2} />
              <div className="style-card-meta">
                <strong>{s.name}</strong>
                <span>{s.tagline}</span>
              </div>
            </button>
          ))}
          {!styles.length && !error && (
            <div className="empty">
              <Loader2 size={16} className="spin" /> Loading styles…
            </div>
          )}
        </div>
        <button type="button" className="carousel-arrow right" onClick={() => go(index + 1)} aria-label="Next style">
          <ChevronRight size={20} />
        </button>
      </div>

      {selected && (
        <div className="panel home-compose" style={{ ["--accent" as any]: selected.accent }}>
          <div className="home-compose-head">
            <span className="style-dot" style={{ background: selected.accent }} />
            <div>
              <strong>{selected.name}</strong>
              <p className="muted">{selected.description}</p>
            </div>
          </div>
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={`What is the reel about? e.g. ${selected.sample_prompt}`}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) make();
            }}
          />
          <div className="home-compose-actions">
            <button type="button" className="btn btn-secondary" onClick={() => setPrompt(selected.sample_prompt)}>
              <Sparkles size={15} /> Try the sample idea
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || prompt.trim().length < 3}
              onClick={make}
            >
              {busy ? <Loader2 size={15} className="spin" /> : <Wand2 size={15} />} Make this reel
            </button>
          </div>
          {error && <div className="alert">{error}</div>}
        </div>
      )}

      {recent.length > 0 && (
        <div className="home-recent">
          <h3>Recent reels</h3>
          <div className="home-recent-row">
            {recent.map((r) => (
              <button key={r.id} type="button" className="recent-card" onClick={() => openReel(r.id)}>
                <strong>{r.storyboard?.title || r.prompt}</strong>
                <span className="muted">
                  {styles.find((s) => s.id === r.style)?.name || r.style} · {r.status}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
