import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Clapperboard, RefreshCw, RotateCcw, Send, Wand2, X } from "lucide-react";
import { api, apiObjectUrl, preview, Reel, SocialAccount, StudioDoctor, StudioStyle } from "../api";
import { STUDIO_FOCUS_KEY } from "./HomePage";
import { useWorkspace } from "../workspace/WorkspaceContext";

const ACTIVE = ["queued", "scripting", "voicing", "building", "rendering"];

function tone(status: string) {
  if (status === "approved") return "good";
  if (status === "failed" || status === "rejected") return "bad";
  if (status === "review") return "warn";
  return "";
}

function DoctorBanner({ doctor }: { doctor: StudioDoctor | null }) {
  if (!doctor) return null;
  const missing = Object.entries(doctor.checks).filter(([, c]) => !c.ok && !c.optional);
  const agent = doctor.checks.agent_sdk;
  return (
    <div className="panel studio-doctor">
      <div className="panel-head">
        <h3>{doctor.render_ready ? "Ready to render" : "This machine can't render yet"}</h3>
        <span className={`pill ${doctor.render_ready ? "good" : "bad"}`}>{doctor.render_ready ? "ready" : "setup needed"}</span>
      </div>
      {missing.map(([name, c]) => (
        <div key={name} className="muted">
          <strong>{name}</strong>: {c.detail}. {c.fix}
        </div>
      ))}
      {agent && (
        <div className="muted">
          <strong>Claude scene builder</strong>: {agent.ok ? "on (Agent SDK)" : `off, using templates (${agent.detail})`}
        </div>
      )}
    </div>
  );
}

function ReelVideo({ reel }: { reel: Reel }) {
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const hasVideo = Boolean(reel.video_path) && ["review", "approved", "rejected"].includes(reel.status);
  useEffect(() => {
    if (!hasVideo) return;
    let revoked = "";
    let cancelled = false;
    apiObjectUrl(`/v1/studio/reels/${reel.id}/video`)
      .then((u) => {
        if (cancelled) URL.revokeObjectURL(u);
        else {
          revoked = u;
          setUrl(u);
        }
      })
      .catch((e) => setError(String(e.message || e)));
    return () => {
      cancelled = true;
      if (revoked) URL.revokeObjectURL(revoked);
      setUrl("");
    };
  }, [reel.id, hasVideo, reel.video_path]);
  if (!hasVideo) return null;
  if (error) return <div className="muted">Couldn't load the video: {error}</div>;
  if (!url) return <div className="muted">Loading video…</div>;
  return <video className="studio-video" src={url} controls playsInline />;
}

function postTone(status: string) {
  if (status === "posted") return "good";
  if (status === "failed") return "bad";
  if (status === "canceled") return "muted";
  return "warn";
}

export function PublishPanel({ reel, busy, act }: { reel: Reel; busy: boolean; act: (path: string, body?: unknown) => Promise<Reel | undefined> }) {
  const { setPage } = useWorkspace();
  const [social, setSocial] = useState<Record<string, SocialAccount> | null>(null);
  const [platforms, setPlatforms] = useState<string[]>([]);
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

  async function post() {
    const body: Record<string, unknown> = { platforms };
    if (when) body.scheduled_at = new Date(when).toISOString();
    if (privacy) body.youtube_privacy = privacy;
    await act(`/v1/studio/reels/${reel.id}/publish`, body);
  }

  return (
    <div className="publish-box">
      <div className="panel-head">
        <h3>Post it</h3>
      </div>
      {social && !connected.length && (
        <div className="muted">
          No accounts connected yet.{" "}
          <button type="button" className="link-btn" onClick={() => setPage("connections")}>
            Connect YouTube or Instagram
          </button>
        </div>
      )}
      {connected.length > 0 && (
        <>
          <div className="publish-row">
            {connected.map((k) => (
              <label key={k} className="check">
                <input
                  type="checkbox"
                  checked={platforms.includes(k)}
                  onChange={(e) =>
                    setPlatforms(e.target.checked ? [...platforms, k] : platforms.filter((p) => p !== k))
                  }
                />
                <span>
                  {k === "youtube" ? "YouTube Shorts" : "Instagram Reels"} · {social?.[k].account?.name}
                </span>
              </label>
            ))}
          </div>
          <div className="publish-row">
            <label className="muted" htmlFor="post-when">When</label>
            <input id="post-when" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
            {platforms.includes("youtube") && (
              <select value={privacy} onChange={(e) => setPrivacy(e.target.value)} aria-label="YouTube visibility">
                <option value="">YouTube: default visibility</option>
                <option value="private">Private</option>
                <option value="unlisted">Unlisted</option>
                <option value="public">Public</option>
              </select>
            )}
            <button type="button" className="btn btn-primary" disabled={busy || !platforms.length} onClick={post}>
              <Send size={15} /> {when ? "Schedule" : "Post now"}
            </button>
          </div>
        </>
      )}
      {posts.length > 0 && (
        <div className="list">
          {posts.map((p) => (
            <div key={p.id} className="post-row">
              <span>{p.platform === "youtube" ? "YouTube" : "Instagram"}</span>
              <span className={`pill ${postTone(p.status)}`}>{p.status}</span>
              <span className="muted">
                {p.scheduled_at && p.status === "scheduled" ? `at ${new Date(p.scheduled_at).toLocaleString()}` : ""}
              </span>
              {p.url && (
                <a href={p.url} target="_blank" rel="noreferrer">
                  Open
                </a>
              )}
              {(p.status === "scheduled" || p.status === "failed") && (
                <button type="button" className="link-btn" onClick={() => act(`/v1/studio/reels/${reel.id}/posts/${p.id}/cancel`)}>
                  Cancel
                </button>
              )}
              {p.status === "failed" && (
                <button type="button" className="link-btn" onClick={() => act(`/v1/studio/reels/${reel.id}/posts/${p.id}/retry`)}>
                  Retry
                </button>
              )}
              {p.error && <div className="muted post-error">{p.error}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function StudioPage() {
  const [reels, setReels] = useState<Reel[]>([]);
  const [doctor, setDoctor] = useState<StudioDoctor | null>(null);
  const [styles, setStyles] = useState<StudioStyle[]>([]);
  const [selectedId, setSelectedId] = useState(() => {
    const focus = sessionStorage.getItem(STUDIO_FOCUS_KEY) || "";
    sessionStorage.removeItem(STUDIO_FOCUS_KEY);
    return focus;
  });
  const [prompt, setPrompt] = useState("");
  const [style, setStyle] = useState("kinetic");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const list = await api<Reel[]>("/v1/studio/reels");
      setReels(list);
      setError("");
    } catch (e: any) {
      setError(String(e.message || e));
    }
  }, []);

  useEffect(() => {
    load();
    api<StudioDoctor>("/v1/studio/doctor").then(setDoctor).catch(() => setDoctor(null));
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch(() => {});
  }, [load]);

  const anyActive = reels.some((r) => ACTIVE.includes(r.status));
  useEffect(() => {
    if (!anyActive) return;
    const timer = setInterval(load, 2000);
    return () => clearInterval(timer);
  }, [anyActive, load]);

  const selected = useMemo(() => reels.find((r) => r.id === selectedId) || reels[0], [reels, selectedId]);

  async function act(path: string, body?: unknown) {
    setBusy(true);
    try {
      const reel = await api<Reel>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      setSelectedId(reel.id);
      await load();
      setError("");
      return reel;
    } catch (e: any) {
      setError(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  async function create() {
    if (prompt.trim().length < 3) return;
    const reel = await act("/v1/studio/reels", { prompt: prompt.trim(), style });
    if (reel) setPrompt("");
  }

  async function revise() {
    if (!selected || note.trim().length < 2) return;
    const reel = await act(`/v1/studio/reels/${selected.id}/revise`, { note: note.trim() });
    if (reel) setNote("");
  }

  return (
    <div className="page studio">
      <div className="topbar">
        <div>
          <h2>Studio</h2>
          <p>Describe a reel. Elio writes it, voices it, builds every frame in code and renders it for your review.</p>
        </div>
        <button className="btn btn-secondary" type="button" onClick={load}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      <DoctorBanner doctor={doctor} />

      <div className="panel">
        <div className="field">
          <label htmlFor="studio-prompt">What is the reel about?</label>
          <textarea
            id="studio-prompt"
            rows={3}
            value={prompt}
            placeholder="e.g. 3 free tools that make Claude video edits look cinematic. CTA keyword: TOOLS"
            onChange={(e) => setPrompt(e.target.value)}
          />
        </div>
        <div className="studio-create-row">
          <select value={style} onChange={(e) => setStyle(e.target.value)} aria-label="Style">
            {(styles.length ? styles : [{ id: "kinetic", name: "Kinetic type", description: "" } as StudioStyle]).map((s) => (
              <option key={s.id} value={s.id} title={s.description}>
                {s.name}
              </option>
            ))}
          </select>
          <button className="btn btn-primary" type="button" disabled={busy || prompt.trim().length < 3} onClick={create}>
            <Wand2 size={15} /> Make reel
          </button>
        </div>
        {error && <div className="muted studio-error">{error}</div>}
      </div>

      <div className="studio-grid">
        <div className="panel">
          <div className="panel-head">
            <h3>Reels</h3>
          </div>
          <div className="list">
            {reels.map((r) => (
              <button
                key={r.id}
                type="button"
                className={`run-item ${selected?.id === r.id ? "on" : ""}`}
                onClick={() => setSelectedId(r.id)}
              >
                <div>
                  <strong>{r.storyboard?.title || preview(r.prompt, 60)}</strong>
                  <div className="muted">
                    {r.revision_note ? `Revision: ${preview(r.revision_note, 50)}` : preview(r.prompt, 70)}
                  </div>
                </div>
                <span className={`pill ${tone(r.status)}`}>
                  {ACTIVE.includes(r.status) && <RefreshCw size={11} className="spin" />} {r.status}
                </span>
              </button>
            ))}
            {!reels.length && (
              <div className="empty">
                <Clapperboard size={18} /> No reels yet. Describe one above.
              </div>
            )}
          </div>
        </div>

        {selected && (
          <div className="panel studio-detail">
            <div className="panel-head">
              <h3>{selected.storyboard?.title || "New reel"}</h3>
              <span className={`pill ${tone(selected.status)}`}>{selected.status}</span>
            </div>
            {selected.stage_detail && <div className="muted">{selected.stage_detail}</div>}
            {selected.error && <pre className="studio-error-box">{selected.error}</pre>}

            <ReelVideo reel={selected} />

            <div className="muted studio-meta">
              {selected.duration_sec > 0 && <span>{selected.duration_sec.toFixed(1)}s</span>}
              {selected.voice && <span>voice: {selected.voice}</span>}
              {selected.scene_builder && <span>scenes: {selected.scene_builder === "agent_sdk" ? "Claude" : "template"}</span>}
              {selected.agent_cost_usd > 0 && <span>agent cost: ${selected.agent_cost_usd.toFixed(2)}</span>}
            </div>
            {selected.builder_notes && <div className="muted">{selected.builder_notes}</div>}

            {!!selected.review?.notes && (
              <div className="review-box">
                <strong>
                  Reviewer
                  {selected.review.score != null ? ` · ${selected.review.score}/10` : ""}
                </strong>
                {selected.review.notes.length ? (
                  <ul>
                    {selected.review.notes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                ) : (
                  <div className="muted">No problems found.</div>
                )}
              </div>
            )}

            {selected.status === "approved" && <PublishPanel reel={selected} busy={busy} act={act} />}

            {selected.status === "review" && (
              <div className="studio-actions">
                <button className="btn btn-primary" type="button" disabled={busy} onClick={() => act(`/v1/studio/reels/${selected.id}/approve`)}>
                  <Check size={15} /> Approve
                </button>
                <button className="btn btn-danger" type="button" disabled={busy} onClick={() => act(`/v1/studio/reels/${selected.id}/reject`)}>
                  <X size={15} /> Reject
                </button>
              </div>
            )}
            {selected.status === "failed" && (
              <div className="studio-actions">
                <button className="btn btn-secondary" type="button" disabled={busy} onClick={() => act(`/v1/studio/reels/${selected.id}/retry`)}>
                  <RotateCcw size={15} /> Retry
                </button>
              </div>
            )}
            {selected.storyboard && !ACTIVE.includes(selected.status) && (
              <div className="studio-create-row">
                <input
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Change something: punchier hook, shorter, different CTA…"
                  aria-label="Revision note"
                />
                <button className="btn btn-secondary" type="button" disabled={busy || note.trim().length < 2} onClick={revise}>
                  Revise
                </button>
              </div>
            )}

            {selected.storyboard && (
              <ol className="studio-scenes">
                {selected.storyboard.scenes.map((s, i) => (
                  <li key={i}>
                    <strong>{s.headline}</strong>
                    <span className="muted"> — {s.voiceover}</span>
                  </li>
                ))}
              </ol>
            )}
            {selected.storyboard?.caption && (
              <div className="muted">
                Caption: {selected.storyboard.caption} {selected.storyboard.hashtags.map((h) => `#${h}`).join(" ")}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
