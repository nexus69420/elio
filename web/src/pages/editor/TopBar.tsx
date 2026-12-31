import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Copy, Loader2, Pencil, Plus, Redo2, Scissors, Send, Trash2, Undo2, Wand2 } from "lucide-react";
import type { Reel } from "../../api";
import { Menu } from "../../components/ui";
import { VideoThumb } from "../../components/VideoThumb";
import { MODE_LABEL, videoState, videoTitle } from "../../lib/videos";
import { fmt } from "./shared";
import type { Editor } from "./useEditor";

function Switcher({ projects, reel, onOpen }: { projects: Reel[]; reel: Reel; onOpen: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div className="ed-switch" ref={root}>
      <button type="button" className="icon-btn" aria-label="Open another video" title="Open another video" aria-expanded={open} onClick={() => setOpen(!open)}>
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="ed-switch-list">
          {projects.map((p) => (p.id === reel.id ? reel : p)).map((p) => (
            <button key={p.id} type="button" className={p.id === reel.id ? "on" : ""} aria-current={p.id === reel.id || undefined} onClick={() => { setOpen(false); onOpen(p.id); }}>
              <span className="ed-switch-thumb"><VideoThumb reel={p} /></span>
              <span className="ed-switch-text">
                <strong>{videoTitle(p)}</strong>
                <span className="muted">{MODE_LABEL[p.mode || ""]} · {videoState(p).label}</span>
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function Title({ reel, editing, setEditing, onRename }: { reel: Reel; editing: boolean; setEditing: (v: boolean) => void; onRename: (name: string) => void }) {
  const title = videoTitle(reel);
  const cancelled = useRef(false);
  if (!editing) {
    return <button type="button" className="ed-title" title="Click to rename" onClick={() => setEditing(true)}>{title}</button>;
  }
  return (
    <input
      className="ed-title-input" defaultValue={title} maxLength={120} autoFocus aria-label="Video title"
      onFocus={(e) => { cancelled.current = false; e.target.select(); }}
      onKeyDown={(e) => {
        if (e.key === "Escape") cancelled.current = true;
        if (e.key === "Enter" || e.key === "Escape") e.currentTarget.blur();
      }}
      onBlur={(e) => {
        const name = e.target.value.trim();
        setEditing(false);
        if (!cancelled.current && name && name !== title) onRename(name);
      }}
    />
  );
}

export function TopBar({ ed, onOpen, onNew, onCopy, onDelete, onRender, onFinal }: {
  ed: Editor; onOpen: (id: string) => void; onNew: () => void; onCopy: () => void; onDelete: () => void;
  onRender: (quality: "prototype" | "final") => void; onFinal: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const { reel, timeline, active } = ed;
  if (!reel) return <header className="ed-top"><span className="muted">Opening…</span></header>;
  const state = videoState(reel);
  const removed = timeline?.removed_sec || 0;
  return (
    <header className="ed-top">
      <div className="ed-top-name">
        <Title reel={reel} editing={editing} setEditing={setEditing} onRename={ed.rename} />
        <Switcher projects={ed.projects || []} reel={reel} onOpen={onOpen} />
      </div>
      {timeline && (
        <span className="muted ed-stats" title={removed > 0.2 ? `${removed.toFixed(1)}s of pauses and cuts removed` : undefined}>{fmt(timeline.total)}</span>
      )}
      <span className={`pill ed-state ${state.tone}`}>
        {active && <Loader2 size={11} className="spin" />} <span>{state.label}</span>
      </span>
      <span className="muted ed-saved" role="status">{ed.saving ? "Saving…" : ed.unsaved ? "Not saved" : ed.edit ? "Saved" : ""}</span>
      <div className="ed-top-actions">
        <button type="button" className="icon-btn" disabled={!ed.canUndo || ed.busy || active} aria-label="Undo" title="Undo (⌘Z)" onClick={ed.undo}><Undo2 size={16} /></button>
        <button type="button" className="icon-btn" disabled={!ed.canRedo || ed.busy || active} aria-label="Redo" title="Redo (⇧⌘Z)" onClick={ed.redo}><Redo2 size={16} /></button>
        <Menu items={[
          { label: "Rename", icon: Pencil, onClick: () => setEditing(true) },
          { label: "Render a quick draft", icon: Scissors, disabled: active || !ed.edit, onClick: () => onRender("prototype") },
          { label: "Render full quality", icon: Wand2, disabled: active || !ed.edit, onClick: () => onRender("final") },
          { label: "Make a copy", icon: Copy, disabled: active || !ed.edit, onClick: onCopy },
          { label: "New video", icon: Plus, onClick: onNew },
          { label: "Delete video", icon: Trash2, danger: true, disabled: active, onClick: onDelete },
        ]} />
        {reel.status === "review" && reel.quality !== "prototype" ? (
          <button type="button" className="btn btn-primary" onClick={onFinal}><Check size={15} /> Review</button>
        ) : reel.status === "approved" ? (
          <button type="button" className="btn btn-primary" onClick={onFinal}><Send size={15} /> Post</button>
        ) : (
          <button type="button" className="btn btn-primary" disabled={active || !ed.edit} onClick={() => onRender("final")}>
            <Wand2 size={15} /> {reel.status === "rendering" ? "Rendering" : reel.status === "review" ? "Render full quality" : "Render"}
          </button>
        )}
      </div>
    </header>
  );
}
