/** Splitting, joining and cutting storyboard lines. The words and their timing never change here. */
import type { EditLine, StudioEdit } from "../../api";
import { lineText } from "./shared";

const bare = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, "");

/** Drop what pointed at words the line no longer has, and give it words of its own to show. */
function tidy(edit: StudioEdit, line: EditLine) {
  const inside = (i: number) => i < 0 || (i >= line.first && i <= line.last);
  if (!inside(line.zoom_word)) { line.zoom_word = -1; if (line.camera === "punch") line.camera = "hold"; }
  line.hits = (line.hits || []).filter((h) => inside(h.word));
  if (!line.card) return;
  const said = new Set(edit.words.slice(line.first, line.last + 1).map((w) => bare(w.text)));
  if (line.card.headline.split(/\s+/).every((w) => !bare(w) || said.has(bare(w)))) return;
  line.card = { ...line.card, kind: "point", headline: lineText(edit, line).split(/\s+/).slice(0, 7).join(" ").replace(/[.,;:!।]+$/, ""), highlight: "", items: [], stat: "" };
}

/** Split so that word `at` starts the second half. */
export function splitLine(edit: StudioEdit, id: string, at: number) {
  const n = edit.lines.findIndex((l) => l.id === id), line = edit.lines[n];
  if (!line || at <= line.first || at > line.last) return;
  const next: EditLine = { ...structuredClone(line), id: `ln_${Math.random().toString(16).slice(2, 8)}`, first: at, why: "" };
  line.last = at - 1;
  edit.lines.splice(n + 1, 0, next);
  tidy(edit, line);
  tidy(edit, next);
}

export function joinNext(edit: StudioEdit, id: string) {
  const n = edit.lines.findIndex((l) => l.id === id), line = edit.lines[n], next = edit.lines[n + 1];
  if (!line || !next) return;
  line.last = next.last;
  line.hits = [...(line.hits || []), ...(next.hits || [])].slice(0, 1);
  edit.lines.splice(n + 1, 1);
}

/** Two people never share a line, so theirs can't be joined. */
export const canJoin = (edit: StudioEdit, id: string) => {
  const n = edit.lines.findIndex((l) => l.id === id), a = edit.lines[n], b = edit.lines[n + 1];
  return !!a && !!b && (a.card?.speaker || 0) === (b.card?.speaker || 0);
};

/** Move the edge between a line and the next one so that the next starts at word `at`. */
export function moveEdge(edit: StudioEdit, id: string, at: number) {
  const n = edit.lines.findIndex((l) => l.id === id), a = edit.lines[n], b = edit.lines[n + 1];
  if (!a || !b || at <= a.first || at > b.last || at === b.first) return;
  a.last = at - 1;
  b.first = at;
  tidy(edit, a);
  tidy(edit, b);
}

export const isCut = (edit: StudioEdit, line: EditLine) => edit.words.slice(line.first, line.last + 1).every((w) => w.cut || (w.filler && edit.cut_fillers));

export function cutLine(edit: StudioEdit, id: string, cut: boolean) {
  const line = edit.lines.find((l) => l.id === id);
  if (line) for (let i = line.first; i <= line.last; i++) edit.words[i].cut = cut;
}
