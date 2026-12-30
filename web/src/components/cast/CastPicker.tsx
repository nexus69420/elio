import { useState } from "react";
import { Check, Pencil } from "lucide-react";
import { api, type Art, type CastMember, type Character, type StudioCast } from "../../api";
import { useToast } from "../ui";
import { asMember } from "./cast";
import { CharacterDialog } from "./CharacterDialog";
import { Portrait } from "./Portrait";

const isOne = (m: CastMember, c: Character) => (c.mine ? m.saved === c.id : !m.saved && m.character === c.character);

/** Pick who is in the video, in the order they speak. The pencil changes a character. */
export function CastPicker({ cast, art, value, onChange, onReload }: {
  cast: StudioCast | null; art: Art; value: CastMember[]; onChange: (m: CastMember[]) => void; onReload: () => void;
}) {
  const [open, setOpen] = useState<Character | null>(null);
  const [hover, setHover] = useState("");
  const toast = useToast();
  const most = cast?.most[art] || 1;
  const full = !!cast && value.length >= most;

  function toggle(c: Character) {
    const at = value.findIndex((m) => isOne(m, c));
    if (at >= 0) { if (value.length > 1) onChange(value.filter((_, n) => n !== at)); }
    else if (value.length === 1 || !full) onChange([...value, asMember(c)]);
  }

  async function remove(c: Character) {
    await api(`/v1/studio/characters/${c.id}`, { method: "DELETE" });
    const left = value.filter((m) => m.saved !== c.id);
    onChange(left.length ? left : [asMember(cast!.characters.find((x) => !x.mine && x.art === art)!)]);
    onReload();
    toast(`${c.name} removed`, { label: "Undo", onClick: async () => { await api(`/v1/studio/characters/${c.id}/restore`, { method: "POST" }); onReload(); } });
  }

  return (
    <section className="cast" aria-label="Choose characters">
      <div className="home-look-head">
        <h2 className="section-title">Who is in it?</h2>
        <span className="muted">{value.length > 1 ? `${value.map((m) => m.name).join(", ")}: they talk to each other` : most > 2 ? `Pick one, or up to ${most} for a conversation` : "Pick one, or two for a conversation"}</span>
      </div>
      <div className="cast-row">
        {cast?.characters.filter((c) => c.art === art).map((c) => {
          const at = value.findIndex((m) => isOne(m, c));
          const shown = at >= 0 ? value[at] : c;
          return (
            <div key={c.id} className={`cast-card ${at >= 0 ? "on" : ""}`} onMouseEnter={() => setHover(c.id)} onMouseLeave={() => setHover("")}>
              <button type="button" className="cast-pick" aria-pressed={at >= 0} disabled={at < 0 && full} title={c.about} onClick={() => toggle(c)}>
                <Portrait who={shown} live={hover === c.id} />
                {at >= 0 && <i>{value.length > 1 ? at + 1 : <Check size={13} strokeWidth={3} />}</i>}
                <span>{shown.name}</span>
              </button>
              <button type="button" className="cast-edit" aria-label={`Change ${shown.name}`} title="Name, outfit, colour, voice" onClick={() => setOpen(c)}><Pencil size={13} /></button>
              {c.mine && <button type="button" className="cast-remove" aria-label={`Remove ${shown.name}`} title="Remove" onClick={() => remove(c)}>&times;</button>}
            </div>
          );
        })}
        {!cast && Array.from({ length: 8 }, (_, i) => <div key={i} className="cast-card"><span className="portrait skeleton" /></div>)}
      </div>
      {open && cast && (
        <CharacterDialog cast={cast} member={value.find((m) => isOne(m, open)) || asMember(open)} action={(n) => `Use ${n}`} onKept={onReload} onClose={() => setOpen(null)}
          onUse={(m) => {
            const at = value.findIndex((x) => isOne(x, open));
            onChange(at >= 0 ? value.map((x, n) => (n === at ? m : x)) : full || value.length === 1 ? [...value.slice(0, -1), m] : [...value, m]);
            setOpen(null);
          }} />
      )}
    </section>
  );
}
