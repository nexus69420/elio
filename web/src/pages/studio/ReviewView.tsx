import { useEffect, useState } from "react";
import { ArrowLeft, Check, Loader2, Pencil, RotateCcw, Trash2, X } from "lucide-react";
import { api, apiObjectUrl, errorText, Reel } from "../../api";
import { PublishPanel } from "../../components/PublishPanel";
import { Menu } from "../../components/ui";
import { VideoThumb } from "../../components/VideoThumb";
import { videoState, videoTitle, WORKING } from "../../lib/videos";
import { videoLength } from "./VideoCard";

const WATCHABLE = ["review", "approved", "rejected"];

function Player({ reel }: { reel: Reel }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const watchable = Boolean(reel.video_path) && WATCHABLE.includes(reel.status);
  useEffect(() => {
    if (!watchable) return;
    let made = "";
    let cancelled = false;
    setError("");
    apiObjectUrl(`/v1/studio/reels/${reel.id}/video`)
      .then((u) => {
        if (cancelled) URL.revokeObjectURL(u);
        else setUrl((made = u));
      })
      .catch((e) => !cancelled && setError(errorText(e)));
    return () => {
      cancelled = true;
      if (made) URL.revokeObjectURL(made);
      setUrl("");
    };
  }, [reel.id, watchable, reel.video_path]);

  if (url) return <video className="rev-video" src={url} controls playsInline />;
  return (
    <div className="rev-wait">
      <VideoThumb reel={reel} />
      {error ? (
        <p>Couldn't load the video: {error}</p>
      ) : watchable || WORKING.includes(reel.status) ? (
        <p><Loader2 size={16} className="spin" /> {watchable ? "Loading video…" : reel.stage_detail || "Working on it…"}</p>
      ) : null}
    </div>
  );
}

export function ReviewView({ reel, busy, error, act, onBack, onRename, onDelete }: {
  reel: Reel;
  busy: boolean;
  error: string;
  act: (path: string, body?: unknown) => Promise<Reel | undefined>;
  onBack: () => void;
  onRename: () => void;
  onDelete: () => void;
}) {
  const [note, setNote] = useState("");
  const state = videoState(reel);
  const board = reel.storyboard;
  const path = `/v1/studio/reels/${reel.id}`;
  const facts = [
    videoLength(reel.duration_sec),
    reel.scene_builder && (reel.scene_builder === "agent_sdk" ? "Scenes by Claude" : "Scenes from templates"),
    reel.agent_cost_usd > 0 && `Cost $${reel.agent_cost_usd.toFixed(2)}`,
  ].filter(Boolean);

  async function revise() {
    if (note.trim().length < 2) return;
    if (await act(`${path}/revise`, { note: note.trim() })) setNote("");
  }

  return (
    <div className="page studio">
      <button type="button" className="btn btn-ghost btn-sm rev-back" onClick={onBack}>
        <ArrowLeft size={15} /> All videos
      </button>
      <div className="rev">
        <Player key={reel.id} reel={reel} />
        <div className="rev-side">
          <header className="rev-head">
            <div>
              <h1>{videoTitle(reel)}</h1>
              <div className="rev-facts">
                <span className={`pill ${state.tone}`}>{state.label}</span>
                {facts.map((f) => <span key={String(f)}>{f}</span>)}
              </div>
            </div>
            <Menu items={[
              { label: "Rename", icon: Pencil, onClick: onRename },
              { label: "Delete", icon: Trash2, onClick: onDelete, danger: true },
            ]} />
          </header>

          {error && <div className="alert" role="alert">{error}</div>}
          {reel.error && <pre className="studio-error-box">{reel.error}</pre>}

          {reel.status === "failed" && (
            <div className="studio-actions">
              <button className="btn btn-primary" type="button" disabled={busy} onClick={() => act(`${path}/retry`)}>
                <RotateCcw size={15} /> Try again
              </button>
            </div>
          )}
          {reel.status === "review" && (
            <div className="studio-actions">
              <button className="btn btn-primary" type="button" disabled={busy} onClick={() => act(`${path}/approve`)}>
                <Check size={15} /> Approve
              </button>
              <button className="btn btn-secondary" type="button" disabled={busy} onClick={() => act(`${path}/reject`)}>
                <X size={15} /> Reject
              </button>
            </div>
          )}
          {(reel.status === "approved" || !!reel.posts?.length) && <PublishPanel reel={reel} busy={busy} act={act} />}

          {board && !WORKING.includes(reel.status) && (
            <form className="rev-block" onSubmit={(e) => { e.preventDefault(); revise(); }}>
              <label htmlFor="revise-note" className="section-title">Ask for a change</label>
              <div className="rev-ask">
                <input id="revise-note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Punchier hook, shorter, different ending…" />
                <button className="btn btn-secondary" type="submit" disabled={busy || note.trim().length < 2}>Make a new version</button>
              </div>
            </form>
          )}

          {!!reel.review?.notes && (
            <section className="rev-block">
              <h2 className="section-title">
                Elio's review{reel.review.score != null && <span className="muted"> {reel.review.score}/10</span>}
              </h2>
              {reel.review.notes.length ? (
                <ul className="rev-notes">{reel.review.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
              ) : (
                <p className="muted">No problems found.</p>
              )}
            </section>
          )}

          {board && (
            <section className="rev-block">
              <h2 className="section-title">Script</h2>
              <ol className="rev-script">
                {board.scenes.map((s, i) => (
                  <li key={i}><strong>{s.headline}</strong><p>{s.voiceover}</p></li>
                ))}
              </ol>
            </section>
          )}
          {board?.caption && (
            <section className="rev-block">
              <h2 className="section-title">Caption</h2>
              <p className="rev-caption">{board.caption}</p>
              <p className="muted">{board.hashtags.map((h) => `#${h.replace(/^#/, "")}`).join(" ")}</p>
            </section>
          )}
          {!board && reel.prompt && (
            <section className="rev-block">
              <h2 className="section-title">Your idea</h2>
              <p className="rev-caption">{reel.prompt}</p>
            </section>
          )}
          {reel.builder_notes && (
            <details className="rev-block muted"><summary>How it was built</summary><p>{reel.builder_notes}</p></details>
          )}
        </div>
      </div>
    </div>
  );
}
