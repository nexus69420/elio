import type { EditLine, LayoutId, StudioEdit } from "../../api";

export type Step = "style" | "trim" | "story" | "design" | "final";

export const LAYOUT_COLOR: Record<LayoutId, string> = {
  face: "#5b6b82", popin: "#b56a22", split: "#2382d6", pip: "#7a59d6", broll: "#2a8f5b", explainer: "#cc3f66",
  wall: "#1f8a7f", chat: "#3f69e0", bars: "#947510", stack: "#a944bd", quote: "#96602f", typer: "#338547",
};

export function fmt(t: number) {
  const m = Math.floor(t / 60);
  return `${m}:${(t - m * 60).toFixed(1).padStart(4, "0")}`;
}

export function lineText(edit: StudioEdit, line: EditLine) {
  return edit.words.slice(line.first, line.last + 1).map((w) => w.text).join(" ");
}
