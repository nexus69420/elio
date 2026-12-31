import { useEffect, useRef, useState } from "react";
import { Clapperboard, Combine, LayoutPanelTop, Loader2, Palette, Plus, PenLine, Scissors, Send, RotateCcw, SlidersHorizontal, SquareSplitHorizontal, X, type LucideIcon } from "lucide-react";
import { api, errorText } from "../api";
import { EmptyState, useToast } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { AskBar } from "./editor/AskBar";
import { DesignPanel } from "./editor/DesignPanel";
import { canJoin, cutLine, isCut, joinNext, moveEdge, splitLine } from "./editor/lines";
import { RenderPanel } from "./editor/RenderPanel";
import { ScriptPanel } from "./editor/ScriptPanel";
import { lineText, Step } from "./editor/shared";
import { Stage } from "./editor/Stage";
import { StoryPanel } from "./editor/StoryPanel";
import { StylePanel } from "./editor/StylePanel";
import { Timeline } from "./editor/Timeline";
import { TopBar } from "./editor/TopBar";
import { TrimPanel } from "./editor/TrimPanel";
import { LoadedEditor, useEditor } from "./editor/useEditor";

const STEPS: { id: Step; label: string; icon: LucideIcon }[] = [
  { id: "style", label: "Style", icon: Palette },
  { id: "trim", label: "Trim", icon: Scissors },
  { id: "story", label: "Story", icon: LayoutPanelTop },
  { id: "design", label: "Look", icon: SlidersHorizontal },
  { id: "final", label: "Post", icon: Send },
];

export function EditorPage() {
  const { setPage, videoId, setVideoId } = useWorkspace();
  const ed = useEditor(videoId);
  const { reel, edit, timeline, projects, base, active, busy } = ed;
  const toast = useToast();
  const [step, setStep] = useState<Step>("trim");
  const [lineId, setLineId] = useState("");
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [muted, setMuted] = useState(true);
  const frame = useRef<HTMLIFrameElement>(null);
  const lastTime = useRef(0);
  const loaded = useRef(false);
  const inspector = useRef<HTMLDivElement>(null);

  // no video chosen, or one that is not edited here (faceless, deleted): open the newest that is
  const wrong = !videoId || ed.missing === videoId || (!!reel && reel.id === videoId && !reel.edit);
  const fallback = projects?.find((p) => p.id !== videoId)?.id || "";
  useEffect(() => { if (wrong && fallback) setVideoId(fallback); }, [wrong, fallback, setVideoId]);

  useEffect(() => { lastTime.current = 0; setTime(0); setLineId(""); setPlaying(true); }, [videoId]);
  useEffect(() => { inspector.current?.scrollTo(0, 0); }, [step, videoId]);

  useEffect(() => {
    function onMsg(e: MessageEvent) {
      if (e.data?.type !== "elio-time" || e.source !== frame.current?.contentWindow) return;
      // a page that is still loading reports 0 before it is told where to start
      if (!loaded.current) return;
      lastTime.current = e.data.t;
      setTime(e.data.t);
    }
    window.addEventListener("message", onMsg);
    return () => window.removeEventListener("message", onMsg);
  }, []);
  const filming = ed.kind === "look" && !!ed.place && reel?.status === "ingesting"; // no footage of the characters yet
  const src = base && edit?.words?.length && !filming ? `${base}preview.html?v=${ed.previewKey}` : "";
  useEffect(() => { loaded.current = false; }, [src]);

  function send(cmd: string, extra: Record<string, unknown> = {}) {
    frame.current?.contentWindow?.postMessage({ type: "elio", cmd, ...extra }, "*");
  }
  function seek(t: number) {
    send("seek", { t });
    lastTime.current = t;
    setTime(t);
  }
  function play(on: boolean) {
    send(on ? "play" : "pause");
    setPlaying(on);
  }
  function onFrameLoad() {
    loaded.current = true;
    send("mute", { value: muted });
    if (lastTime.current > 0) send("seek", { t: lastTime.current });
    if (!playing) send("pause");
  }

  const keys = useRef({ undo: ed.undo, redo: ed.redo, split: () => undefined as void });
  const toggle = useRef(() => undefined as void);
  toggle.current = () => play(!playing);
  useEffect(() => {
    let byKeyboard = false; // was the focused control reached with Tab, or clicked?
    const onPointer = () => { byKeyboard = false; };
    function onKey(e: KeyboardEvent) {
      const el = e.target as HTMLElement;
      if (e.key === "Tab") byKeyboard = true;
      const typing = el.closest("input:not([type=range]):not([type=checkbox]), textarea, select, [contenteditable], [role=dialog]");
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z" && !typing) { e.preventDefault(); keys.current[e.shiftKey ? "redo" : "undo"](); return; }
      if (e.key.toLowerCase() === "s" && !e.metaKey && !e.ctrlKey && !e.altKey && !typing) { keys.current.split(); return; }
      if (e.key !== " " || e.metaKey || e.ctrlKey || e.altKey) return;
      if (el.closest("input, textarea, select, video, summary, [contenteditable], [role=dialog], [role=menu]")) return;
      if (byKeyboard && el.closest("[role=button]")) { e.preventDefault(); el.click(); return; }
      if (byKeyboard && el.closest("button, a")) return; // Space presses the button they tabbed to
      e.preventDefault();
      if (el.closest("button")) el.blur(); // clicked earlier: Space should not click it again
      toggle.current();
    }
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onPointer, true);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("pointerdown", onPointer, true); };
  }, []);

  function render(quality: "prototype" | "final") {
    setStep("final");
    ed.post("/render", { quality });
  }

  async function copy() {
    const made = await ed.post("/copy");
    if (!made) return;
    await ed.loadProjects();
    setVideoId(made.id);
    toast("This is the copy. The first one stays as it was.");
  }

  async function remove() {
    if (!reel) return;
    const { id } = reel;
    try {
      await ed.flush();
      await api(`/v1/studio/reels/${id}`, { method: "DELETE" });
      await ed.loadProjects(); // first, so the editor moves on to a video that still exists
      setVideoId("");
      toast("Video deleted", {
        label: "Undo",
        onClick: () => api(`/v1/studio/reels/${id}/restore`, { method: "POST" })
          .then(async () => { await ed.loadProjects(); ed.forgetMissing(); setVideoId(id); })
          .catch((e) => toast(errorText(e))),
      });
    } catch (e) {
      ed.setError(errorText(e));
    }
  }

  if (wrong && projects && !fallback) {
    return (
      <div className="page ed-none">
        <EmptyState icon={Clapperboard} title="Nothing to edit yet" actions={
          <button type="button" className="btn btn-primary" onClick={() => setPage("home")}><Plus size={15} /> Start a video</button>
        }>
          Upload a talking video, a voice note or some clips on Home. Elio makes the first cut and it opens here.
        </EmptyState>
      </div>
    );
  }

  const live = timeline?.lines.find((l) => time >= l.start && time < l.end)?.id || "";
  const failed = reel?.status === "failed";
  const problem = ed.error || (failed ? reel.error || "Something went wrong with this video." : reel?.status === "editing" ? reel.error : "");
  const ready = reel && edit ? (ed as LoadedEditor) : null;

  // the line the timeline's tools work on, and the word a split there would start with
  const target = edit?.lines.find((l) => l.id === (step === "story" && lineId ? lineId : live));
  const shown = target && timeline?.lines.find((l) => l.id === target.id);
  const cutAt = target && timeline && shown && time > shown.start && time < shown.end
    ? Object.entries(timeline.words).map(([i, [s]]) => [Number(i), Math.abs(s - time)]).filter(([i]) => i > target.first && i <= target.last).sort((a, b) => a[1] - b[1])[0]?.[0] : undefined;
  const off = busy || active;
  const split = () => { if (target && cutAt !== undefined && !off) ed.change((e) => splitLine(e, target.id, cutAt), { now: true }); };
  keys.current = { undo: ed.undo, redo: ed.redo, split };
  const gone = !!edit && !!target && isCut(edit, target);
  const tools = edit && target && (
    <div className="ed-tools" role="toolbar" aria-label={`Line ${edit.lines.indexOf(target) + 1}`}>
      <span className="muted">Line {edit.lines.indexOf(target) + 1}</span>
      <button type="button" disabled={off || cutAt === undefined} title="Split at the playhead (S)" onClick={split}><SquareSplitHorizontal size={14} /> Split</button>
      <button type="button" disabled={off || !canJoin(edit, target.id)} title="Join with the next line" onClick={() => ed.change((e) => joinNext(e, target.id), { now: true })}><Combine size={14} /> Join next</button>
      <button type="button" disabled={off || (!gone && edit.lines.filter((l) => !isCut(edit, l)).length < 2)} title={gone ? "Put this line back" : "Take this line out of the video"} onClick={() => ed.change((e) => cutLine(e, target.id, !gone), { now: true })}>{gone ? <><RotateCcw size={14} /> Bring back</> : <><Scissors size={14} /> Cut line</>}</button>
    </div>
  );

  return (
    <div className="ed">
      <TopBar ed={ed} onOpen={setVideoId} onNew={() => setPage("home")} onCopy={copy} onDelete={remove} onRender={render} onFinal={() => setStep("final")} />
      {problem && (
        <div className="ed-problem" role="alert">
          <p>{problem}</p>
          {ed.unsaved && <button type="button" className="btn btn-secondary btn-sm" onClick={ed.retry}>Try again</button>}
          {ed.error && <button type="button" className="icon-btn" aria-label="Dismiss" onClick={() => ed.setError("")}><X size={15} /></button>}
        </div>
      )}
      <div className="ed-body">
        <nav className="ed-rail" aria-label="Editing steps">
          {STEPS.map((s) => (s.id === "trim" && ed.spoken ? { ...s, label: "Script", icon: PenLine } : s)).map(({ id, label, icon: Icon }) => (
            <button key={id} type="button" className={step === id ? "on" : ""} aria-current={step === id ? "step" : undefined} disabled={!edit} onClick={() => setStep(id)}>
              <Icon size={18} strokeWidth={1.75} /> {label}
            </button>
          ))}
        </nav>
        <section className="ed-inspector" aria-label="Settings">
          <div className={`ed-scroll ${busy ? "busy" : ""}`} ref={inspector} aria-busy={busy}>
            {!ready && !failed && (
              <div className="ed-wait">
                <Loader2 size={18} className="spin" />
                <div>
                  <strong>{reel ? reel.stage_detail || "Working" : "Opening your video"}</strong>
                  {active && <p className="muted">Elio is writing down every word, removing the pauses and planning each line. It can take a few minutes for a long or 4K clip. You can leave this page and come back.</p>}
                </div>
              </div>
            )}
            {ready && step === "style" && <StylePanel ed={ready} />}
            {ready && step === "trim" && ed.spoken && <ScriptPanel ed={ready} live={live} onSeek={seek} />}
            {ready && step === "trim" && !ed.spoken && <TrimPanel ed={ready} time={time} onSeek={seek} />}
            {ready && step === "story" && (
              <StoryPanel ed={ready} live={live} selected={lineId} onSelect={setLineId} onSeek={seek} onMedia={() => {
                setStep("design");
                window.setTimeout(() => document.getElementById("ed-clips")?.scrollIntoView(), 50);
              }} />
            )}
            {ready && step === "design" && <DesignPanel ed={ready} />}
            {ready && step === "final" && <RenderPanel ed={ready} onRender={render} onWatch={() => play(false)} />}
          </div>
          {edit && <AskBar ed={ed} />}
        </section>
        <Stage
          ref={frame} src={src} failed={failed} waiting={failed ? "No preview" : reel?.stage_detail && (filming || !edit?.words?.length) ? reel.stage_detail : "Loading"} time={time} total={timeline?.total || 0} playing={playing} muted={muted}
          onLoad={onFrameLoad} onPlay={() => play(!playing)} onSeek={seek}
          onMute={() => { send("mute", { value: !muted }); setMuted(!muted); }}
        />
      </div>
      {timeline && edit && <Timeline says={(id) => { const l = edit?.lines.find((x) => x.id === id); return edit && l ? lineText(edit, l) : ""; }} timeline={timeline} meta={ed.meta} time={time} selected={step === "story" && lineId ? lineId : live} onSeek={seek} onPick={setLineId} tools={tools} onEdge={off ? undefined : (id, word) => ed.change((e) => moveEdge(e, id, word), { now: true })} />}
    </div>
  );
}
