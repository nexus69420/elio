import type { Reel, StudioPost } from "../../api";
import { VideoThumb } from "../../components/VideoThumb";
import { videoTitle } from "../../lib/videos";

/** Every post waiting to go out, soonest first, grouped by day. */
export function Schedule({ reels, busy, onOpen, onCancel }: {
  reels: Reel[]; busy: boolean; onOpen: (r: Reel) => void; onCancel: (r: Reel, p: StudioPost) => void;
}) {
  const rows = reels
    .flatMap((reel) => (reel.posts || []).filter((p) => p.status === "scheduled" || p.status === "posting").map((post) => ({ reel, post, at: post.scheduled_at ? new Date(post.scheduled_at) : new Date() })))
    .sort((a, b) => a.at.getTime() - b.at.getTime());
  const days = new Map<string, typeof rows>();
  for (const row of rows) {
    const day = row.at.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
    days.set(day, [...(days.get(day) || []), row]);
  }
  return (
    <>
      {[...days].map(([day, list]) => (
        <section key={day} className="sched-day">
          <h2 className="section-title">{day}</h2>
          {list.map(({ reel, post, at }) => (
            <div key={post.id} className="sched-row">
              <time className="mono">{post.scheduled_at ? at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "Now"}</time>
              <button type="button" className="sched-open" onClick={() => onOpen(reel)}>
                <VideoThumb reel={reel} />
                <span><strong>{videoTitle(reel)}</strong><small>{post.platform === "youtube" ? "YouTube Shorts" : "Instagram Reels"}</small></span>
              </button>
              {post.status === "scheduled" ? (
                <button type="button" className="btn btn-ghost btn-sm" disabled={busy} onClick={() => onCancel(reel, post)}>Cancel</button>
              ) : <span className="pill warn">Posting</span>}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}
