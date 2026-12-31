export const API = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000";

const LS_TOKEN = "orch_api_token";
const LS_ACTOR = "orch_actor";

export class ApiConnectionError extends Error {
  constructor() { super("Cannot reach Elio's local backend. Check that the API is running."); }
}

export class ApiHttpError extends Error {
  constructor(public status: number, detail: string) { super(`${status} ${detail}`); }
}

export function getApiToken() {
  return localStorage.getItem(LS_TOKEN) || "";
}

export function setApiToken(token: string) {
  if (token) localStorage.setItem(LS_TOKEN, token);
  else localStorage.removeItem(LS_TOKEN);
}

export function getActor() {
  return localStorage.getItem(LS_ACTOR) || "operator";
}

export function setActor(actor: string) {
  localStorage.setItem(LS_ACTOR, actor || "operator");
}

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  const token = getApiToken();
  if (token) headers["X-API-Key"] = token;
  headers["X-Actor"] = getActor();

  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { ...options, headers });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiConnectionError();
  }
  if (!res.ok) throw new ApiHttpError(res.status, await res.text());
  return res.json();
}

/** Authenticated text download (e.g. a style preview page for an iframe srcdoc). */
export async function apiText(path: string): Promise<string> {
  const headers: Record<string, string> = { "X-Actor": getActor() };
  const token = getApiToken();
  if (token) headers["X-API-Key"] = token;
  const res = await fetch(`${API}${path}`, { headers });
  if (!res.ok) throw new ApiHttpError(res.status, await res.text());
  return res.text();
}

/** Authenticated binary download (e.g. a rendered video) as an object URL. Caller revokes it. */
export async function apiObjectUrl(path: string): Promise<string> {
  const headers: Record<string, string> = { "X-Actor": getActor() };
  const token = getApiToken();
  if (token) headers["X-API-Key"] = token;
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { headers });
  } catch {
    throw new ApiConnectionError();
  }
  if (!res.ok) throw new ApiHttpError(res.status, await res.text());
  return URL.createObjectURL(await res.blob());
}

/** Multipart upload (files + fields). */
export async function apiForm<T = any>(path: string, form: FormData, method = "POST"): Promise<T> {
  const headers: Record<string, string> = { "X-Actor": getActor() };
  const token = getApiToken();
  if (token) headers["X-API-Key"] = token;
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { method, body: form, headers });
  } catch {
    throw new ApiConnectionError();
  }
  if (!res.ok) throw new ApiHttpError(res.status, await res.text());
  return res.json();
}

/** Human-readable message from an API error ("422 {detail}" -> detail). */
export function errorText(e: any): string {
  const raw = String(e?.message || e);
  const m = raw.match(/^\d{3} (.*)$/s);
  if (!m) return raw;
  try {
    const body = JSON.parse(m[1]);
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d: any) => d.msg).join("; ");
  } catch {
    /* not JSON */
  }
  return m[1];
}

export type VideoMode = "faceless" | "talking_head" | "voiceover" | "broll";
export type LayoutId =
  | "face" | "popin" | "split" | "pip" | "broll" | "explainer"
  | "wall" | "chat" | "bars" | "stack" | "quote" | "typer";

export type HitId = "bigword" | "counter" | "flash" | "lowerthird";

export type LineHit = { block: HitId; word: number; text: string };

export type StudioAsset = {
  id: string;
  kind: "video" | "image" | "audio";
  role: "source" | "broll" | "music";
  name: string;
  path: string;
  duration: number;
  width: number;
  height: number;
};

export type EditWord = { text: string; start: number; end: number; cut: boolean; filler: boolean };

export type EditLine = {
  id: string;
  first: number;
  last: number;
  layout: LayoutId;
  camera: "hold" | "push" | "pull" | "punch";
  card: StudioScene | null;
  broll: string;
  broll_start?: number;
  mood?: string;
  zoom_word: number;
  media: string[];
  hits: LineHit[];
  why: string;
};

export type ScriptLine = { id: string; say: string; speaker: number };

export type StudioEdit = {
  source: string;
  language: string;
  words: EditWord[];
  lines: EditLine[];
  max_pause: number;
  cut_fillers: boolean;
  grade: string;
  caption: string;
  caption_words: number;
  caption_place?: string;
  caption_size?: number;
  accent: string;
  music: string;
  music_volume: number;
  sfx: boolean;
  notes: string[];
};

export type StudioTimeline = {
  total: number;
  lines: { id: string; n: number; start: number; end: number; layout: LayoutId }[];
  words: Record<string, [number, number]>;
  zooms: number[];
  removed_sec: number;
  segments: number;
};

export type StudioLayouts = {
  layouts: {
    id: LayoutId; letter: string; name: string; hint: string; needs: string;
    faceless: boolean; uses_card: boolean; camera_moves: boolean; cam: string;
  }[];
  hits: { id: HitId; name: string; hint: string; needs: string; length: number }[];
  grades: { id: string; name: string }[];
  captions: { id: string; name: string }[];
  cameras: { id: string; name: string }[];
};

export type StudioScene = {
  kind: string;
  kicker: string;
  headline: string;
  highlight: string;
  body: string;
  items: string[];
  stat: string;
  voiceover: string;
  speaker?: number; // who says it, in a script with more than one voice
  name?: string;
};

/** The two casts. They are drawn differently, so they never share a video. */
export type Art = "2d" | "3d";
/** A character as they appear in one video. Empty fields mean the character's own. */
export type CastMember = { character: string; name: string; voice: string; outfit: string; color: string; saved?: string; art?: Art };
/** A character that can be picked: one of Elio's, or one the creator changed and kept (`mine`). */
export type Character = CastMember & { id: string; about: string; mine: boolean; art: Art };
export type StudioCast = { characters: Character[]; outfits: { id: string; name: string; art: Art }[]; most: Record<Art, number> };

export type Reel = {
  id: string;
  prompt: string;
  name?: string;
  media_token?: string;
  style: string;
  parent_id: string;
  revision_note: string;
  status: string;
  stage_detail: string;
  error: string;
  storyboard: null | { title: string; cta_keyword: string; caption: string; hashtags: string[]; scenes: StudioScene[] };
  duration_sec: number;
  voice: string;
  scene_builder: string;
  builder_notes: string;
  agent_cost_usd: number;
  video_path: string;
  review?: { score?: number | null; notes?: string[]; checks?: Record<string, any>; critique?: boolean };
  posts?: StudioPost[];
  mode?: VideoMode;
  cast?: CastMember[];
  place?: string; // an editing style on characters: where they are filmed
  edit?: StudioEdit | null;
  assets?: StudioAsset[];
  quality?: string;
  post_kit?: { title?: string; caption?: string; hashtags?: string[]; covers?: string[] };
  created_at: string;
  updated_at: string;
};

export type StudioPost = {
  id: string;
  platform: "youtube" | "instagram" | string;
  status: string;
  scheduled_at: string;
  title: string;
  caption: string;
  privacy: string;
  url: string;
  error: string;
  updated_at: string;
};

export type StudioStyle = {
  id: string;
  name: string;
  tagline: string;
  description: string;
  sample_prompt: string;
  accent: string;
  bg: string;
  voice: string;
  recipe?: StyleRecipe;
  retired?: boolean; // no longer offered; videos made with it keep working
  mine?: boolean; // learned in Style Lab
  skin?: string;
  lab_id?: string;
  example?: { video: string; poster: string; seconds: number; typical_shot: number; footage?: string }; // rendered by Elio; `footage` labels a clip that is not ours
};

export type RecipeMove = { when: string; do: string; secs: number; ease: string; note: string };

export type StyleRecipe = {
  id: string;
  section: string;
  section_name: string;
  modes: string[];
  footage: string;
  fits: string[];
  rule: string;
  pace: { shot: [number, number]; label: string };
  moves: RecipeMove[];
  never: string[];
  captions: { preset: string; words: number };
  grade: string;
  blocks: string[];
  kind: "look" | "world" | "classic"; // edits your own video | draws its own characters | an older style
  speakers: number;
};

export type LabStatus = "scanning" | "reading" | "drafted" | "trying" | "ready" | "saved" | "failed";
export type LabEvidence = { field: string; value: any; source: "measured" | "estimated" | "guessed" | "seen"; why: string };
export type LabMatchPart = { key: string; label: string; unit: string; ref: number; got: number; score: number; group: "pace" | "footage" | "look" };
export type LabTry = {
  n: number;
  reel_id: string;
  media_token: string;
  video: string;
  footage: string;
  scan: Record<string, any>;
  match: { score: number; pace_score: number; parts: LabMatchPart[]; notes: string[]; within_pace: boolean; pace: [number, number]; shot: number };
  revision: string[];
  at: string;
};
export type LabRecipe = StyleRecipe & {
  name: string;
  skin: string;
  shots: { opener: string; cycle: string[]; no_face_opener: string; no_face_cycle: string[]; broll_every: number; cameras: string[]; hits_every: number };
  pace_full: { shot: [number, number]; longest_shot: number; longest_still: number; max_pause: number; line_words: number; min_line: number };
  sound: Record<string, any>;
};
export type LabStyle = {
  id: string;
  style_id: string;
  name: string;
  status: LabStatus;
  stage_detail: string;
  error: string;
  reference: { seconds?: number; speech?: { has_voice: boolean; words_per_sec?: number; speech_share?: number } };
  scan: { seconds?: number; cuts?: number[]; cuts_per_10s?: number; typical_shot?: number; longest_shot?: number; still_share?: number; longest_still?: number; motion?: number };
  look: { brightness?: number; saturation?: number; warmth?: number; palette?: string[]; accent?: string; caption_band?: string; caption_y?: number; text_share?: number };
  moments: { t: number; kind: string; frame: string }[];
  sheet: string;
  recipe: string;
  reader: string;
  evidence: LabEvidence[];
  tries: LabTry[];
  media_token: string;
  created_at: string;
  updated_at: string;
  info: LabRecipe | null; // the recipe, parsed (null while there is no valid draft)
};
export type LabFootage = { id: string; title: string; mode: string; seconds?: number };

export type CrewAgent = {
  id: string;
  name: string;
  stage: string;
  role: string;
  status: "live" | "planned";
  enabled: boolean;
  required: boolean;
  instructions: string;
  default_instructions: string;
  model: string;
  settings: Record<string, any>;
  customized: boolean;
};

export type SocialAccount = {
  configured: boolean;
  connected: boolean;
  client_id: string;
  client_secret: string;
  account: { id?: string; name?: string; page?: string; avatar?: string };
  connected_at: string;
  redirect_uri: string;
  setup: string[];
  notes: string;
};

export type StudioDoctor = {
  writer?: boolean; // a model is connected that can write scripts
  render_ready: boolean;
  checks: Record<string, { ok: boolean; detail: string; fix: string; optional?: boolean }>;
};

export type Task = {
  execution_mode?: "auto" | "chat" | "work";
  execution_path?: "chat" | "work" | "";
  parent_task_id?: string;
  id: string;
  prompt: string;
  title?: string;
  status: string;
  deliverable?: string;
  error?: string;
  created_at?: string;
  updated_at?: string;
  force_hitl?: boolean;
  preset_id?: string;
  created_by?: string;
};

export type Approval = {
  id: string;
  task_id: string;
  level: string;
  reason: string;
  proposed_action: string;
  status: string;
  actor?: string;
};

export type Health = {
  ok: boolean;
  postgres?: boolean;
  redis?: boolean;
  otel_enabled?: boolean;
  llm_provider?: string;
  llm?: { ok?: boolean; mode?: string; provider?: string; models?: string[] };
  mcp_tools?: string[];
  code_sandbox?: string;
  langsmith_tracing?: boolean;
  jaeger_ui?: string;
  auth_required?: boolean;
};

export type LLMSettings = {
  llm_provider: string;
  ollama_host: string;
  openai_base_url: string;
  openrouter_api_key_set: boolean;
  openrouter_supervisor_model: string;
  openrouter_specialist_model: string;
  openrouter_free_only: boolean;
  embedding_provider: "auto" | "none" | "ollama" | "openai";
  effective_embedding_provider: string;
  openai_api_key_set: boolean;
  openai_api_key_masked: string;
  anthropic_api_key_set: boolean;
  anthropic_api_key_masked: string;
  supervisor_model: string;
  specialist_model: string;
  embed_model: string;
  openai_supervisor_model: string;
  openai_specialist_model: string;
  openai_embed_model: string;
  anthropic_supervisor_model: string;
  anthropic_specialist_model: string;
  stub: boolean;
  presets: Record<
    string,
    {
      label: string;
      needs_api_key: boolean;
      supervisor_models: string[];
      specialist_models: string[];
      embed_models: string[];
      note?: string;
    }
  >;
  active_chat_models: { supervisor: string; specialist: string; embed: string };
};

export type CostRollup = {
  tasks: Array<{
    task_id: string;
    status: string;
    prompt_preview: string;
    cost_usd: number;
    total_tokens: number;
  }>;
  total_cost_usd: number;
  note?: string;
};

export type AuditEvent = {
  id: string;
  actor: string;
  action: string;
  task_id: string;
  resource_type: string;
  resource_id: string;
  detail: Record<string, unknown>;
  created_at?: string;
};

export type AgentProfile = {
  id: string;
  display_name: string;
  kind: string;
  instructions: string;
  output_contract: string;
  tools: string[];
  model: string;
  requires_hitl: boolean;
  enabled: boolean;
};

export type AgentPreset = {
  id: string;
  name: string;
  description: string;
  force_hitl: boolean;
  builtin: boolean;
  agent_ids: string[];
};

export type AgentsConfig = {
  agents: AgentProfile[];
  presets: AgentPreset[];
  active_preset_id?: string | null;
  available_tools: string[];
  defaults?: AgentProfile[];
};

export function statusTone(status: string): "good" | "warn" | "bad" | "muted" {
  if (["completed", "approved"].includes(status)) return "good";
  if (["failed", "rejected"].includes(status)) return "bad";
  if (["awaiting_approval", "reviewing", "executing", "planning", "queued"].includes(status)) return "warn";
  return "muted";
}

export function shortId(id: string) {
  return id.length > 16 ? `${id.slice(0, 12)}…` : id;
}

export function taskLabel(t: { id: string; title?: string; prompt?: string }) {
  if (t.title?.trim()) return t.title.trim();
  if (t.prompt?.trim()) {
    const p = t.prompt.trim().replace(/\s+/g, " ");
    return p.length > 56 ? `${p.slice(0, 56)}…` : p;
  }
  return shortId(t.id);
}

export function preview(text?: string, n = 120) {
  if (!text) return "";
  return text.length > n ? `${text.slice(0, n)}…` : text;
}

export function formatUsd(n?: number) {
  if (n == null || Number.isNaN(n)) return "$0";
  if (n === 0) return "$0";
  if (n < 0.0001) return `$${n.toFixed(8)}`;
  if (n < 0.01) return `$${n.toFixed(6)}`;
  return `$${n.toFixed(4)}`;
}
