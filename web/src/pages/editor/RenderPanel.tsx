import { Check, Copy, Download, Loader2, Scissors, Wand2, X } from "lucide-react";
import { PublishPanel } from "../../components/PublishPanel";
import { useToast } from "../../components/ui";
import { videoTitle } from "../../lib/videos";
import type { LoadedEditor } from "./useEditor";

export function RenderPanel({ ed, onRender, onWatch }: { ed: LoadedEditor; onRender: (q: "prototype" | "final") => void; onWatch: () => void }) {
  const { reel, base, active } = ed;
  const toast = useToast();
  const kit = reel.post_kit;
  const hashtags = (kit?.hashtags || []).map((h) => `#${h}`).join(" ");
  async function copy(text: string, what: string) {
    try {
      await navigator.clipboard.writeText(text);
      toast(`${what} copied`);
    } catch {
      toast("Couldn't copy. Select the text instead.");
    }
  }
  const rows = [["Title", kit?.title || ""], ["Caption", kit?.caption || ""], ["Hashtags", hashtags]].filter(([, text]) => text);
  return (
    <>
      <h3>Render and post</h3>
      {active ? (
        <p className="ed-working"><Loader2 size={15} className="spin" /> {reel.stage_detail || "Working"}</p>
      ) : (
        <div className="actions">
          <button type="button" className="btn btn-secondary btn-sm" title="Fast, for checking the timing" onClick={() => onRender("prototype")}><Scissors size={14} /> Quick draft</button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => onRender("final")}><Wand2 size={14} /> Full quality</button>
        </div>
      )}

      {reel.video_path && base && (
        <>
          <h4>Last render · {reel.quality === "final" ? "full quality" : "draft"} · {reel.duration_sec.toFixed(1)}s</h4>
          {reel.status === "editing" && <p className="muted">You have changed the edit since. Render again to include it.</p>}
          <video className="ed-render" key={reel.video_path + reel.updated_at} src={`${base}renders/${reel.video_path.split("/").pop()}`} controls playsInline onPlay={onWatch} />
          <a className="btn btn-secondary btn-sm" href={`${base}renders/${reel.video_path.split("/").pop()}?save=${encodeURIComponent(videoTitle(reel))}`}><Download size={14} /> Download video</a>
          {reel.status === "review" && reel.quality === "prototype" && <p className="muted">Happy with the timing? Render it in full quality to approve and post it.</p>}
          {reel.status === "review" && reel.quality !== "prototype" && (
            <div className="actions">
              <button type="button" className="btn btn-primary" onClick={() => ed.post("/approve")}><Check size={14} /> Approve</button>
              <button type="button" className="btn btn-danger" onClick={() => ed.post("/reject")}><X size={14} /> Reject</button>
            </div>
          )}
          {!!reel.review?.notes && (
            <div className="ed-card">
              <strong>Reviewer</strong>
              {reel.review.notes.length ? <ul>{reel.review.notes.map((n, i) => <li key={i}>{n}</li>)}</ul> : <p>No problems found.</p>}
            </div>
          )}
        </>
      )}

      {reel.status === "approved" && <PublishPanel reel={reel} busy={active || ed.busy} act={(path, body) => ed.post(path.replace(`/v1/studio/reels/${reel.id}`, ""), body)} />}

      {rows.length > 0 && (
        <>
          <h4>Post text</h4>
          {rows.map(([name, text]) => (
            <div key={name} className="ed-kit-row">
              <div><span className="muted">{name}</span><p>{text}</p></div>
              <button type="button" className="icon-btn" onClick={() => copy(text, name)} aria-label={`Copy ${name.toLowerCase()}`}><Copy size={14} /></button>
            </div>
          ))}
        </>
      )}
      {!!kit?.covers?.length && (
        <>
          <h4>Covers</h4>
          <div className="ed-covers">
            {kit.covers.map((c, i) => (
              <a key={c} href={`${base}${c}`} target="_blank" rel="noreferrer"><img src={`${base}${c}?v=${encodeURIComponent(reel.updated_at)}`} alt={`Cover option ${i + 1}`} /></a>
            ))}
          </div>
        </>
      )}
    </>
  );
}
