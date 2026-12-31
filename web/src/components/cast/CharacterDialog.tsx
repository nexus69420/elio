import { useEffect, useRef, useState } from "react";
import { Loader2, Volume2, X } from "lucide-react";
import { API, ApiHttpError, api, errorText, getActor, getApiToken, type CastMember, type Character, type StudioCast } from "../../api";
import { Dialog } from "../ui";
import { asMember, cleanName } from "./cast";
import { Portrait } from "./Portrait";

const COLOURS = ["#e8a21f", "#e8645a", "#7d2338", "#9b86c9", "#4d6a92", "#2f8f86", "#6f9a52", "#27315c", "#222831", "#f3ead9"];
// the Mac's joke voices are left out
const JOKES = /^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Wobble|Good News|Jester|Organ|Superstar|Trinoids|Whisper|Zarvox)/;
const COMMON = /\((English|Hindi)|^(Samantha|Daniel|Karen|Moira|Tessa|Rishi|Tara|Aman|Fred|Junior|Kathy|Ralph|Lekha|Kiyara)$/;
const heads = (all: Character[]) => all.filter((c) => !c.mine);

/** Change a character: who they are, their name, clothes and voice. `onUse` gets the result; it can also be kept for later. */
export function CharacterDialog({ cast, member, action, swap = false, onUse, onKept, onClose }: {
  cast: StudioCast; member: CastMember; action: (name: string) => string; swap?: boolean;
  onUse: (m: CastMember) => void; onKept: () => void; onClose: () => void;
}) {
  const [who, setWho] = useState(member);
  const [from, setFrom] = useState(member); // what was picked, before any change to it
  const [voices, setVoices] = useState<string[]>([]);
  const [eleven, setEleven] = useState<{ id: string; name: string; group: string }[]>([]); // when ElevenLabs reads new videos
  const [keep, setKeep] = useState(true);
  const [busy, setBusy] = useState<"" | "save" | "voice">("");
  const [error, setError] = useState("");
  const sound = useRef<HTMLAudioElement | null>(null);
  const set = (part: Partial<CastMember>) => setWho((w) => ({ ...w, ...part }));
  const base = heads(cast.characters).find((c) => c.character === who.character)!;
  const changed = (["character", "name", "voice", "outfit", "color"] as const).some((k) => who[k] !== from[k]);

  useEffect(() => {
    api<string[]>("/v1/studio/voices").then((v) => setVoices(v.filter((x) => !JOKES.test(x)))).catch(() => undefined);
    api<typeof eleven>("/v1/studio/elevenlabs/voices").then(setEleven).catch(() => undefined);
    return () => { sound.current?.pause(); };
  }, []);

  async function hear() {
    setBusy("voice");
    setError("");
    try {
      const headers: Record<string, string> = { "Content-Type": "application/json", "X-Actor": getActor() };
      const token = getApiToken();
      if (token) headers["X-API-Key"] = token;
      const res = await fetch(`${API}/v1/studio/characters/voice`, { method: "POST", headers, body: JSON.stringify(who) });
      if (!res.ok) throw new ApiHttpError(res.status, await res.text());
      const url = URL.createObjectURL(await res.blob());
      sound.current?.pause();
      sound.current = new Audio(url);
      sound.current.onended = () => URL.revokeObjectURL(url);
      await sound.current.play();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy("");
    }
  }

  async function use() {
    const next = { ...who, name: cleanName(who.name) || base.name };
    setBusy("save");
    try {
      if (keep && changed) {
        const same = next.saved;
        const kept = await api<Character>(`/v1/studio/characters${same ? `/${next.saved}` : ""}`, { method: same ? "PUT" : "POST", body: JSON.stringify(next) });
        next.saved = kept.id;
        onKept();
      }
      onUse(next);
    } catch (e) {
      setError(errorText(e));
      setBusy("");
    }
  }

  return (
    <Dialog label={`Change ${member.name}`} onClose={onClose} className="dialog char-dialog">
      <button type="button" className="icon-btn cat-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
      <div className="char-stage"><Portrait who={who} live /></div>
      <div className="char-form">
        {swap && (
          <div className="char-heads" role="radiogroup" aria-label="Character">
            {cast.characters.filter((c) => c.art === member.art).map((c) => (
              <button key={c.id} type="button" role="radio" aria-checked={c.mine ? who.saved === c.id : !who.saved && who.character === c.character} title={c.name} aria-label={c.name}
                onClick={() => { setWho(asMember(c)); setFrom(asMember(c)); }}><Portrait who={c} /></button>
            ))}
          </div>
        )}
        <label className="char-field"><span>Name</span>
          <input value={who.name} maxLength={18} onChange={(e) => set({ name: e.target.value })} placeholder={base.name} /></label>
        <div className="char-field"><span id="char-outfit">{member.art === "3d" ? "Extra" : "Outfit"}</span>
          <div className="char-outfits" role="radiogroup" aria-labelledby="char-outfit">
            {cast.outfits.filter((o) => o.art === member.art).map((o) => (
              <button key={o.id} type="button" role="radio" aria-checked={who.outfit === o.id} className={who.outfit === o.id ? "on" : ""} onClick={() => set({ outfit: o.id })}>{o.name}</button>
            ))}
          </div>
        </div>
        <div className="char-field"><span id="char-colour">Colour</span>
          <div className="char-colours" role="group" aria-labelledby="char-colour">
            {COLOURS.map((c) => <button key={c} type="button" aria-label={`Colour ${c}`} aria-pressed={who.color === c} style={{ background: c }} onClick={() => set({ color: c })} />)}
            <input type="color" value={who.color} aria-label="Any other colour" title="Any other colour" onChange={(e) => set({ color: e.target.value })} />
          </div>
        </div>
        <div className="char-field"><label htmlFor="char-voice">Voice</label>
          <div className="char-voice">
            <select id="char-voice" value={who.voice} onChange={(e) => set({ voice: e.target.value })}>
              <option value="">{base.name}'s own voice</option>
              {eleven.length > 0 && [...new Set(eleven.map((v) => v.group))].map((g) => (
                <optgroup key={g} label={g}>{eleven.filter((v) => v.group === g).map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</optgroup>
              ))}
              {!eleven.length && who.voice.startsWith("el:") && <option value={who.voice}>ElevenLabs voice (not connected)</option>}
              {!eleven.length && [["English and Hindi", true], ["Other languages", false]].map(([label, common]) => (
                <optgroup key={String(label)} label={String(label)}>{voices.filter((v) => COMMON.test(v) === common).map((v) => <option key={v} value={v}>{v}</option>)}</optgroup>
              ))}
            </select>
            <button type="button" className="btn btn-secondary" disabled={!!busy} onClick={hear}>{busy === "voice" ? <Loader2 size={15} className="spin" /> : <Volume2 size={15} />} Hear</button>
          </div>
        </div>
        {changed && (
          <label className="char-keep"><input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} /> Remember for my next videos</label>
        )}
        {error && <div className="alert" role="alert">{error}</div>}
        <button type="button" className="btn btn-primary btn-lg" disabled={!!busy} onClick={use}>{action(cleanName(who.name) || base.name)}</button>
      </div>
    </Dialog>
  );
}
