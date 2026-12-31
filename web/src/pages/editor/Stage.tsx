import { forwardRef, useLayoutEffect, useRef, useState } from "react";
import { Loader2, Pause, Play, SkipBack, SkipForward, Volume2, VolumeX } from "lucide-react";
import { fmt } from "./shared";

/** The preview, as large as its area allows, with the transport under it. */
export const Stage = forwardRef<HTMLIFrameElement, {
  src: string; waiting: string; failed: boolean; time: number; total: number; playing: boolean; muted: boolean;
  onLoad: () => void; onPlay: () => void; onMute: () => void; onSeek: (t: number) => void;
}>(function Stage({ src, waiting, failed, time, total, playing, muted, onLoad, onPlay, onMute, onSeek }, frame) {
  const area = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const el = area.current!;
    const fit = () => setWidth(Math.floor(Math.min(el.clientWidth, (el.clientHeight * 9) / 16)));
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  return (
    <div className="ed-stage">
      <div className="ed-stage-area" ref={area}>
        <div className="ed-screen" style={{ width, height: (width * 16) / 9 }}>
          {src ? (
            <>
              <iframe key={src} ref={frame} title="Live preview" src={src} onLoad={onLoad} allow="autoplay" tabIndex={-1} style={{ transform: `scale(${width / 1080})` }} />
              <button type="button" className="ed-screen-hit" onClick={onPlay} tabIndex={-1} aria-hidden="true" />
            </>
          ) : (
            <div className="ed-screen-wait">
              {!failed && <Loader2 size={22} className="spin" />}
              <span>{waiting}</span>
            </div>
          )}
        </div>
      </div>
      <div className="ed-transport">
        <span className="mono">{fmt(time)}</span>
        <button type="button" className="icon-btn" onClick={() => onSeek(Math.max(time - 3, 0))} aria-label="Back 3 seconds" title="Back 3 seconds"><SkipBack size={16} /></button>
        <button type="button" className="icon-btn ed-play" onClick={onPlay} aria-label={playing ? "Pause" : "Play"} title="Space">
          {playing ? <Pause size={17} /> : <Play size={17} />}
        </button>
        <button type="button" className="icon-btn" onClick={() => onSeek(Math.min(time + 3, total))} aria-label="Forward 3 seconds" title="Forward 3 seconds"><SkipForward size={16} /></button>
        <button type="button" className="icon-btn" onClick={onMute} aria-label={muted ? "Turn sound on" : "Mute"} title={muted ? "Turn sound on" : "Mute"}>
          {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
        </button>
        <span className="mono muted">{fmt(total)}</span>
      </div>
    </div>
  );
});
