import { useEffect, useRef, useState } from "react";
import { Clapperboard, LayoutPanelTop, Loader2, Palette, Plus, Scissors, Send, SlidersHorizontal, X, type LucideIcon } from "lucide-react";
import { api, errorText } from "../api";
import { EmptyState, useToast } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { AskBar } from "./editor/AskBar";
import { DesignPanel } from "./editor/DesignPanel";
import { RenderPanel } from "./editor/RenderPanel";
import { Step } from "./editor/shared";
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
  const wrong = !videoId || ed.missing === videoId || (!!reel && reel.id === videoId && (!reel.mode || reel.mode === "faceless"));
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
  const src = base && edit?.words?.length ? `${base}preview.html?v=${ed.previewKey}` : "";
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

  const toggle = useRef(() => undefined as void);
  toggle.current = () => play(!playing);
  useEffect(() => {
    let byKeyboard = false; // was the focused control reached with Tab, or clicked?
    const onPointer = () => { byKeyboard = false; };
    function onKey(e: KeyboardEvent) {
      const el = e.target as HTMLElement;
      if (e.key === "Tab") byKeyboard = true;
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
  const problem = ed.error || (failed ? reel.error || "Something went wrong with this video." : "");
  const ready = reel && edit ? (ed as LoadedEditor) : null;

  return (
    <div className="ed">
      <TopBar ed={ed} onOpen={setVideoId} onNew={() => setPage("home")} onDelete={remove} onRender={render} onFinal={() => setStep("final")} />
      {problem && (
        <div className="ed-problem" role="alert">
          <p>{problem}</p>
          {ed.unsaved && <button type="button" className="btn btn-secondary btn-sm" onClick={ed.retry}>Try again</button>}
          {ed.error && <button type="button" className="icon-btn" aria-label="Dismiss" onClick={() => ed.setError("")}><X size={15} /></button>}
        </div>
      )}
      <div className="ed-body">
        <nav className="ed-rail" aria-label="Editing steps">
          {STEPS.map(({ id, label, icon: Icon }) => (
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
                  {active && <p className="muted">Elio is writing down every word, removing the pauses and planning each line. A short clip usually takes under a minute.</p>}
                </div>
              </div>
            )}
            {ready && step === "style" && <StylePanel ed={ready} />}
            {ready && step === "trim" && <TrimPanel ed={ready} time={time} onSeek={seek} />}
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
          ref={frame} src={src} failed={failed} waiting={failed ? "No preview" : reel?.stage_detail && !edit ? reel.stage_detail : "Loading"} time={time} total={timeline?.total || 0} playing={playing} muted={muted}
          onLoad={onFrameLoad} onPlay={() => play(!playing)} onSeek={seek}
          onMute={() => { send("mute", { value: !muted }); setMuted(!muted); }}
        />
      </div>
      {timeline && edit && <Timeline timeline={timeline} meta={ed.meta} time={time} selected={step === "story" && lineId ? lineId : live} onSeek={seek} onPick={setLineId} />}
    </div>
  );
}
