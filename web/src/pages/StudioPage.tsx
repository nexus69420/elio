import { useCallback, useEffect, useMemo, useState } from "react";
import { Clapperboard, Plus, Trash2 } from "lucide-react";
import { api, errorText, Reel, StudioDoctor } from "../api";
import { Dialog, EmptyState, Menu, PageHead, Tabs, useToast } from "../components/ui";
import { videoState, videoTitle, WORKING } from "../lib/videos";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { ReviewView } from "./studio/ReviewView";
import { Schedule } from "./studio/Schedule";
import { VideoCard } from "./studio/VideoCard";

type Shelf = "all" | "progress" | "review" | "ready" | "scheduled" | "posted";
const SHELVES: { id: Shelf; label: string }[] = [
  { id: "all", label: "All" },
  { id: "progress", label: "In progress" },
  { id: "review", label: "Needs you" },
  { id: "ready", label: "Ready to post" },
  { id: "scheduled", label: "Scheduled" },
  { id: "posted", label: "Posted" },
];
const SEARCH_FROM = 9; // fewer videos than this fit on one screen

function shelfOf(r: Reel): Shelf {
  const { group } = videoState(r);
  if (group === "ready" || group === "scheduled" || group === "posted") return group;
  return ["review", "rejected", "failed"].includes(r.status) ? "review" : "progress";
}

const isFaceless = (r: Reel) => !r.mode || r.mode === "faceless";

function SetupNotice({ doctor }: { doctor: StudioDoctor | null }) {
  if (!doctor || doctor.render_ready) return null;
  const missing = Object.entries(doctor.checks).filter(([, c]) => !c.ok && !c.optional);
  return (
    <div className="alert studio-setup" role="alert">
      <div>
        <strong>This computer can't make videos yet</strong>
        {missing.map(([name, c]) => <p key={name}>{name}: {c.detail}. {c.fix}</p>)}
      </div>
    </div>
  );
}

function RenameDialog({ reel, onSave, onClose }: { reel: Reel; onSave: (name: string) => void; onClose: () => void }) {
  const [name, setName] = useState(videoTitle(reel).slice(0, 120));
  return (
    <Dialog label="Rename video" onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); if (name.trim()) onSave(name.trim()); }}>
        <h2>Rename video</h2>
        <input className="rename-input" aria-label="Video name" value={name} maxLength={120} autoFocus onFocus={(e) => e.target.select()} onChange={(e) => setName(e.target.value)} />
        <div className="actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={!name.trim()}>Rename</button>
        </div>
      </form>
    </Dialog>
  );
}

function TrashDialog({ onRestored, onClose }: { onRestored: () => void; onClose: () => void }) {
  const toast = useToast();
  const [reels, setReels] = useState<Reel[] | null>(null);
  useEffect(() => { api<Reel[]>("/v1/studio/trash").then(setReels).catch((e) => { toast(errorText(e)); onClose(); }); }, []);
  async function restore(reel: Reel) {
    try {
      await api(`/v1/studio/reels/${reel.id}/restore`, { method: "POST" });
      setReels((all) => (all || []).filter((r) => r.id !== reel.id));
      onRestored();
    } catch (e) {
      toast(errorText(e));
    }
  }
  return (
    <Dialog label="Deleted videos" onClose={onClose}>
      <h2>Deleted videos</h2>
      {reels && !reels.length && <p>Nothing here. Videos you delete wait here until you restore them.</p>}
      <div className="trash-list">
        {(reels || []).map((r) => (
          <div key={r.id}><span>{videoTitle(r)}</span><button type="button" className="btn btn-secondary btn-sm" onClick={() => restore(r)}>Restore</button></div>
        ))}
      </div>
      <div className="actions"><button type="button" className="btn btn-secondary" onClick={onClose}>Close</button></div>
    </Dialog>
  );
}

export function StudioPage() {
  const { videoId, setVideoId, setPage, openVideo } = useWorkspace();
  const toast = useToast();
  const [reels, setReels] = useState<Reel[] | null>(null);
  const [doctor, setDoctor] = useState<StudioDoctor | null>(null);
  const [shelf, setShelf] = useState<Shelf>("all");
  const [query, setQuery] = useState("");
  const [renaming, setRenaming] = useState<Reel | null>(null);
  const [trash, setTrash] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState(""); // from the last action; stays until the next one

  const load = useCallback(async () => {
    try {
      setReels(await api<Reel[]>("/v1/studio/reels?limit=200"));
      setLoadError("");
    } catch (e) {
      setLoadError(errorText(e));
    }
  }, []);

  useEffect(() => {
    load();
    api<StudioDoctor>("/v1/studio/doctor").then(setDoctor).catch(() => setDoctor(null));
  }, [load]);
  useEffect(() => setError(""), [videoId]);

  const all = reels || [];
  const working = all.some((r) => WORKING.includes(r.status));
  const posting = all.some((r) => videoState(r).group === "scheduled");
  useEffect(() => {
    if (!working && !posting) return;
    const timer = setInterval(load, working ? 2000 : 15000);
    return () => clearInterval(timer);
  }, [working, posting, load]);

  const counts = useMemo(() => {
    const n: Record<Shelf, number> = { all: all.length, progress: 0, review: 0, ready: 0, scheduled: 0, posted: 0 };
    all.forEach((r) => n[shelfOf(r)]++);
    return n;
  }, [reels]);
  const tabs = SHELVES.filter((s) => s.id === "all" || counts[s.id]).map((s) => ({ ...s, count: counts[s.id] }));
  const current = counts[shelf] ? shelf : "all";
  const words = query.trim().toLowerCase();
  const shown = all.filter((r) => (current === "all" || shelfOf(r) === current) && (!words || `${videoTitle(r)} ${r.prompt}`.toLowerCase().includes(words)));

  async function act(path: string, body?: unknown) {
    setBusy(true);
    setError("");
    try {
      const reel = await api<Reel>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      await load();
      return reel;
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  /** Actions in the review view: a revision is a new video, so follow it. */
  async function actHere(path: string, body?: unknown) {
    const reel = await act(path, body);
    if (reel) setVideoId(reel.id);
    return reel;
  }

  async function rename(reel: Reel, name: string) {
    setRenaming(null);
    try {
      await api(`/v1/studio/reels/${reel.id}`, { method: "PATCH", body: JSON.stringify({ name }) });
      await load();
    } catch (e) {
      toast(errorText(e));
    }
  }

  async function remove(reel: Reel) {
    try {
      await api(`/v1/studio/reels/${reel.id}`, { method: "DELETE" });
    } catch (e) {
      toast(errorText(e));
      return;
    }
    setReels((list) => (list || []).filter((r) => r.id !== reel.id));
    if (videoId === reel.id) setVideoId("");
    toast("Video deleted", {
      label: "Undo",
      onClick: () => api(`/v1/studio/reels/${reel.id}/restore`, { method: "POST" }).then(load, (e) => toast(errorText(e))),
    });
  }

  const dialog = renaming && <RenameDialog reel={renaming} onSave={(name) => rename(renaming, name)} onClose={() => setRenaming(null)} />;
  // an edited video in the address belongs to the Editor; here it just means "the library"
  const open = all.find((r) => r.id === videoId && isFaceless(r));
  if (open) {
    return (
      <>
        <ReviewView reel={open} busy={busy} error={error || loadError} act={actHere} onBack={() => setVideoId("")} onRename={() => setRenaming(open)} onDelete={() => remove(open)} />
        {dialog}
      </>
    );
  }

  return (
    <div className="page studio">
      <PageHead title="Studio" sub="All your videos, from first draft to posted.">
        <Menu items={[{ label: "Deleted videos", icon: Trash2, onClick: () => setTrash(true) }]} />
        <button type="button" className="btn btn-primary" onClick={() => setPage("home")}><Plus size={16} /> New video</button>
      </PageHead>
      <SetupNotice doctor={doctor} />
      {(error || loadError) && (
        <div className="alert" role="alert">{error || loadError}<button type="button" className="btn btn-secondary btn-sm" onClick={() => { setError(""); load(); }}>Reload</button></div>
      )}

      {!reels && !loadError && (
        <div className="lib-grid" aria-busy="true" aria-label="Loading videos">{Array.from({ length: 6 }, (_, i) => <div key={i} className="skeleton lib-loading" />)}</div>
      )}
      {reels && !all.length && (
        <EmptyState icon={Clapperboard} title="No videos yet" actions={<button type="button" className="btn btn-primary" onClick={() => setPage("home")}>Make your first video</button>}>
          Start from your own footage, a voice note or just an idea. Everything you make is kept here.
        </EmptyState>
      )}
      {all.length > 0 && (
        <>
          {(tabs.length > 2 || all.length >= SEARCH_FROM) && (
            <div className="lib-bar">
              <Tabs label="Show videos" tabs={tabs} value={current} onChange={setShelf} />
              {all.length >= SEARCH_FROM && <input type="search" aria-label="Search videos" placeholder="Search videos" value={query} onChange={(e) => setQuery(e.target.value)} />}
            </div>
          )}
          {current === "scheduled" && shown.length > 0 ? (
            <Schedule reels={shown} busy={busy} onOpen={openVideo} onCancel={(r, p) => act(`/v1/studio/reels/${r.id}/posts/${p.id}/cancel`)} />
          ) : (
            <div className="lib-grid">
              {shown.map((r) => <VideoCard key={r.id} reel={r} onOpen={() => openVideo(r)} onRename={() => setRenaming(r)} onDelete={() => remove(r)} />)}
            </div>
          )}
          {!shown.length && <div className="empty">No videos match "{query.trim()}".</div>}
        </>
      )}
      {dialog}
      {trash && <TrashDialog onRestored={load} onClose={() => setTrash(false)} />}
    </div>
  );
}
