import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Check, Clapperboard, Copy, Film, Image as ImageIcon, Loader2, Music, Pause, Play, Plus, RotateCcw, Scissors,
  Sparkles, Trash2, Volume2, VolumeX, Wand2, X,
} from "lucide-react";
import {
  API, api, apiForm, errorText, EditLine, LayoutId, LineHit, Reel, StudioAsset, StudioEdit, StudioLayouts, StudioStyle,
  StudioTimeline,
} from "../api";
import { EDITOR_FOCUS_KEY } from "./HomePage";
import { PublishPanel } from "./StudioPage";
import { useWorkspace } from "../workspace/WorkspaceContext";

const ACTIVE = ["queued", "scripting", "voicing", "building", "rendering", "ingesting"];
type Step = "style" | "trim" | "story" | "design" | "final";
const STEPS: { id: Step; label: string; hint: string }[] = [
  { id: "style", label: "Style", hint: "The look" },
  { id: "trim", label: "Trim", hint: "Cuts and pace" },
  { id: "story", label: "Storyboard", hint: "A layout for every line" },
  { id: "design", label: "Design & Sound", hint: "Grade, captions, audio" },
  { id: "final", label: "Render & Post", hint: "Prototype, final, post kit" },
];
const MODE_NAME: Record<string, string> = {
  talking_head: "Talking head", voiceover: "Voice to video", broll: "B-roll story", faceless: "Faceless",
};
const ACCENTS = ["", "#ff5a36", "#ffd400", "#39ff88", "#3aa0ff", "#b388ff", "#ff4fa3", "#ffffff"];
const SECTION_ORDER = ["talking_head", "faceless", "story", "tutorial", "promo", "addon"];
const TRIGGER_TEXT: Record<string, string> = {
  first_line: "First line", last_line: "Last line", line_start: "Each line", line_end: "End of a line",
  layout_change: "Layout change", card: "Each card", list: "Lists", punch: "Punch-in", number: "Numbers",
  word: "On a word", beat: "On the beat",
};
const PREVIEW_W = 300;
const SCALE = PREVIEW_W / 1080;
const LAYOUT_COLOR: Record<LayoutId, string> = {
  face: "#5b6b82", popin: "#d8893a", split: "#3aa0ff", pip: "#8e6cf0", broll: "#3fbf7f", explainer: "#e0507a",
  wall: "#2fb5a8", chat: "#4f7cff", bars: "#c9a227", stack: "#c25bd6", quote: "#b0763c", typer: "#41a35a",
};
const LIST_LAYOUTS = ["chat", "stack", "bars", "typer"];

function fmt(t: number) {
  const m = Math.floor(t / 60);
  const s = t - m * 60;
  return `${m}:${s.toFixed(1).padStart(4, "0")}`;
}

function lineText(edit: StudioEdit, line: EditLine) {
  return edit.words.slice(line.first, line.last + 1).map((w) => w.text).join(" ");
}

export function EditorPage() {
  const { setPage } = useWorkspace();
  const [projects, setProjects] = useState<Reel[]>([]);
  const [reelId, setReelId] = useState(() => {
    const f = sessionStorage.getItem(EDITOR_FOCUS_KEY) || "";
    sessionStorage.removeItem(EDITOR_FOCUS_KEY);
    return f;
  });
  const [reel, setReel] = useState<Reel | null>(null);
  const [edit, setEdit] = useState<StudioEdit | null>(null);
  const [timeline, setTimeline] = useState<StudioTimeline | null>(null);
  const [meta, setMeta] = useState<StudioLayouts | null>(null);
  const [styles, setStyles] = useState<StudioStyle[]>([]);
  const [base, setBase] = useState("");
  const [step, setStep] = useState<Step>("trim");
  const [previewKey, setPreviewKey] = useState(0);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [muted, setMuted] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false);
  const [toast, setToast] = useState("");
  const frame = useRef<HTMLIFrameElement>(null);
  const saveTimer = useRef<number>();
  const lastTime = useRef(0);
  const dirty = useRef(false);

  const loadProjects = useCallback(async () => {
    try {
      const list = await api<Reel[]>("/v1/studio/reels?limit=100");
      const eds = list.filter((r) => r.mode && r.mode !== "faceless");
      setProjects(eds);
      setReelId((cur) => cur || eds[0]?.id || "");
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  useEffect(() => {
    loadProjects();
    api<StudioLayouts>("/v1/studio/layouts").then(setMeta).catch(() => undefined);
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch(() => undefined);
  }, [loadProjects]);

  const loadTimeline = useCallback(async (id: string) => {
    try {
      setTimeline(await api<StudioTimeline>(`/v1/studio/reels/${id}/timeline`));
    } catch {
      setTimeline(null);
    }
  }, []);

  const loadReel = useCallback(
    async (id: string, { keepDraft = false } = {}) => {
      if (!id) return;
      try {
        const r = await api<Reel>(`/v1/studio/reels/${id}`);
        setReel(r);
        if (!keepDraft || !dirty.current) setEdit(r.edit ? structuredClone(r.edit) : null);
        if (r.edit?.words?.length) loadTimeline(id);
      } catch (e) {
        setError(errorText(e));
      }
    },
    [loadTimeline]
  );

  useEffect(() => {
    if (!reelId) return;
    setReel(null);
    setEdit(null);
    setTimeline(null);
    dirty.current = false;
    loadReel(reelId);
    api<{ base: string }>(`/v1/studio/reels/${reelId}/media`).then((m) => setBase(`${API}${m.base}`)).catch(() => setBase(""));
  }, [reelId, loadReel]);

  const active = !!reel && ACTIVE.includes(reel.status);
  useEffect(() => {
    if (!active || !reelId) return;
    const t = window.setInterval(async () => {
      const before = reel?.status;
      await loadReel(reelId, { keepDraft: true });
      if (before === "ingesting") setPreviewKey((k) => k + 1);
    }, 2500);
    return () => window.clearInterval(t);
  }, [active, reelId, loadReel, reel?.status]);

  // preview <-> editor messages
  useEffect(() => {
    function onMsg(e: MessageEvent) {
      const d = e.data || {};
      if (d.type === "elio-time") {
        setTime(d.t);
        lastTime.current = d.t;
      }
    }
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, []);

  function send(cmd: string, extra: Record<string, unknown> = {}) {
    frame.current?.contentWindow?.postMessage({ type: "elio", cmd, ...extra }, "*");
  }
  function seek(t: number) {
    send("seek", { t });
    setTime(t);
  }
  function onFrameLoad() {
    send("mute", { value: muted });
    if (lastTime.current > 0) send("seek", { t: lastTime.current });
    if (!playing) send("pause");
  }

  // ------------------------------------------------------------------ saving
  const persist = useCallback(
    async (next: StudioEdit, style?: string) => {
      if (!reel) return;
      setSaving(true);
      try {
        const r = await api<Reel>(`/v1/studio/reels/${reel.id}/edit`, {
          method: "PUT",
          body: JSON.stringify({ edit: next, style: style || "" }),
        });
        setReel(r);
        dirty.current = false;
        setError("");
        await loadTimeline(r.id);
        setPreviewKey((k) => k + 1);
      } catch (e) {
        setError(errorText(e));
      } finally {
        setSaving(false);
      }
    },
    [reel, loadTimeline]
  );

  function change(mut: (e: StudioEdit) => void, { now = false } = {}) {
    if (!edit) return;
    const next = structuredClone(edit);
    mut(next);
    setEdit(next);
    dirty.current = true;
    window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(() => persist(next), now ? 0 : 700);
  }

  function changeLine(id: string, mut: (l: EditLine) => void, opts = {}) {
    change((e) => {
      const l = e.lines.find((x) => x.id === id);
      if (l) mut(l);
    }, opts);
  }

  async function post(path: string, body?: unknown) {
    if (!reel) return;
    try {
      const r = await api<Reel>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
      setReel(r);
      setEdit(r.edit ? structuredClone(r.edit) : null);
      setError("");
      if (r.edit) loadTimeline(r.id);
      setPreviewKey((k) => k + 1);
      return r;
    } catch (e) {
      setError(errorText(e));
    }
  }

  async function ask() {
    if (!reel || note.trim().length < 2) return;
    setAsking(true);
    try {
      const res = await api<{ reel: Reel; summary: string }>(`/v1/studio/reels/${reel.id}/edit/ask`, {
        method: "POST",
        body: JSON.stringify({ note: note.trim() }),
      });
      setReel(res.reel);
      setEdit(res.reel.edit ? structuredClone(res.reel.edit) : null);
      setToast(res.summary);
      setNote("");
      setError("");
      loadTimeline(res.reel.id);
      setPreviewKey((k) => k + 1);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setAsking(false);
    }
  }

  async function upload(role: "broll" | "music", files: FileList | null) {
    if (!reel || !files?.length) return;
    const form = new FormData();
    form.append("role", role);
    Array.from(files).forEach((f) => form.append("files", f));
    setSaving(true);
    try {
      const r = await apiForm<Reel>(`/v1/studio/reels/${reel.id}/assets`, form);
      setReel(r);
      setEdit(r.edit ? structuredClone(r.edit) : null);
      setPreviewKey((k) => k + 1);
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSaving(false);
    }
  }

  async function removeAsset(a: StudioAsset) {
    if (!reel) return;
    try {
      const r = await api<Reel>(`/v1/studio/reels/${reel.id}/assets/${a.id}`, { method: "DELETE" });
      setReel(r);
      setEdit(r.edit ? structuredClone(r.edit) : null);
      setPreviewKey((k) => k + 1);
    } catch (e) {
      setError(errorText(e));
    }
  }

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(t);
  }, [toast]);

  const broll = (reel?.assets || []).filter((a) => a.role === "broll");
  const musicAssets = (reel?.assets || []).filter((a) => a.role === "music");
  const styleInfo = styles.find((s) => s.id === reel?.style);
  const hasFace = reel?.mode === "talking_head";
  const layoutChoices = (meta?.layouts || []).filter((l) => hasFace || l.faceless);
  const layoutMeta = (id: LayoutId) => meta?.layouts.find((l) => l.id === id);
  const currentLine = timeline?.lines.find((l) => time >= l.start && time < l.end);
  const cutCount = edit ? edit.words.filter((w) => w.cut || (w.filler && edit.cut_fillers)).length : 0;
  const previewSrc = base && edit?.words?.length ? `${base}preview.html?v=${previewKey}` : "";

  if (!projects.length && !reelId) {
    return (
      <div className="page editor-empty">
        <Clapperboard size={28} />
        <h2>No videos in the editor yet</h2>
        <p className="muted">Upload a talking-head video, a voice note, or start a B-roll story from Home.</p>
        <button type="button" className="btn btn-primary" onClick={() => setPage("home")}>
          <Plus size={15} /> Start a video
        </button>
      </div>
    );
  }

  return (
    <div className="page editor">
      <div className="ed-top">
        <select value={reelId} onChange={(e) => setReelId(e.target.value)} aria-label="Video">
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {(p.post_kit?.title || p.prompt).slice(0, 60)} · {MODE_NAME[p.mode || ""] || p.mode}
            </option>
          ))}
          {reel && !projects.some((p) => p.id === reel.id) && <option value={reel.id}>{reel.prompt.slice(0, 60)}</option>}
        </select>
        {reel && (
          <>
            <span className={`pill ${reel.status === "failed" ? "bad" : active ? "warn" : "good"}`}>
              {active && <Loader2 size={11} className="spin" />} {reel.stage_detail || reel.status}
            </span>
            {timeline && (
              <span className="muted ed-stats">
                {fmt(timeline.total)} long{timeline.removed_sec > 0.2 ? ` · ${timeline.removed_sec.toFixed(1)}s of pauses and cuts removed` : ""}
              </span>
            )}
            {saving && <span className="muted"><Loader2 size={12} className="spin" /> Saving</span>}
          </>
        )}
        <button type="button" className="btn btn-secondary ed-new" onClick={() => setPage("home")}>
          <Plus size={15} /> New video
        </button>
      </div>

      {error && (
        <div className="alert ed-alert">
          {error}
          <button type="button" className="link-btn" onClick={() => setError("")}>
            <X size={13} />
          </button>
        </div>
      )}
      {reel?.status === "failed" && reel.error && (
        <pre className="studio-error-box">{reel.error}</pre>
      )}

      <div className="ed-body">
        <nav className="ed-steps" aria-label="Editor steps">
          {STEPS.map((s, i) => (
            <button
              key={s.id}
              type="button"
              className={`ed-step ${step === s.id ? "on" : ""}`}
              onClick={() => setStep(s.id)}
              disabled={!edit}
            >
              <span className="ed-step-n">{i + 1}</span>
              <span>
                <strong>{s.label}</strong>
                <small>{s.hint}</small>
              </span>
            </button>
          ))}
        </nav>

        <div className="ed-preview">
          <div className="ed-stage" style={{ width: PREVIEW_W, height: PREVIEW_W * (16 / 9) }}>
            {previewSrc ? (
              <iframe
                key={previewKey}
                ref={frame}
                title="Live preview"
                src={previewSrc}
                onLoad={onFrameLoad}
                allow="autoplay"
                style={{ width: 1080, height: 1920, transform: `scale(${SCALE})` }}
              />
            ) : (
              <div className="ed-stage-wait">
                <Loader2 size={22} className="spin" />
                <span>{reel?.stage_detail || "Loading"}</span>
              </div>
            )}
          </div>
          <div className="ed-transport">
            <button
              type="button"
              className="icon-btn"
              onClick={() => {
                send(playing ? "pause" : "play");
                setPlaying(!playing);
              }}
              aria-label={playing ? "Pause" : "Play"}
            >
              {playing ? <Pause size={16} /> : <Play size={16} />}
            </button>
            <button type="button" className="icon-btn" onClick={() => seek(Math.max(time - 3, 0))}>−3</button>
            <button type="button" className="icon-btn" onClick={() => seek(time + 3)}>+3</button>
            <span className="muted mono">{fmt(time)} / {fmt(timeline?.total || 0)}</span>
            <button
              type="button"
              className="icon-btn"
              onClick={() => {
                send("mute", { value: !muted });
                setMuted(!muted);
              }}
              aria-label={muted ? "Sound on" : "Mute"}
            >
              {muted ? <VolumeX size={16} /> : <Volume2 size={16} />}
            </button>
          </div>
          <div className="muted ed-preview-note">Live preview of your edit. Nothing is rendered until you ask.</div>
        </div>

        <section className="ed-panel">
          {!edit && reel && (
            <div className="ed-wait">
              <Loader2 size={18} className="spin" />
              <div>
                <strong>{reel.stage_detail || "Working"}</strong>
                <p className="muted">
                  The Transcriber writes down every word, the Cutter removes the dead air and the Director storyboards
                  each line. Usually under a minute for a short clip.
                </p>
              </div>
            </div>
          )}

          {edit && step === "style" && (
            <div className="ed-section">
              <h3>Style</h3>
              <p className="muted">
                A style is a look and a way of editing. Picking one changes the look now; use its editing to re-cut
                your lines with its shot order, pace, captions and grade.
              </p>
              {SECTION_ORDER.filter((sec) => styles.some((s) => (s.recipe?.section || "talking_head") === sec)).map((sec) => (
                <div key={sec} className="ed-style-section">
                  <h4>{styles.find((s) => s.recipe?.section === sec)?.recipe?.section_name || sec}</h4>
                  <div className="ed-style-grid">
                    {styles.filter((s) => (s.recipe?.section || "talking_head") === sec).map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        className={`ed-style ${reel?.style === s.id ? "on" : ""}`}
                        style={{ ["--accent" as any]: s.accent, background: s.bg }}
                        onClick={() => persist(edit, s.id)}
                      >
                        <strong style={{ color: s.accent }}>{s.name}</strong>
                        <span>{s.recipe?.rule || s.tagline}</span>
                        {s.recipe && <em className="ed-pace">{s.recipe.pace.label} · {s.recipe.pace.shot[0]}–{s.recipe.pace.shot[1]}s shots</em>}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
              {styleInfo?.recipe && (
                <div className="ed-recipe">
                  <div className="ed-head">
                    <h4>How {styleInfo.name} edits</h4>
                    <button type="button" className="btn btn-primary" onClick={() => post(`/v1/studio/reels/${reel!.id}/edit/redirect?style_too=true`)}>
                      <Sparkles size={14} /> Use this style's editing
                    </button>
                  </div>
                  <p className="ed-rule">{styleInfo.recipe.rule}</p>
                  <ul className="ed-moves">
                    {styleInfo.recipe.moves.map((m, i) => (
                      <li key={i}>
                        <b>{TRIGGER_TEXT[m.when.split(":")[0]] || m.when}{m.when.includes(":") ? ` (${m.when.split(":")[1]})` : ""}</b>
                        <span>{m.note || m.do.replace(".", " ")}</span>
                      </li>
                    ))}
                  </ul>
                  {!!styleInfo.recipe.never.length && <p className="muted">Never: {styleInfo.recipe.never.join(" · ")}</p>}
                  <p className="muted">Bring: {styleInfo.recipe.footage}</p>
                  {!!styleInfo.recipe.blocks?.length && (
                    <p className="muted">
                      Built from: {styleInfo.recipe.blocks.map((b) => meta?.layouts.find((l) => l.id === b)?.name
                        || meta?.hits.find((h) => h.id === b)?.name || b).join(" · ")}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          {edit && step === "trim" && (
            <div className="ed-section">
              <div className="ed-head">
                <h3>Your words</h3>
                <span className="muted">{cutCount} cut · click a word to cut it, click again to bring it back</span>
              </div>
              <div className="ed-controls">
                <label className="check">
                  <input type="checkbox" checked={edit.cut_fillers} onChange={(e) => change((d) => { d.cut_fillers = e.target.checked; })} />
                  <span>Remove ums and uhs</span>
                </label>
                <label className="ed-range">
                  <span>Longest pause kept: {edit.max_pause.toFixed(2)}s</span>
                  <input
                    type="range" min={0.15} max={1.5} step={0.05} value={edit.max_pause}
                    onChange={(e) => change((d) => { d.max_pause = parseFloat(e.target.value); })}
                  />
                </label>
                <button type="button" className="btn btn-secondary" onClick={() => change((d) => d.words.forEach((w) => { w.cut = false; }), { now: true })}>
                  <RotateCcw size={14} /> Restore all
                </button>
              </div>
              <div className="ed-words">
                {edit.lines.map((line, n) => (
                  <p key={line.id} className="ed-wline">
                    <button type="button" className="ed-wline-n" onClick={() => {
                      const span = timeline?.lines.find((l) => l.id === line.id);
                      if (span) seek(span.start);
                    }}>{n + 1}</button>
                    {edit.words.slice(line.first, line.last + 1).map((w, k) => {
                      const i = line.first + k;
                      const gone = w.cut || (w.filler && edit.cut_fillers);
                      const t = timeline?.words[String(i)];
                      const now = t && time >= t[0] && time < t[1];
                      return (
                        <span
                          key={i}
                          role="button"
                          tabIndex={0}
                          className={`ed-word ${gone ? "cut" : ""} ${w.filler ? "filler" : ""} ${now ? "now" : ""}`}
                          title={gone ? "Cut. Click to restore" : "Click to cut · double-click to play from here"}
                          onClick={() => change((d) => {
                            const word = d.words[i];
                            if (word.filler && d.cut_fillers && !word.cut) { word.filler = false; return; }
                            word.cut = !word.cut;
                          })}
                          onDoubleClick={() => t && seek(t[0])}
                          onKeyDown={(e) => { if (e.key === "Enter") change((d) => { d.words[i].cut = !d.words[i].cut; }); }}
                        >
                          {w.text}
                        </span>
                      );
                    })}
                  </p>
                ))}
              </div>
            </div>
          )}

          {edit && step === "story" && (
            <div className="ed-section">
              <div className="ed-head">
                <h3>Storyboard</h3>
                <button type="button" className="btn btn-secondary" onClick={() => post(`/v1/studio/reels/${reel!.id}/edit/redirect`)}>
                  <Sparkles size={14} /> New storyboard
                </button>
              </div>
              <p className="muted">Every line gets its own framing. Pick a letter; the preview updates.</p>
              <div className="ed-lines">
                {edit.lines.map((line, n) => {
                  const span = timeline?.lines.find((l) => l.id === line.id);
                  const live = currentLine?.id === line.id;
                  return (
                    <div key={line.id} className={`ed-line ${live ? "live" : ""} ${span ? "" : "gone"}`}>
                      <div className="ed-line-head">
                        <span className="ed-line-n" style={{ background: LAYOUT_COLOR[line.layout] }}>{n + 1}</span>
                        <span className="muted mono">{span ? `${fmt(span.start)}–${fmt(span.end)}` : "all cut"}</span>
                        {span && (
                          <button type="button" className="link-btn" onClick={() => seek(span.start)}>
                            <Play size={12} /> Play this line
                          </button>
                        )}
                      </div>
                      <div className="ed-line-text">“{lineText(edit, line)}”</div>
                      {line.why && <div className="muted ed-why">Why: {line.why}</div>}
                      <div className="ed-layouts" role="radiogroup" aria-label={`Layout for line ${n + 1}`}>
                        {layoutChoices.map((l) => (
                          <button
                            key={l.id}
                            type="button"
                            role="radio"
                            aria-checked={line.layout === l.id}
                            title={`${l.name}: ${l.hint} Needs ${l.needs}.`}
                            className={`ed-layout ${line.layout === l.id ? "on" : ""}`}
                            style={{ ["--lc" as any]: LAYOUT_COLOR[l.id] }}
                            onClick={() => changeLine(line.id, (x) => {
                              x.layout = l.id;
                              if (l.uses_card && !x.card) {
                                const words = lineText(edit, line).split(/\s+/).slice(0, 7).join(" ");
                                x.card = { kind: "point", kicker: "", headline: words, highlight: "", body: "", items: [], stat: "", voiceover: "" };
                              }
                              if (["broll", "pip", "wall"].includes(l.id) && !x.broll && broll[0]) x.broll = broll[n % broll.length].id;
                              if (l.id === "wall" && !(x.media || []).length) {
                                x.media = broll.filter((a) => a.id !== x.broll).slice(0, 3).map((a) => a.id);
                              }
                            }, { now: true })}
                          >
                            <b>{l.letter}</b> {l.name}
                          </button>
                        ))}
                      </div>
                      <div className="ed-line-fields">
                        {hasFace && layoutMeta(line.layout)?.camera_moves && (
                          <label>
                            <span>Camera</span>
                            <select value={line.camera} onChange={(e) => changeLine(line.id, (x) => {
                              x.camera = e.target.value as EditLine["camera"];
                              if (x.camera === "punch" && x.zoom_word < 0) {
                                const idx = Array.from({ length: x.last - x.first + 1 }, (_, k) => x.first + k);
                                x.zoom_word = idx.reduce((a, b) => (edit.words[b].text.length > edit.words[a].text.length ? b : a), idx[0]);
                              }
                            }, { now: true })}>
                              {(meta?.cameras || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                            </select>
                          </label>
                        )}
                        {line.camera === "punch" && layoutMeta(line.layout)?.camera_moves && (
                          <label>
                            <span>Zoom on</span>
                            <select value={line.zoom_word} onChange={(e) => changeLine(line.id, (x) => { x.zoom_word = parseInt(e.target.value, 10); }, { now: true })}>
                              {edit.words.slice(line.first, line.last + 1).map((w, k) => (
                                <option key={k} value={line.first + k}>{w.text}</option>
                              ))}
                            </select>
                          </label>
                        )}
                        {["broll", "pip", "wall"].includes(line.layout) && (
                          <label>
                            <span>{line.layout === "wall" ? "First picture" : "B-roll"}</span>
                            <select value={line.broll} onChange={(e) => changeLine(line.id, (x) => { x.broll = e.target.value; }, { now: true })}>
                              <option value="">{broll.length ? "None" : "Upload B-roll in Design & Sound"}</option>
                              {broll.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                            </select>
                          </label>
                        )}
                      </div>
                      {line.layout === "wall" && (
                        <div className="ed-wall-picks" role="group" aria-label={`Pictures on the wall for line ${n + 1}`}>
                          <span className="muted">On the wall (2–4):</span>
                          {broll.filter((a) => a.id !== line.broll).map((a) => {
                            const on = (line.media || []).includes(a.id);
                            return (
                              <label key={a.id} className={`ed-chip ${on ? "on" : ""}`}>
                                <input
                                  type="checkbox"
                                  checked={on}
                                  onChange={() => changeLine(line.id, (x) => {
                                    const cur = x.media || [];
                                    x.media = on ? cur.filter((m) => m !== a.id) : [...cur, a.id].slice(0, 3);
                                  }, { now: true })}
                                />
                                {a.name}
                              </label>
                            );
                          })}
                          {broll.length < 2 && <span className="muted">Upload at least two clips or photos in Design &amp; Sound.</span>}
                        </div>
                      )}
                      <div className="ed-hits" role="group" aria-label={`Effects on line ${n + 1}`}>
                        {(line.hits || []).map((h, k) => {
                          const info = meta?.hits.find((x) => x.id === h.block);
                          return (
                            <span key={k} className="ed-hit">
                              <b>{info?.name || h.block}</b>
                              <select
                                value={h.word}
                                aria-label={`${info?.name || h.block} lands on`}
                                onChange={(e) => changeLine(line.id, (x) => { x.hits[k].word = parseInt(e.target.value, 10); }, { now: true })}
                              >
                                {edit.words.slice(line.first, line.last + 1).map((w, j) => (
                                  <option key={j} value={line.first + j}>on “{w.text}”</option>
                                ))}
                              </select>
                              {(h.block === "lowerthird" || h.block === "bigword") && (
                                <input
                                  value={h.text}
                                  placeholder={h.block === "lowerthird" ? "Name | title" : "Word to show"}
                                  aria-label={`${info?.name} text`}
                                  onChange={(e) => changeLine(line.id, (x) => { x.hits[k].text = e.target.value; })}
                                />
                              )}
                              <button type="button" className="link-btn" aria-label={`Remove ${info?.name || h.block}`}
                                onClick={() => changeLine(line.id, (x) => { x.hits = x.hits.filter((_, j) => j !== k); }, { now: true })}>
                                Remove
                              </button>
                            </span>
                          );
                        })}
                        {!(line.hits || []).length && (
                          <select
                            className="ed-add-hit"
                            value=""
                            aria-label={`Add an effect to line ${n + 1}`}
                            onChange={(e) => {
                              const block = e.target.value as LineHit["block"];
                              if (!block) return;
                              changeLine(line.id, (x) => {
                                const idx = Array.from({ length: x.last - x.first + 1 }, (_, k) => x.first + k);
                                const num = idx.find((i) => /\d/.test(edit.words[i].text));
                                const longest = idx.reduce((a, b) => (edit.words[b].text.length > edit.words[a].text.length ? b : a), idx[0]);
                                const word = block === "counter" && num !== undefined ? num : block === "lowerthird" ? idx[0] : longest;
                                x.hits = [{ block, word, text: "" }];
                              }, { now: true });
                            }}
                          >
                            <option value="">+ Add an effect…</option>
                            {(meta?.hits || []).map((h) => (
                              <option key={h.id} value={h.id} title={h.hint}>{h.name}: {h.hint}</option>
                            ))}
                          </select>
                        )}
                      </div>
                      {line.card && layoutMeta(line.layout)?.uses_card && (
                        <div className="ed-card-fields">
                          <input
                            value={line.card.headline}
                            onChange={(e) => changeLine(line.id, (x) => { x.card!.headline = e.target.value || " "; })}
                            placeholder="Card headline (7 words max)"
                            aria-label="Card headline"
                          />
                          <input
                            value={line.card.highlight}
                            onChange={(e) => changeLine(line.id, (x) => { x.card!.highlight = e.target.value; })}
                            placeholder="Highlighted word"
                            aria-label="Highlighted word"
                          />
                          <input
                            value={line.card.kicker}
                            onChange={(e) => changeLine(line.id, (x) => { x.card!.kicker = e.target.value; })}
                            placeholder="Small label"
                            aria-label="Small label"
                          />
                          <input
                            value={line.card.stat}
                            onChange={(e) => changeLine(line.id, (x) => { x.card!.stat = e.target.value; x.card!.kind = e.target.value ? "stat" : "point"; })}
                            placeholder="Big number (optional)"
                            aria-label="Big number"
                          />
                          {(LIST_LAYOUTS.includes(line.layout) || line.card.kind === "list") && (
                            <textarea
                              className="ed-items"
                              rows={3}
                              value={line.card.items.join("\n")}
                              onChange={(e) => changeLine(line.id, (x) => { x.card!.items = e.target.value.split("\n").slice(0, 4); })}
                              placeholder={line.layout === "chat" ? "Messages, one per line" : line.layout === "bars" ? "Label: number, one per line" : "One item per line"}
                              aria-label="Items"
                            />
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {edit && step === "design" && (
            <div className="ed-section">
              <h3>Colour grade</h3>
              <div className="ed-grades">
                {(meta?.grades || []).map((g) => (
                  <button key={g.id} type="button" className={`ed-grade ${edit.grade === g.id ? "on" : ""}`} onClick={() => change((d) => { d.grade = g.id; }, { now: true })}>
                    <span className={`ed-grade-thumb grade-${g.id}`} style={hasFace && base ? { backgroundImage: `url(${base}thumb.jpg), linear-gradient(160deg, #e7b48a, #6c8fb3 55%, #2a3d2f)` } : undefined} />
                    {g.name}
                  </button>
                ))}
              </div>

              <h3>Captions</h3>
              <div className="ed-controls">
                <select value={edit.caption} onChange={(e) => change((d) => { d.caption = e.target.value; }, { now: true })} aria-label="Caption look">
                  {(meta?.captions || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
                <label className="ed-range">
                  <span>Words at a time: {edit.caption_words}</span>
                  <input type="range" min={1} max={6} value={edit.caption_words} onChange={(e) => change((d) => { d.caption_words = parseInt(e.target.value, 10); })} />
                </label>
              </div>
              <div className="ed-swatches" aria-label="Accent colour">
                {ACCENTS.map((c) => (
                  <button
                    key={c || "style"}
                    type="button"
                    className={`ed-swatch ${edit.accent === c ? "on" : ""}`}
                    style={{ background: c || styleInfo?.accent || "#888" }}
                    title={c ? c : "Style colour"}
                    onClick={() => change((d) => { d.accent = c; }, { now: true })}
                  >
                    {!c && <span>Aa</span>}
                  </button>
                ))}
              </div>

              <h3>Sound</h3>
              <div className="ed-controls">
                <label className="check">
                  <input type="checkbox" checked={edit.sfx} onChange={(e) => change((d) => { d.sfx = e.target.checked; }, { now: true })} />
                  <span>Sound effects (whoosh, pop, tick)</span>
                </label>
                <select value={edit.music} onChange={(e) => change((d) => { d.music = e.target.value; }, { now: true })} aria-label="Music">
                  <option value="">No music</option>
                  {musicAssets.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
                </select>
                <label className="ed-range">
                  <span>Music volume: {Math.round(edit.music_volume * 100)}%</span>
                  <input type="range" min={0} max={0.5} step={0.01} value={edit.music_volume} onChange={(e) => change((d) => { d.music_volume = parseFloat(e.target.value); })} />
                </label>
                <label className="btn btn-secondary file-btn">
                  <Music size={14} /> Add music
                  <input type="file" accept="audio/*" onChange={(e) => upload("music", e.target.files)} />
                </label>
              </div>

              <h3>B-roll library</h3>
              <div className="ed-broll">
                {broll.map((a) => (
                  <div key={a.id} className="ed-broll-item">
                    {a.kind === "image" ? (
                      <img src={`${base}${a.path}`} alt={a.name} />
                    ) : (
                      <video src={`${base}${a.path}`} muted playsInline preload="metadata" />
                    )}
                    <span>{a.kind === "image" ? <ImageIcon size={12} /> : <Film size={12} />} {a.name}</span>
                    <button type="button" className="icon-btn" onClick={() => removeAsset(a)} aria-label={`Remove ${a.name}`}>
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))}
                <label className="ed-broll-add">
                  <Plus size={18} />
                  <span>Add clips or photos</span>
                  <input type="file" accept="video/*,image/*" multiple onChange={(e) => upload("broll", e.target.files)} />
                </label>
              </div>
            </div>
          )}

          {edit && step === "final" && reel && (
            <div className="ed-section">
              <h3>Render</h3>
              <p className="muted">The prototype is a quick draft to check timing. The final is full quality.</p>
              <div className="ed-controls">
                <button type="button" className="btn btn-secondary" disabled={active} onClick={() => post(`/v1/studio/reels/${reel.id}/render`, { quality: "prototype" })}>
                  <Scissors size={14} /> Render prototype
                </button>
                <button type="button" className="btn btn-primary" disabled={active} onClick={() => post(`/v1/studio/reels/${reel.id}/render`, { quality: "final" })}>
                  <Wand2 size={14} /> Render final
                </button>
              </div>
              {reel.video_path && base && (
                <div className="ed-render">
                  <video
                    key={reel.video_path + reel.updated_at}
                    src={`${base}renders/${reel.video_path.split("/").pop()}`}
                    controls
                    playsInline
                  />
                  <div className="ed-render-side">
                    <div className="muted">Last render: {reel.quality || "prototype"} · {reel.duration_sec.toFixed(1)}s</div>
                    {reel.status === "editing" && <div className="muted">You changed the edit since; render again to see it in the file.</div>}
                    {!!reel.review?.notes && (
                      <div className="review-box">
                        <strong>Reviewer</strong>
                        {reel.review.notes.length ? (
                          <ul>{reel.review.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
                        ) : (
                          <div className="muted">No problems found.</div>
                        )}
                      </div>
                    )}
                    {reel.status === "review" && (
                      <div className="studio-actions">
                        <button type="button" className="btn btn-primary" onClick={() => post(`/v1/studio/reels/${reel.id}/approve`)}>
                          <Check size={14} /> Approve
                        </button>
                        <button type="button" className="btn btn-danger" onClick={() => post(`/v1/studio/reels/${reel.id}/reject`)}>
                          <X size={14} /> Reject
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {reel.post_kit?.title && (
                <div className="ed-kit">
                  <h3>Post kit</h3>
                  {(["title", "caption"] as const).map((k) => (
                    <div key={k} className="ed-kit-row">
                      <span className="muted">{k === "title" ? "Title" : "Caption"}</span>
                      <p>{reel.post_kit?.[k]}</p>
                      <button type="button" className="icon-btn" onClick={() => navigator.clipboard.writeText(reel.post_kit?.[k] || "")} aria-label={`Copy ${k}`}>
                        <Copy size={13} />
                      </button>
                    </div>
                  ))}
                  <div className="ed-kit-row">
                    <span className="muted">Hashtags</span>
                    <p>{(reel.post_kit.hashtags || []).map((h) => `#${h}`).join(" ")}</p>
                    <button type="button" className="icon-btn" onClick={() => navigator.clipboard.writeText((reel.post_kit?.hashtags || []).map((h) => `#${h}`).join(" "))} aria-label="Copy hashtags">
                      <Copy size={13} />
                    </button>
                  </div>
                  {!!reel.post_kit.covers?.length && (
                    <div className="ed-covers">
                      {reel.post_kit.covers.map((c) => (
                        <a key={c} href={`${base}${c}`} target="_blank" rel="noreferrer">
                          <img src={`${base}${c}?v=${reel.updated_at}`} alt="Cover option" />
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {reel.status === "approved" && (
                <PublishPanel reel={reel} busy={active} act={(path, body) => post(path, body)} />
              )}
            </div>
          )}
        </section>
      </div>

      {timeline && edit && (
        <div className="ed-timeline">
          <div className="ed-track-labels">
            <span>Lines</span>
            <span>Captions</span>
            <span>Zooms</span>
          </div>
          <div
            className="ed-tracks"
            onClick={(e) => {
              const r = (e.currentTarget as HTMLDivElement).getBoundingClientRect();
              seek(((e.clientX - r.left) / r.width) * timeline.total);
            }}
          >
            <div className="ed-track">
              {timeline.lines.map((l) => (
                <div
                  key={l.id}
                  className={`ed-clip ${currentLine?.id === l.id ? "on" : ""}`}
                  style={{ left: `${(l.start / timeline.total) * 100}%`, width: `${((l.end - l.start) / timeline.total) * 100}%`, background: LAYOUT_COLOR[l.layout] }}
                  title={`Line ${l.n + 1}: ${l.layout}`}
                >
                  {l.n + 1} · {meta?.layouts.find((x) => x.id === l.layout)?.name || l.layout}
                </div>
              ))}
            </div>
            <div className="ed-track">
              {Object.entries(timeline.words).map(([i, [s, e2]]) => (
                <div key={i} className="ed-wordmark" style={{ left: `${(s / timeline.total) * 100}%`, width: `${Math.max(((e2 - s) / timeline.total) * 100, 0.15)}%` }} />
              ))}
            </div>
            <div className="ed-track">
              {timeline.zooms.map((z, i) => (
                <div key={i} className="ed-zoom" style={{ left: `${(z / timeline.total) * 100}%` }} />
              ))}
            </div>
            <div className="ed-playhead" style={{ left: `${(Math.min(time, timeline.total) / timeline.total) * 100}%` }} />
          </div>
        </div>
      )}

      {edit && (
        <div className="ed-ask">
          <Wand2 size={16} />
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") ask(); }}
            placeholder='Anything to change? e.g. "line 3 split", "warm grade", "no music", cut "aur haan"'
            aria-label="Change in plain words"
          />
          <button type="button" className="btn btn-primary" disabled={asking || note.trim().length < 2} onClick={ask}>
            {asking ? <Loader2 size={14} className="spin" /> : null} Apply
          </button>
          {toast && <span className="ed-toast">{toast}</span>}
        </div>
      )}
    </div>
  );
}
