/** What a video is called and what state it is in, said the same way on every page. */
import type { Reel } from "../api";

export const WORKING = ["queued", "scripting", "voicing", "building", "rendering", "ingesting"];

export function videoTitle(r: Reel): string {
  return r.name || r.post_kit?.title || r.storyboard?.title || r.prompt || "Untitled video";
}

export const MODE_LABEL: Record<string, string> = {
  talking_head: "My video", voiceover: "From a recording", faceless: "Animated", broll: "Pictures and voice",
};

export type VideoState = { label: string; tone: "" | "good" | "warn" | "bad"; group: "working" | "todo" | "ready" | "scheduled" | "posted" | "failed" };

export function videoState(r: Reel): VideoState {
  const posts = r.posts || [];
  if (posts.some((p) => p.status === "scheduled" || p.status === "posting")) return { label: "Scheduled", tone: "warn", group: "scheduled" };
  if (posts.some((p) => p.status === "posted")) return { label: "Posted", tone: "good", group: "posted" };
  if (WORKING.includes(r.status)) return { label: r.stage_detail || "Working", tone: "warn", group: "working" };
  if (r.status === "failed") return { label: "Needs a fix", tone: "bad", group: "failed" };
  if (r.status === "review" && r.quality === "prototype") return { label: "Draft ready", tone: "warn", group: "todo" };
  if (r.status === "review") return { label: "Ready to review", tone: "warn", group: "todo" };
  if (r.status === "approved") return { label: "Approved", tone: "good", group: "ready" };
  if (r.status === "rejected") return { label: "Rejected", tone: "bad", group: "todo" };
  return { label: "Editing", tone: "", group: "todo" };
}
