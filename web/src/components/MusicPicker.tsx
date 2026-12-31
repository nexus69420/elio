import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { API, api } from "../api";

export type Track = { id: string; name: string; mood: string };

/** Elio's own tracks, to listen to and choose from. */
export function MusicPicker({ value, onPick, disabled }: { value: string; onPick: (id: string) => void; disabled?: boolean }) {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [playing, setPlaying] = useState("");
  const sound = useRef<HTMLAudioElement>(null);
  useEffect(() => { api<Track[]>("/v1/studio/music").then(setTracks).catch(() => undefined); }, []);
  function listen(id: string) {
    const el = sound.current!;
    if (playing === id) { el.pause(); setPlaying(""); return; }
    el.src = `${API}/studio-media/music/${id}.wav`;
    el.volume = 0.6;
    setPlaying(id);
    el.play().catch(() => setPlaying(""));
  }
  return (
    <div className="music-list" role="group" aria-label="Elio's music">
      {tracks.map((t) => (
        <div key={t.id} className={value === t.id ? "on" : ""}>
          <button type="button" className="icon-btn" aria-label={playing === t.id ? `Stop ${t.name}` : `Listen to ${t.name}`} onClick={() => listen(t.id)}>{playing === t.id ? <Pause size={14} /> : <Play size={14} />}</button>
          <button type="button" className="music-pick" aria-pressed={value === t.id} disabled={disabled} onClick={() => onPick(value === t.id ? "" : t.id)}><strong>{t.name}</strong><small>{t.mood}</small></button>
        </div>
      ))}
      <audio ref={sound} loop />
    </div>
  );
}
