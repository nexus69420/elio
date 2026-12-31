import { useState } from "react";
import { Film } from "lucide-react";
import { API, type Reel } from "../api";

/** A video's cover frame (9:16, fills its container's width). Shows a plain tile until there is footage. */
export function VideoThumb({ reel }: { reel: Reel }) {
  const src = `${API}/studio-media/${reel.id}/${reel.media_token}/cover.jpg?v=${encodeURIComponent(reel.updated_at)}`;
  const [failed, setFailed] = useState("");
  return (
    <div className="video-thumb">
      {failed === src ? <Film size={22} strokeWidth={1.5} /> : <img src={src} alt="" loading="lazy" onError={() => setFailed(src)} />}
    </div>
  );
}
