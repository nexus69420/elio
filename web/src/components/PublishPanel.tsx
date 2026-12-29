import { useEffect, useState } from "react";
import { CalendarClock, Send } from "lucide-react";
import { api, Reel, SocialAccount } from "../api";
import { Segmented } from "./ui";
import { useWorkspace } from "../workspace/WorkspaceContext";

const PLATFORM: Record<string, string> = { youtube: "YouTube Shorts", instagram: "Instagram Reels" };
const POST_LABEL: Record<string, string> = { scheduled: "Scheduled", posting: "Posting", posted: "Posted", failed: "Didn't post", canceled: "Canceled" };

function postTone(status: string) {
  if (status === "posted") return "good";
  if (status === "failed") return "bad";
  if (status === "canceled") return "";
  return "warn";
}

export function PublishPanel({ reel, busy, act }: { reel: Reel; busy: boolean; act: (path: string, body?: unknown) => Promise<Reel | undefined> }) {
  const { setPage } = useWorkspace();
  const [social, setSocial] = useState<Record<string, SocialAccount> | null>(null);
  const [platforms, setPlatforms] = useState<string[]>([]);
  const [timing, setTiming] = useState<"now" | "later">("now");
  const [when, setWhen] = useState("");
  const [privacy, setPrivacy] = useState("");
  useEffect(() => {
    api<Record<string, SocialAccount>>("/v1/studio/social")
      .then((v) => {
        setSocial(v);
        setPlatforms(Object.keys(v).filter((k) => v[k].connected));
      })
      .catch(() => setSocial(null));
  }, [reel.id]);
  const connected = social ? Object.keys(social).filter((k) => social[k].connected) : [];
  const posts = reel.posts || [];
  const later = timing === "later";
  const future = !!when && new Date(when).getTime() > Date.now();

  async function post() {
    const body: Record<string, unknown> = { platforms };
    if (later) body.scheduled_at = new Date(when).toISOString();
    if (privacy) body.youtube_privacy = privacy;
    await act(`/v1/studio/reels/${reel.id}/publish`, body);
  }

  return (
    <section className="publish-box">
      <h3 className="section-title">Post it</h3>
      {social && !connected.length && (
        <p className="muted">
          Connect an account to post or schedule from here.{" "}
          <button type="button" className="link-btn" onClick={() => setPage("connections")}>Connect YouTube or Instagram</button>
        </p>
      )}
      {connected.length > 0 && (
        <>
          <div className="publish-accounts">
            {connected.map((k) => (
              <label key={k} className="check">
                <input type="checkbox" checked={platforms.includes(k)} onChange={(e) => setPlatforms(e.target.checked ? [...platforms, k] : platforms.filter((p) => p !== k))} />
                <span>{PLATFORM[k] || k} <small>{social?.[k].account?.name}</small></span>
              </label>
            ))}
          </div>
          {platforms.includes("youtube") && (
            <select value={privacy} onChange={(e) => setPrivacy(e.target.value)} aria-label="Who can see it on YouTube">
              <option value="">YouTube: your usual visibility</option>
              <option value="private">YouTube: private</option>
              <option value="unlisted">YouTube: unlisted</option>
              <option value="public">YouTube: public</option>
            </select>
          )}
          <Segmented label="When to post" value={timing} onChange={setTiming} options={[{ id: "now", label: "Now" }, { id: "later", label: "Schedule" }]} />
          {later && <input type="datetime-local" aria-label="Date and time" value={when} onChange={(e) => setWhen(e.target.value)} />}
          {later && when && !future && <p className="post-error">Pick a time in the future.</p>}
          <button type="button" className="btn btn-primary" disabled={busy || !platforms.length || (later && !future)} onClick={post}>
            {later ? <CalendarClock size={15} /> : <Send size={15} />} {later ? "Schedule post" : "Post now"}
          </button>
        </>
      )}
      {posts.map((p) => (
        <div key={p.id} className="post-row">
          <strong>{PLATFORM[p.platform] || p.platform}</strong>
          <span className={`pill ${postTone(p.status)}`}>{POST_LABEL[p.status] || p.status}</span>
          {p.scheduled_at && p.status === "scheduled" && (
            <span className="muted">{new Date(p.scheduled_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span>
          )}
          <span className="post-actions">
            {p.url && <a href={p.url} target="_blank" rel="noreferrer">View</a>}
            {p.status === "failed" && <button type="button" className="link-btn" disabled={busy} onClick={() => act(`/v1/studio/reels/${reel.id}/posts/${p.id}/retry`)}>Retry</button>}
            {(p.status === "scheduled" || p.status === "failed") && <button type="button" className="link-btn" disabled={busy} onClick={() => act(`/v1/studio/reels/${reel.id}/posts/${p.id}/cancel`)}>Cancel</button>}
          </span>
          {p.error && <p className="post-error">{p.error}</p>}
        </div>
      ))}
    </section>
  );
}
