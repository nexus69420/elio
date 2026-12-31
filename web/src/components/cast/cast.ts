/** The cast: what every page that shows characters shares. */
import { useCallback, useEffect, useState } from "react";
import { api, type Art, type CastMember, type Character, type StudioCast } from "../../api";

export const asMember = (c: Character | CastMember): CastMember => ({
  character: c.character, name: c.name, voice: c.voice, outfit: c.outfit, color: c.color, saved: "mine" in c ? (c.mine ? c.id : "") : c.saved || "", art: c.art,
});
/** Which cast plays in a style, by the section it is in. */
export const artOf = (section?: string): Art | null => (section === "host" ? "2d" : section === "cast3d" ? "3d" : null);
export const cleanName = (name: string) => name.replace(/[\s:]+/g, " ").trim().slice(0, 18);

let known: StudioCast | null = null;

/** Every character that can be picked. The list is kept between pages, so it shows at once. */
export function useCast() {
  const [cast, setCast] = useState<StudioCast | null>(known);
  const reload = useCallback(async () => {
    known = await api<StudioCast>("/v1/studio/characters");
    setCast(known);
    return known;
  }, []);
  useEffect(() => { reload().catch(() => undefined); }, [reload]);
  return { cast, reload };
}

/** Characters chosen on the Styles page, waiting for Home. */
let waiting: CastMember[] | null = null;
export const sendCastHome = (members: CastMember[]) => { waiting = members; };
export const takeCast = () => { const m = waiting; waiting = null; return m; };

const NAMED = /^\s*([A-Z\u0900-\u097F][\w\u0900-\u097F .']{0,18}?)\s*:\s+(.+)$/;
export const namesIn = (script: string) => [...new Set(script.split("\n").map((l) => NAMED.exec(l)?.[1].trim()).filter((n): n is string => !!n))];

/** An example script said by the characters that were picked, whoever it was written for. */
export function exampleFor(cast: CastMember[], own: string, all: string[]) {
  const talk = cast.length > 1;
  const text = [own, ...all].find((s) => s && (namesIn(s).length > 1) === talk) || own;
  if (!talk) return text;
  return text.split("\n").map((l, n) => { const m = NAMED.exec(l); return m ? `${cast[n % cast.length].name}: ${m[2]}` : l; }).join("\n");
}
