import { useEffect, useRef, useState } from "react";
import { ArrowUp, Check, ChevronDown, Loader2 } from "lucide-react";
import { INTENSITY_OPTIONS, Intensity } from "../lib/intensity";
import { AgentPreset } from "../api";

const MODE: Record<Intensity, { label: string; hint: string }> = {
  quick: { label: "Quick", hint: "A direct answer, no tools" },
  assist: { label: "Auto", hint: "Uses tools only when it needs them" },
  work: { label: "Team", hint: "Several agents plan and do the job" },
  deep: { label: "Deep", hint: "The most thorough; always asks before acting" },
};

export function ComposerBar({
  value, onChange, onSend, busy, waiting, intensity, onIntensity, packId, onPack, askBeforeActing, onAskBeforeActing, presets,
}: {
  value: string;
  onChange: (v: string) => void;
  onSend: () => void;
  busy?: boolean;
  /** Elio is waiting for an approval, not working. */
  waiting?: boolean;
  intensity: Intensity;
  onIntensity: (v: Intensity) => void;
  packId: string;
  onPack: (v: string) => void;
  askBeforeActing: boolean;
  onAskBeforeActing: (v: boolean) => void;
  presets: AgentPreset[];
}) {
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!menu.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);

  useEffect(() => {
    const el = input.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, 28), 180)}px`;
  }, [value]);

  const pack = presets.find((p) => p.id === packId);
  function pickMode(id: Intensity) {
    onIntensity(id);
    onPack("");
    if (id === "quick") onAskBeforeActing(false);
    if (id === "deep" || id === "work") onAskBeforeActing(true);
    setOpen(false);
  }

  return (
    <div className="composer">
      <textarea
        ref={input}
        className="composer-input"
        value={value}
        aria-label="Message Elio"
        placeholder="Ask for hooks, a script, a content plan…"
        rows={1}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            onSend();
          }
        }}
      />
      <div className="composer-bar">
        <label className="check" title="Elio shows its plan and waits for your OK">
          <input type="checkbox" checked={askBeforeActing} onChange={(e) => onAskBeforeActing(e.target.checked)} />
          <span>Ask me before acting</span>
        </label>
        <div className="composer-mode" ref={menu}>
          <button type="button" className="btn btn-ghost btn-sm" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
            {pack?.name || MODE[intensity].label} <ChevronDown size={14} />
          </button>
          {open && (
            <div className="menu-list composer-menu" role="menu">
              {INTENSITY_OPTIONS.map((o) => (
                <button key={o.id} type="button" role="menuitemradio" aria-checked={!packId && intensity === o.id} onClick={() => pickMode(o.id)}>
                  <span>{MODE[o.id].label}<small>{MODE[o.id].hint}</small></span>
                  {!packId && intensity === o.id && <Check size={15} />}
                </button>
              ))}
              {presets.length > 0 && <h4>Agent packs</h4>}
              {presets.map((p) => (
                <button key={p.id} type="button" role="menuitemradio" aria-checked={packId === p.id} onClick={() => { onPack(p.id); setOpen(false); }}>
                  <span>{p.name}</span>{packId === p.id && <Check size={15} />}
                </button>
              ))}
            </div>
          )}
        </div>
        <button type="button" className="composer-send" disabled={busy || !value.trim()} onClick={onSend} aria-label="Send">
          {busy && !waiting ? <Loader2 size={16} className="spin" /> : <ArrowUp size={17} strokeWidth={2.4} />}
        </button>
      </div>
    </div>
  );
}
