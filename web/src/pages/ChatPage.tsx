import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowDown, Bot, ChevronDown, Hand, Lightbulb, ListVideo, MessageSquareText, Plus, ScanSearch, Subtitles, Trash2 } from "lucide-react";
import { ApprovalCard } from "../components/ApprovalCard";
import { ComposerBar } from "../components/ComposerBar";
import { Intensity } from "../lib/intensity";
import { api, statusTone, Task, taskLabel } from "../api";
import { Markdown } from "../components/Markdown";
import { useTaskStream } from "../lib/useTaskStream";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { ConnectionNotice } from "../components/ConnectionNotice";
import { ConfirmDialog, Menu, useToast } from "../components/ui";

const STARTERS = [
  { icon: Lightbulb, label: "Write 10 hooks", prompt: "Write 10 opening hooks for a short video about [your topic]. Each must work in the first 2 seconds, and no two should use the same trick." },
  { icon: MessageSquareText, label: "Draft a script", prompt: "Write a 30-second voiceover script about [your topic] for [your audience]: a hook, 3 clear points and one call to action." },
  { icon: ListVideo, label: "Plan a week of videos", prompt: "Plan 7 short videos for a channel about [your niche]. For each one give the idea, the hook and whether it suits talking head, faceless or B-roll." },
  { icon: Subtitles, label: "Improve a caption", prompt: "Rewrite this post caption so the first line makes people stop, and suggest 5 specific hashtags:\n\n[paste your caption]" },
];

const FINISHED = ["completed", "failed", "rejected"];

function readableError(message: string) {
  if (/Expecting value|JSONDecodeError|Unterminated string|Expecting.*delimiter/i.test(message)) {
    return "The model sent a reply Elio couldn't read. Try again, or choose another model in Settings.";
  }
  return message;
}

function when(iso?: string) {
  if (!iso) return "";
  const d = new Date(iso);
  const today = d.toDateString() === new Date().toDateString();
  return today ? d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" });
}

type ChatRow = { id: string; title: string; status: string; at?: string; waiting: boolean };

/** One row per conversation (its latest turn), with those waiting for an approval first. */
function useChats(): ChatRow[] {
  const { tasks, approvals } = useWorkspace();
  return useMemo(() => {
    const continued = new Set(tasks.map((t) => t.parent_task_id).filter(Boolean));
    const waiting = new Set(approvals.map((a) => a.task_id));
    const rows = tasks.filter((t) => !continued.has(t.id)).map((t) => ({ id: t.id, title: taskLabel(t), status: t.status, at: t.updated_at || t.created_at, waiting: waiting.has(t.id) }));
    for (const id of waiting) if (!rows.some((r) => r.id === id)) rows.push({ id, title: "Older chat", status: "awaiting_approval", at: undefined, waiting: true });
    return rows.sort((a, b) => Number(b.waiting) - Number(a.waiting));
  }, [tasks, approvals]);
}

function ChatHistory({ title, chats, onDelete }: { title: string; chats: ChatRow[]; onDelete: (row: ChatRow) => void }) {
  const { selectedId, setSelectedId } = useWorkspace();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const waiting = chats.filter((c) => c.waiting && c.id !== selectedId).length;
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <div className="chat-history" ref={root}>
      <button type="button" className="chat-title" aria-expanded={open} aria-label={`${title}. Show all chats`} onClick={() => setOpen(!open)}>
        <span>{title}</span> <ChevronDown size={15} />
      </button>
      {waiting > 0 && <button type="button" className="pill warn chat-waiting" onClick={() => setOpen(true)}><Hand size={12} /> {waiting} waiting for you</button>}
      {open && (
        <div className="chat-list">
          {!chats.length && <p className="muted">Your chats will be listed here.</p>}
          {chats.map((c) => (
            <div key={c.id} className={`chat-list-row ${c.id === selectedId ? "on" : ""}`}>
              <button type="button" className="chat-list-open" aria-current={c.id === selectedId || undefined} onClick={() => { setSelectedId(c.id); setOpen(false); }}>
                <span>{c.title}</span>
                <small className={c.waiting ? "warn" : statusTone(c.status) === "bad" ? "bad" : ""}>
                  {c.waiting ? "Waiting for you" : c.status === "failed" ? "Failed" : FINISHED.includes(c.status) ? when(c.at) : "Working"}
                </small>
              </button>
              <button type="button" className="icon-btn" aria-label={`Delete ${c.title}`} onClick={() => { setOpen(false); onDelete(c); }}><Trash2 size={15} /></button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function ChatPage({ inspectOpen, onToggleInspect }: { inspectOpen?: boolean; onToggleInspect?: () => void }) {
  const {
    selected: storedTask, selectedId, setSelectedId, approvals, busy, connectionIssue, sendMessage, resolve, resolvingId,
    error, setError, setPage, agentsConfig, deleteChat, health,
  } = useWorkspace();
  const toast = useToast();
  const chats = useChats();

  const streamEnabled = !!storedTask && !FINISHED.includes(storedTask.status);
  // Terminal snapshots also restore an interrupted draft after reopening a chat.
  const { snapshot, connected } = useTaskStream(selectedId, !!storedTask);
  const selected = snapshot?.task || storedTask;
  const [history, setHistory] = useState<Task[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const [showJump, setShowJump] = useState(false);
  const [copied, setCopied] = useState("");
  const [removing, setRemoving] = useState<ChatRow | null>(null);
  useEffect(() => {
    setHistory([]);
    setShowJump(false);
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

  const threadApprovals = selectedId ? approvals.filter((a) => a.task_id === selectedId) : [];
  const waiting = chats.filter((c) => c.waiting);

  async function onSend() {
    const text = draft.trim();
    if (!text || busy || streamEnabled) return;
    setDraft("");
    if (!await sendMessage(text, { intensity, askBeforeActing, packId })) {
      setDraft((current) => current || text);
    }
  }

  async function remove(row: ChatRow) {
    try {
      await deleteChat(row.id);
      toast("Chat deleted");
    } catch (e: any) {
      toast(e.message);
    }
  }

  const running = selected && !FINISHED.includes(selected.status);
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
    return <article className="msg-ai" aria-label="Elio reply">
      {live && <span className="pill">Draft</span>}
      <Markdown>{text}</Markdown>
      {!live && <button type="button" className="copy-reply" onClick={() => copyAnswer(turn.id, text)}>{copied === turn.id ? "Copied" : "Copy"}</button>}
    </article>;
  }

  return (
    <section className="chat">
      <header className="chat-bar">
        <ChatHistory title={title} chats={chats} onDelete={setRemoving} />
        <div className="chat-bar-right">
          {selectedId && <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setSelectedId(""); setError(""); }}><Plus size={15} /> New chat</button>}
          {selected && <Menu label="Chat options" items={[
            { label: inspectOpen ? "Hide run details" : "Show run details", icon: ScanSearch, onClick: () => onToggleInspect?.() },
            { label: "Delete chat", icon: Trash2, danger: true, onClick: () => setRemoving({ id: selected.id, title, status: selected.status, waiting: false }) },
          ]} />}
        </div>
      </header>

      <ConnectionNotice />
      {error && <div className="alert chat-alert" role="alert"><span>{error}</span><button type="button" className="link-btn" onClick={() => setError("")}>Dismiss</button></div>}

      <div className="chat-scroll" ref={scrollRef} onScroll={() => {
        const el = scrollRef.current;
        if (el) { pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 100; setShowJump(!pinned.current); }
      }}>
        {selectedId && !selected && !connectionIssue && <div className="empty">Opening chat…</div>}
        {!selectedId && (
          <div className="chat-empty">
            <h1>Ideas, scripts and plans</h1>
            <p>Talk through your next video here. The assistant writes and researches; you make the video itself on Home.</p>
            {health?.llm_provider === "stub" && (
              <div className="chat-setup">
                <Bot size={18} />
                <span>Elio has no AI model yet, so replies are only placeholders.</span>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setPage("settings")}>Choose a model</button>
              </div>
            )}
            {waiting.length > 0 && (
              <div className="chat-need">
                <h2 className="section-title">Waiting for you</h2>
                {waiting.map((c) => <button key={c.id} type="button" className="row-btn" onClick={() => setSelectedId(c.id)}><Hand size={16} /><span>{c.title}</span><span className="muted">Review</span></button>)}
              </div>
            )}
            <div className="starter-grid">
              {STARTERS.map((s) => (
                <button key={s.label} type="button" className="starter-card" onClick={() => { setDraft(s.prompt); document.querySelector<HTMLTextAreaElement>(".composer-input")?.focus(); }}>
                  <s.icon size={17} strokeWidth={1.75} /> {s.label}
                </button>
              ))}
            </div>
          </div>
        )}

        {selected && (
          <div className="chat-msgs">
            {history.map((turn) => <div className="chat-turn" key={turn.id}>
              <article className="msg-user" aria-label="Your message">{turn.prompt}</article>
              {assistantMessage(turn, turn.deliverable || "", turn.status !== "completed")}
              {turn.error && <div className="alert">{readableError(turn.error)}</div>}
            </div>)}
            <div className="chat-turn">
              <article className="msg-user" aria-label="Your message">{selected.prompt}</article>
              {assistantMessage(selected, answer, selected.status !== "completed")}
              {running && <div className="activity-row" role="status" aria-live="polite">
                <span className="activity-label" key={activity}>{activity}</span>
                {selected.status !== "awaiting_approval" && <span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span>}
                {snapshot?.detail && <span className="muted">{snapshot.detail}</span>}
                {!connected && <span className="muted">Checking for updates</span>}
              </div>}
              {threadApprovals.map((a) => (
                <ApprovalCard key={a.id} approval={a} busy={resolvingId === a.id} onResolve={resolve} />
              ))}
              {selected.error && <div className="alert" role="alert">{answer && (selected.status === "rejected" ? "This reply was not approved. " : "This reply was interrupted. ")}{readableError(selected.error)}</div>}
            </div>
          </div>
        )}
      </div>

      <div className="chat-foot">
        {showJump && <button type="button" className="btn btn-secondary btn-sm jump-latest" onClick={jumpToLatest}><ArrowDown size={14} /> Latest message</button>}
        <ComposerBar
          value={draft} onChange={setDraft} onSend={onSend} busy={busy || streamEnabled} waiting={selected?.status === "awaiting_approval"}
          intensity={intensity} onIntensity={setIntensity} packId={packId} onPack={setPackId}
          askBeforeActing={askBeforeActing} onAskBeforeActing={setAskBeforeActing} presets={agentsConfig?.presets || []}
        />
      </div>
      {removing && (
        <ConfirmDialog title="Delete this chat?" confirm="Delete chat" onClose={() => setRemoving(null)} onConfirm={() => remove(removing)}>
          Every message in “{removing.title}” is removed. This can't be undone.
        </ConfirmDialog>
      )}
    </section>
  );
}
