import { ExternalLink, Loader2, Pencil, Trash2 } from "lucide-react";
import type { Reel } from "../../api";
import { Menu } from "../../components/ui";
import { VideoThumb } from "../../components/VideoThumb";
import { MODE_LABEL, videoState, videoTitle } from "../../lib/videos";

export function videoLength(sec: number) {
  const s = Math.round(sec);
  return s > 0 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}` : "";
}

export function VideoCard({ reel, onOpen, onRename, onDelete }: {
  reel: Reel; onOpen: () => void; onRename: () => void; onDelete: () => void;
}) {
  const state = videoState(reel);
  const title = videoTitle(reel);
  const length = videoLength(reel.duration_sec);
  const kind = MODE_LABEL[reel.mode || "faceless"] || "Video";
  return (
    <article className="lib-card">
      <button type="button" className="lib-open" onClick={onOpen} title={title}>
        <span className="lib-cover">
          <VideoThumb reel={reel} />
          {length && <span className="lib-length">{length}</span>}
        </span>
        <strong className="lib-title">{title}</strong>
        <span className="lib-kind">{reel.parent_id ? `${kind}, revised` : kind}</span>
        <span className={`lib-state ${state.tone}`}>
          {state.group === "working" ? <Loader2 size={12} className="spin" /> : <i />}
          <span>{state.label}</span>
        </span>
      </button>
      <Menu
        label={`Actions for ${title}`}
        items={[
          { label: "Open", icon: ExternalLink, onClick: onOpen },
          { label: "Rename", icon: Pencil, onClick: onRename },
          { label: "Delete", icon: Trash2, onClick: onDelete, danger: true },
        ]}
      />
    </article>
  );
}
