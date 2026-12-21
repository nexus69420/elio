import { useEffect, useMemo, useRef, useState } from "react";
import {
  Bug,
  ChevronDown,
  Code2,
  Plug,
  Search,
  Sparkles,
  Wrench,
} from "lucide-react";
import { ApprovalCard } from "../components/ApprovalCard";
import { ComposerBar } from "../components/ComposerBar";
import { Intensity } from "../lib/intensity";
import { api, Task, taskLabel } from "../api";
import { Markdown } from "../components/Markdown";
import { useTaskStream } from "../lib/useTaskStream";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { ConnectionNotice } from "../components/ConnectionNotice";

const STARTERS = [
  {
    id: "explore",
    icon: Search,
    tone: "amber",
    label: "Explore and understand code",
    prompt: "Explore this workspace and explain the main architecture in plain language.",
  },
  {
    id: "build",
    icon: Wrench,
    tone: "violet",
    label: "Build a new feature, app, or tool",
    prompt: "Help me plan and build a small feature end-to-end, starting with a short design.",
  },
  {
    id: "review",
    icon: Code2,
    tone: "green",
    label: "Review code and suggest changes",
    prompt: "Review recent changes and suggest the highest-impact improvements.",
  },
  {
    id: "fix",
    icon: Bug,
    tone: "rose",
    label: "Fix issues and failures",
    prompt: "Help me diagnose and fix the most likely failures in this project.",
  },
] as const;

function readableError(message: string) {
  if (/Expecting value|JSONDecodeError|Unterminated string|Expecting.*delimiter/i.test(message)) {
    return "The model sent a reply Elio couldn't read. Try again, or choose another model in Settings.";
  }
  return message;
}

export function ChatPage({
  inspectOpen,
  onToggleInspect,
}: {
  inspectOpen?: boolean;
  onToggleInspect?: () => void;
}) {
  const {
    selected: storedTask,
    selectedId,
    approvals,
    busy,
    connectionIssue,
    sendMessage,
    resolve,
    resolvingId,
    error,
    setPage,
    connectedCount,
    agentsConfig,
  } = useWorkspace();

  const streamEnabled = !!storedTask && !["completed", "failed", "rejected"].includes(storedTask.status);
  // Terminal snapshots also restore an interrupted draft after reopening a chat.
  const { snapshot, connected } = useTaskStream(selectedId, !!storedTask);
  const selected = snapshot?.task || storedTask;
  const [history, setHistory] = useState<Task[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const [showJump, setShowJump] = useState(false);
  const [copied, setCopied] = useState("");
  useEffect(() => {
    setHistory([]);
    pinned.current = true;
  }, [selectedId]);
  useEffect(() => {
    // A chat opened while offline has no task yet. Fetch its earlier turns
    // when the task arrives, and retry after the connection recovers.
    if (!selectedId || !storedTask || connectionIssue) return;
    let active = true;
    api<Task[]>(`/v1/tasks/${selectedId}/conversation`).then((turns) => {
      if (active) setHistory(turns.slice(0, -1));
    }).catch(() => {});
    return () => { active = false; };
  }, [selectedId, storedTask?.id, connectionIssue]);
  const answer = selected?.deliverable || snapshot?.answer || "";
  useEffect(() => {
    if (pinned.current && scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [answer, selected?.status, selectedId, history, approvals]);

  const [draft, setDraft] = useState("");
  const [intensity, setIntensity] = useState<Intensity>("assist");
  const [askBeforeActing, setAskBeforeActing] = useState(true);
  const [packId, setPackId] = useState("");

  const threadApprovals = useMemo(
    () => (selectedId ? approvals.filter((a) => a.task_id === selectedId) : []),
    [approvals, selectedId]
  );

  async function onSend() {
    const text = draft.trim();
    if (!text || busy || streamEnabled) return;
    setDraft("");
    if (!await sendMessage(text, { intensity, askBeforeActing, packId })) {
      setDraft((current) => current || text);
    }
  }

  const running = selected && !["completed", "failed", "rejected"].includes(selected.status);
  const title = selected ? taskLabel(history[0] || selected) : "New chat";
  const statusLabels: Record<string, string> = { queued: "Getting ready", planning: "Thinking", executing: "Working", reviewing: "Reviewing", synthesizing: "Writing", awaiting_approval: "Waiting for your approval" };
  const activity = selected?.status === "awaiting_approval" ? "Waiting for your approval" : snapshot?.label || statusLabels[selected?.status || ""] || "Thinking";
  function jumpToLatest() {
    pinned.current = true;
    setShowJump(false);
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }
  async function copyAnswer(id: string, text: string) {
    try { await navigator.clipboard.writeText(text); setCopied(id); } catch { setCopied(""); }
  }
  function assistantMessage(turn: Task, text: string, live = false) {
    if (!text) return null;
    return <article className="message-row assistant-row" aria-label="Elio reply">
      <div className="assistant-avatar" aria-hidden="true"><Sparkles size={16} /></div>
      <div className="assistant-content">
        <div className="message-author">Elio {live && <span className="draft-badge">Draft</span>}</div>
        <div className="msg ai"><Markdown>{text}</Markdown></div>
        {!live && <div className="message-actions"><button className="copy-reply" onClick={() => copyAnswer(turn.id, text)}>{copied === turn.id ? "Copied" : "Copy reply"}</button></div>}
      </div>
    </article>;
  }

  return (
    <section className="chat">
      <header className="chat-bar">
        <button type="button" className="chat-title">
          {title} <ChevronDown size={14} />
        </button>
        <div className="chat-bar-right">
          {connectedCount === 0 && (
            <button type="button" className="chip-plus" onClick={() => setPage("connections")}>
              + Connect
            </button>
          )}
          <button
            type="button"
            className={`chip-quiet btnish ${inspectOpen ? "on" : ""}`}
            onClick={onToggleInspect}
          >
            Inspect
          </button>
        </div>
      </header>

      {error && <div className="alert">{error}</div>}
      <ConnectionNotice />

      <div className="chat-scroll" ref={scrollRef} onScroll={() => {
        const el = scrollRef.current;
        if (el) { pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100; setShowJump(!pinned.current); }
      }}>
        {!selected && (
          <div className="chat-empty">
            <div className="chat-empty-mark">
              <Sparkles size={22} />
            </div>
            <h3>What should we work on?</h3>
            <p>Pick a starter or type anything below.</p>
            <div className="starter-grid">
              {STARTERS.map((s) => {
                const Icon = s.icon;
                return (
                  <button
                    key={s.id}
                    type="button"
                    className={`starter-card tone-${s.tone}`}
                    onClick={() => setDraft(s.prompt)}
                  >
                    <span className="starter-ico">
                      <Icon size={15} strokeWidth={2} />
                    </span>
                    <span>{s.label}</span>
                  </button>
                );
              })}
            </div>
            {connectedCount === 0 && (
              <button type="button" className="pill-btn" onClick={() => setPage("connections")}>
                <Plug size={14} /> Connect a tool
              </button>
            )}
          </div>
        )}

        {selected && (
          <div className="chat-msgs">
            {history.map((turn) => <div className="chat-turn" key={turn.id}>
              <article className="message-row user-row" aria-label="Your message"><div className="msg user">{turn.prompt}</div></article>
              {assistantMessage(turn, turn.deliverable || "", turn.status !== "completed")}
              {turn.error && <div className="msg err">{readableError(turn.error)}</div>}
            </div>)}
            <div className="chat-turn">
              <article className="message-row user-row" aria-label="Your message"><div className="msg user">{selected.prompt}</div></article>
              {assistantMessage(selected, answer, selected.status !== "completed")}
              {running && <div className="activity-row" role="status" aria-live="polite">
                {!answer && <div className="assistant-avatar" aria-hidden="true"><Sparkles size={16} /></div>}
                <div className="activity-content">
                  <span className="activity-label" key={activity}>{activity}</span>
                  {selected.status !== "awaiting_approval" && <span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span>}
                  {snapshot?.detail && <span className="activity-detail">{snapshot.detail}</span>}
                  {!connected && <span className="activity-detail">Checking for updates</span>}
                </div>
              </div>}
              {threadApprovals.map((a) => (
                <ApprovalCard key={a.id} approval={a} busy={resolvingId === a.id} onResolve={resolve} />
              ))}
              {selected.error && <div className="msg err" role="alert">{answer && (selected.status === "rejected" ? "This reply was not approved. " : "This reply was interrupted. ")}{readableError(selected.error)}</div>}
            </div>
          </div>
        )}
      </div>

      {showJump && <button className="jump-latest" onClick={jumpToLatest}>↓ Latest message</button>}
      <ComposerBar
        value={draft}
        onChange={setDraft}
        onSend={onSend}
        busy={busy || streamEnabled}
        intensity={intensity}
        onIntensity={setIntensity}
        packId={packId}
        onPack={setPackId}
        askBeforeActing={askBeforeActing}
        onAskBeforeActing={setAskBeforeActing}
        presets={agentsConfig?.presets || []}
      />
    </section>
  );
}
