import type { StudioEdit } from "../../api";

const LETTER = "\\p{L}\\p{N}\\p{M}";
const EDGES = new RegExp(`^[^${LETTER}]+|[^${LETTER}]+$`, "gu");

/** The word without the punctuation around it. */
export const core = (text: string) => text.replace(EDGES, "") || text;
const same = (a: string, b: string) => core(a).toLowerCase() === core(b).toLowerCase();

/** How many other times the word at `i` is said. */
export const others = (edit: StudioEdit, i: number) => edit.words.filter((w, k) => k !== i && same(w.text, edit.words[i].text)).length;

/** Write the word at `i` differently, and wherever else it shows: the same word elsewhere when `all`, and the cards.
 * Only the writing changes, so words, timing and sound stay as they are. */
export function respell(edit: StudioEdit, i: number, typed: string, all: boolean) {
  const text = typed.replace(/\s+/g, " ").trim().slice(0, 60);
  const old = edit.words[i].text;
  if (!text || text === old) return;
  const from = core(old), to = core(text);
  const find = new RegExp(`(?<![${LETTER}])${from.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![${LETTER}])`, "giu");
  const swap = (s: string) => s.replace(find, () => to);
  edit.words.forEach((w, k) => {
    if (k === i) { w.text = text; w.filler = false; }
    else if (all && same(w.text, old)) w.text = swap(w.text);
  });
  if (from === to) return; // only the punctuation changed
  for (const line of edit.lines) {
    if (!all && (i < line.first || i > line.last)) continue;
    if (line.why) line.why = swap(line.why);
    line.hits.forEach((h) => { h.text = swap(h.text); });
    const card = line.card;
    if (!card) continue;
    for (const key of ["kicker", "headline", "highlight", "body", "stat", "voiceover"] as const) if (card[key]) card[key] = swap(card[key]!);
    if (card.items) card.items = card.items.map(swap);
  }
}
