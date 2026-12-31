import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  AgentProfile,
  AgentsConfig,
  Approval,
  AuditEvent,
  CostRollup,
  Health,
  LLMSettings,
  Task,
  api,
  ApiConnectionError,
  ApiHttpError,
  errorText,
  getActor,
  getApiToken,
  preview,
  setActor,
  setApiToken,
} from "../api";
import { Intensity, resolveTaskOptions } from "../lib/intensity";

export type Page = "home" | "chat" | "editor" | "studio" | "styles" | "lab" | "connections" | "agents" | "settings";
const PAGES: Page[] = ["home", "chat", "editor", "studio", "styles", "lab", "connections", "agents", "settings"];

/** Where the app is, as kept in the address bar: ?page=editor&video=reel_1 (or &chat=task_1). */
function readPlace() {
  const q = new URLSearchParams(window.location.search);
  const page = q.get("page") as Page;
  return { page: PAGES.includes(page) ? page : q.get("chat") ? ("chat" as Page) : ("home" as Page), video: q.get("video") || "", chat: q.get("chat") || "" };
}

const RUNNING = ["queued", "planning", "executing", "reviewing", "synthesizing"] as const;

type WorkspaceValue = {
  page: Page;
  setPage: (p: Page) => void;
  /** The video the Editor or Studio is showing. Kept in the address. */
  videoId: string;
  setVideoId: (id: string) => void;
  /** Go to a video where it is worked on: its Editor, or Studio for one from the old prompt-only maker. */
  goTo: (p: Page) => void;
  openVideo: (reel: { id: string; edit?: unknown }) => void;
  /** A style chosen on the Styles page for the next video; Home reads it, then clears it. */
  pickedStyle: string;
  setPickedStyle: (id: string) => void;
  health: Health | null;
  tasks: Task[];
  approvals: Approval[];
  selectedId: string;
  setSelectedId: (id: string) => void;
  selected: Task | null;
  error: string;
  connectionIssue: string;
  workspaceWarnings: string[];
  setError: (e: string) => void;
  refreshing: boolean;
  busy: boolean;
  resolvingId: string;
  softPoll: () => Promise<void>;
  refresh: () => Promise<void>;
  sendMessage: (prompt: string, opts: { intensity: Intensity; askBeforeActing: boolean; packId: string }) => Promise<boolean>;
  resolve: (id: string, action: string, extra?: Record<string, string>) => Promise<void>;
  pendingForSelected: Approval[];
  hasActiveRuns: boolean;
  /** Delete a whole chat (every turn). Throws with the reason when Elio is still replying. */
  deleteChat: (id: string) => Promise<void>;
  connectedCount: number;
  // agents
  agentsConfig: AgentsConfig | null;
  selectedAgentId: string;
  agentDraft: AgentProfile | null;
  agentsMsg: string;
  agentsBusy: boolean;
  savePresetId: string;
  setSavePresetId: (v: string) => void;
  savePresetName: string;
  setSavePresetName: (v: string) => void;
  selectAgent: (id: string) => void;
  saveAgent: () => Promise<void>;
  applyPreset: (id: string) => Promise<void>;
  resetAgents: () => Promise<void>;
  saveCurrentAsPreset: (forceHitl: boolean) => Promise<void>;
  toggleAgentTool: (tool: string) => void;
  setAgentDraft: React.Dispatch<React.SetStateAction<AgentProfile | null>>;
  // connectors
  connectors: any;
  mcpEnabled: boolean;
  setMcpEnabled: (v: boolean) => void;
  mcpServersJson: string;
  setMcpServersJson: (v: string) => void;
  connectorsMsg: string;
  connectorsBusy: boolean;
  connectorDrafts: Record<string, Record<string, string>>;
  connectorConfigDrafts: Record<string, Record<string, string>>;
  expandedConnector: string | null;
  setExpandedConnector: (v: string | null) => void;
  saveMcpConnectors: () => Promise<void>;
  reloadMcpConnectors: () => Promise<void>;
  enableAppConnector: (id: string) => Promise<void>;
  disableAppConnector: (id: string) => Promise<void>;
  patchConnectorSecret: (id: string, key: string, value: string) => void;
  patchConnectorConfig: (id: string, key: string, value: string) => void;
  // settings
  llmSettings: LLMSettings | null;
  /** The model settings shown differ from the saved ones. */
  llmDirty: boolean;
  openrouterKeyDraft: string;
  setOpenrouterKeyDraft: (v: string) => void;
  connectOpenrouter: () => Promise<void>;
  disconnectOpenrouter: () => Promise<void>;
  openaiKeyDraft: string;
  setOpenaiKeyDraft: (v: string) => void;
  anthropicKeyDraft: string;
  setAnthropicKeyDraft: (v: string) => void;
  settingsMsg: string;
  settingsBusy: boolean;
  apiTokenDraft: string;
  setApiTokenDraft: (v: string) => void;
  actorDraft: string;
  setActorDraft: (v: string) => void;
  costs: CostRollup | null;
  auditEvents: AuditEvent[];
  memoryItems: Array<{ id: string; document?: string; metadata?: Record<string, unknown> }>;
  toolCatalog: Array<{ name: string; description?: string; requires_approval?: boolean }>;
  workingMemory: any;
  saveLlmSettings: () => Promise<void>;
  testLlmSettings: () => Promise<void>;
  patchSettings: (partial: Partial<LLMSettings>) => void;
  onProviderChange: (provider: string) => void;
  saveAccess: () => void;
  // inspect
  trace: any;
  replay: any;
  loadInspect: (taskId: string) => Promise<void>;
};

const Ctx = createContext<WorkspaceValue | null>(null);

export function useWorkspace() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useWorkspace outside provider");
  return v;
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [page, setPage] = useState<Page>(() => readPlace().page);
  const [health, setHealth] = useState<Health | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [selectedId, setSelectedId] = useState(() => readPlace().chat);
  const [videoId, setVideoId] = useState(() => readPlace().video);
  const [pickedStyle, setPickedStyle] = useState("");
  const shownPage = useRef(page);
  useEffect(() => {
    const url = new URL(window.location.href);
    const put = (key: string, value: string) => (value ? url.searchParams.set(key, value) : url.searchParams.delete(key));
    put("page", page === "home" ? "" : page);
    put("chat", page === "chat" ? selectedId : "");
    put("video", page === "editor" || page === "studio" ? videoId : "");
    if (url.href === window.location.href) { shownPage.current = page; return; }
    // Back returns to the previous page, and from a video in Studio to the library; switching chats is not a step
    const openedInStudio = page === "studio" && new URLSearchParams(window.location.search).get("video") !== (videoId || null);
    if (shownPage.current !== page || openedInStudio) window.history.pushState(null, "", url);
    else window.history.replaceState(null, "", url);
    shownPage.current = page;
  }, [page, selectedId, videoId]);
  useEffect(() => {
    function onBack() {
      const place = readPlace();
      shownPage.current = place.page;
      setPage(place.page);
      if (place.page === "chat") setSelectedId(place.chat);
      if (place.page === "editor" || place.page === "studio") setVideoId(place.video);
    }
    window.addEventListener("popstate", onBack);
    return () => window.removeEventListener("popstate", onBack);
  }, []);
  const lastEdited = useRef("");
  useEffect(() => { if (page === "editor" && videoId) lastEdited.current = videoId; }, [page, videoId]);
  /** Menu navigation: Studio opens its library, the Editor the video last worked on. */
  const goTo = useCallback((next: Page) => {
    if (next === "studio") setVideoId("");
    if (next === "editor") setVideoId((id) => lastEdited.current || id);
    setPage(next);
  }, []);
  const openVideo = useCallback((reel: { id: string; edit?: unknown }) => {
    setVideoId(reel.id);
    setPage(reel.edit ? "editor" : "studio");
  }, []);
  const [error, setError] = useState("");
  const [connectionIssue, setConnectionIssue] = useState("");
  const [workspaceWarnings, setWorkspaceWarnings] = useState<string[]>([]);
  const polling = useRef(false);
  const disconnected = useRef(false);
  const connectionCheck = useRef(0);
  const [refreshing, setRefreshing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [resolvingId, setResolvingId] = useState("");

  const [llmSettings, setLlmSettings] = useState<LLMSettings | null>(null);
  const [savedLlm, setSavedLlm] = useState("");
  const storeLlmSettings = useCallback((v: LLMSettings) => { setLlmSettings(v); setSavedLlm(JSON.stringify(v)); }, []);
  const [openaiKeyDraft, setOpenaiKeyDraft] = useState("");
  const [openrouterKeyDraft, setOpenrouterKeyDraft] = useState("");
  const [anthropicKeyDraft, setAnthropicKeyDraft] = useState("");
  const [settingsMsg, setSettingsMsg] = useState("");
  const [settingsBusy, setSettingsBusy] = useState(false);
  const [apiTokenDraft, setApiTokenDraft] = useState(getApiToken());
  const [actorDraft, setActorDraft] = useState(getActor());
  const [costs, setCosts] = useState<CostRollup | null>(null);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [memoryItems, setMemoryItems] = useState<
    Array<{ id: string; document?: string; metadata?: Record<string, unknown> }>
  >([]);
  const [toolCatalog, setToolCatalog] = useState<
    Array<{ name: string; description?: string; requires_approval?: boolean }>
  >([]);
  const [workingMemory, setWorkingMemory] = useState<any>(null);

  const [connectors, setConnectors] = useState<any>(null);
  const [mcpEnabled, setMcpEnabled] = useState(true);
  const [mcpServersJson, setMcpServersJson] = useState("[]");
  const [connectorsMsg, setConnectorsMsg] = useState("");
  const [connectorsBusy, setConnectorsBusy] = useState(false);
  const [connectorDrafts, setConnectorDrafts] = useState<Record<string, Record<string, string>>>({});
  const [connectorConfigDrafts, setConnectorConfigDrafts] = useState<Record<string, Record<string, string>>>({});
  const [expandedConnector, setExpandedConnector] = useState<string | null>(null);

  const [agentsConfig, setAgentsConfig] = useState<AgentsConfig | null>(null);
  const [selectedAgentId, setSelectedAgentId] = useState("research");
  const [agentDraft, setAgentDraft] = useState<AgentProfile | null>(null);
  const [agentsMsg, setAgentsMsg] = useState("");
  const [agentsBusy, setAgentsBusy] = useState(false);
  const [savePresetName, setSavePresetName] = useState("");
  const [savePresetId, setSavePresetId] = useState("");

  const [trace, setTrace] = useState<any>(null);
  const [replay, setReplay] = useState<any>(null);

  const selected = useMemo(() => tasks.find((t) => t.id === selectedId) || null, [tasks, selectedId]);

  const hasActiveRuns = useMemo(
    () => tasks.some((t) => (RUNNING as readonly string[]).includes(t.status)) || busy,
    [tasks, busy]
  );

  const pendingForSelected = useMemo(
    () => (selectedId ? approvals.filter((a) => a.task_id === selectedId) : approvals),
    [approvals, selectedId]
  );

  const connectedCount = useMemo(
    () => (connectors?.catalog || []).filter((c: any) => c.connected).length,
    [connectors]
  );

  const llmDirty = !!llmSettings && (JSON.stringify(llmSettings) !== savedLlm || !!(openaiKeyDraft || openrouterKeyDraft || anthropicKeyDraft).trim());

  const deleted = useRef(new Set<string>());
  const applyTasks = useCallback((t: Task[]) => {
    setTasks(t.filter((x) => !deleted.current.has(x.id))); // a poll that began before a delete still lists that chat
  }, []);

  const deleteChat = useCallback(async (id: string) => {
    let gone: string[];
    try {
      gone = (await api<{ deleted: string[] }>(`/v1/tasks/${id}`, { method: "DELETE" })).deleted;
    } catch (e) {
      throw new Error(errorText(e));
    }
    gone.forEach((x) => deleted.current.add(x));
    setTasks((prev) => prev.filter((t) => !deleted.current.has(t.id)));
    setApprovals((prev) => prev.filter((a) => !deleted.current.has(a.task_id)));
    setSelectedId((cur) => (deleted.current.has(cur) ? "" : cur));
  }, []);

  // A chat opened from a link or the approvals list may be older than the loaded history.
  const missing = !!selectedId && !tasks.some((t) => t.id === selectedId);
  useEffect(() => {
    if (!missing || connectionIssue) return;
    let active = true;
    api<Task>(`/v1/tasks/${selectedId}`)
      .then((t) => active && setTasks((prev) => (prev.some((x) => x.id === t.id) ? prev : [t, ...prev])))
      .catch((e) => { if (active && e instanceof ApiHttpError && e.status === 404) setSelectedId(""); });
    return () => { active = false; };
  }, [missing, selectedId, connectionIssue]);

  function updateConnection(results: PromiseSettledResult<any>[], check: number) {
    // Ignore a slower, older check after a newer request has already recovered.
    if (check !== connectionCheck.current) return;
    const failure = results.find((r) => r.status === "rejected") as PromiseRejectedResult | undefined;
    if (!failure) { setConnectionIssue(""); return; }
    if (failure.reason instanceof ApiConnectionError) {
      setHealth(null);
      setConnectionIssue("Elio is disconnected. Reconnecting automatically. Your saved chats haven't changed.");
    } else if (failure.reason instanceof ApiHttpError && failure.reason.status === 401) {
      setConnectionIssue("Elio needs a valid API token. Update it in Settings.");
    } else {
      setConnectionIssue("Elio couldn't load chat history or approvals. Retrying automatically.");
    }
  }

  const softPoll = useCallback(async () => {
    if (polling.current) return;
    polling.current = true;
    const check = ++connectionCheck.current;
    try {
      const calls: Promise<any>[] = [api<Task[]>("/v1/tasks?limit=60"), api<Approval[]>("/v1/approvals"), api<Health>("/health")];
      if (selectedId) calls.push(api<Task>(`/v1/tasks/${selectedId}`));
      const settled = await Promise.allSettled(calls);
      if (settled[0].status === "fulfilled") applyTasks(settled[0].value);
      if (settled[1].status === "fulfilled") setApprovals(settled[1].value);
      if (settled[2].status === "fulfilled") setHealth(settled[2].value);
      updateConnection(settled.slice(0, 3), check);
      if (selectedId && settled[3]?.status === "fulfilled") {
        const detail = settled[3].value as Task;
        setTasks((prev) => {
          const idx = prev.findIndex((t) => t.id === detail.id);
          if (idx < 0) return [detail, ...prev];
          const next = prev.slice();
          next[idx] = { ...next[idx], ...detail };
          return next;
        });
      }
    } catch {
      /* ignore */
    } finally { polling.current = false; }
  }, [applyTasks, selectedId]);

  const refresh = useCallback(async () => {
    const check = ++connectionCheck.current;
    try {
      setRefreshing(true);
      setError("");
      const results = await Promise.allSettled([
        api<Health>("/health"),
        api<Task[]>("/v1/tasks?limit=60"),
        api<Approval[]>("/v1/approvals"),
        api<LLMSettings>("/v1/settings/llm"),
        api<CostRollup>("/v1/costs?limit=20"),
        api<AuditEvent[]>("/v1/audit?limit=30"),
        api<any>("/v1/connectors"),
        api<AgentsConfig>("/v1/agents"),
        api<Array<{ id: string; document?: string; metadata?: Record<string, unknown> }>>("/v1/memory?limit=40"),
        api<Array<{ name: string; description?: string; requires_approval?: boolean }>>("/v1/tools"),
      ]);
      const labels = ["health", "tasks", "approvals", "model settings", "usage totals", "activity log", "connections", "agents", "memory", "tools"];
      updateConnection(results.slice(0, 3), check);
      setWorkspaceWarnings(results.flatMap((r, i) => r.status === "rejected" && i > 2 ? [labels[i]] : []));
      const val = <T,>(i: number): T | undefined =>
        results[i].status === "fulfilled" ? (results[i] as PromiseFulfilledResult<T>).value : undefined;

      const h = val<Health>(0);
      const t = val<Task[]>(1);
      const a = val<Approval[]>(2);
      const s = val<LLMSettings>(3);
      const c = val<CostRollup>(4);
      const au = val<AuditEvent[]>(5);
      const conn = val<any>(6);
      const ag = val<AgentsConfig>(7);
      const mem = val<Array<{ id: string; document?: string; metadata?: Record<string, unknown> }>>(8);
      const tools = val<Array<{ name: string; description?: string; requires_approval?: boolean }>>(9);

      if (h) setHealth(h);
      if (t) applyTasks(t);
      if (a) setApprovals(a);
      if (s) storeLlmSettings(s);
      if (c) setCosts(c);
      if (au) setAuditEvents(au);
      if (mem) setMemoryItems(mem);
      if (tools) setToolCatalog(tools);
      if (conn) {
        setConnectors(conn);
        setMcpEnabled(!!conn?.mcp?.enabled);
        setMcpServersJson(JSON.stringify(conn?.mcp?.servers_config || [], null, 2));
      }
      if (ag) {
        setAgentsConfig(ag);
        setAgentDraft((prev) => {
          if (!prev) return ag.agents.find((x) => x.id === selectedAgentId) || ag.agents[0] || null;
          return prev;
        });
      }
    } catch (e: any) {
      setError(errorText(e));
    } finally {
      setRefreshing(false);
    }
  }, [applyTasks, selectedAgentId]);

  useEffect(() => {
    refresh();
  }, []);

  useEffect(() => {
    const ms = hasActiveRuns || connectionIssue ? 2000 : 8000;
    const id = setInterval(() => softPoll(), ms);
    return () => clearInterval(id);
  }, [hasActiveRuns, connectionIssue, softPoll]);

  useEffect(() => {
    if (connectionIssue) { disconnected.current = true; return; }
    if (disconnected.current) {
      disconnected.current = false;
      // Reload Settings/connectors too after the API becomes reachable again.
      refresh();
    }
  }, [connectionIssue, refresh]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "openrouter") {
      setPage("settings");
      setSettingsMsg(params.get("error") || "Connected to OpenRouter. Free-only mode is on.");
      window.history.replaceState({}, "", window.location.pathname);
      refresh();
    } else if (params.get("connected") === "youtube" || params.get("connected") === "instagram") {
      const which = params.get("connected") === "youtube" ? "YouTube" : "Instagram";
      setPage("connections");
      const err = params.get("error");
      setConnectorsMsg(err ? `${which} sign-in failed: ${err}` : `Connected ${which}`);
      window.history.replaceState({}, "", window.location.pathname);
    } else if (params.get("connected") === "elevenlabs") {
      setPage("connections");
      setConnectorsMsg(params.get("error") || "Connected ElevenLabs");
      window.history.replaceState({}, "", window.location.pathname);
    } else if (params.get("connected") === "github") {
      setPage("connections");
      setExpandedConnector("github");
      const err = params.get("error");
      const user = params.get("user");
      if (err) setConnectorsMsg(`GitHub OAuth failed: ${err}`);
      else setConnectorsMsg(user ? `Connected to GitHub as ${user}` : "Connected to GitHub");
      window.history.replaceState({}, "", window.location.pathname);
      refresh();
    }
  }, [refresh]);

  async function sendMessage(
    prompt: string,
    opts: { intensity: Intensity; askBeforeActing: boolean; packId: string }
  ) {
    if (!prompt.trim() || busy || (selected && !["completed", "failed", "rejected"].includes(selected.status))) return false;
    setBusy(true);
    setError("");
    try {
      const mapped = resolveTaskOptions(opts.intensity, opts.askBeforeActing, opts.packId);
      const body: Record<string, unknown> = { prompt, force_hitl: mapped.force_hitl, execution_mode: mapped.execution_mode };
      if (selectedId) body.parent_task_id = selectedId;
      if (mapped.preset_id) body.preset_id = mapped.preset_id;
      const task = await api<Task>("/v1/tasks", {
        method: "POST",
        body: JSON.stringify(body),
      });
      setSelectedId(task.id);
      setTasks((prev) => [task, ...prev]);
      setPage("chat");
      await softPoll();
      return true;
    } catch (e: any) {
      setError(errorText(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function resolve(id: string, action: string, extra: Record<string, string> = {}) {
    const target = approvals.find((a) => a.id === id);
    setApprovals((prev) => prev.filter((a) => a.id !== id));
    setResolvingId(id);
    try {
      await api(`/v1/approvals/${id}`, {
        method: "POST",
        body: JSON.stringify({ action, note: "elio", actor: getActor(), ...extra }),
      });
      if (target?.task_id) {
        setTasks((prev) =>
          prev.map((t) =>
            t.id === target.task_id && t.status === "awaiting_approval"
              ? { ...t, status: action === "reject" ? "rejected" : "executing" }
              : t
          )
        );
      }
      await softPoll();
    } catch (e: any) {
      setError(errorText(e));
      await softPoll();
    } finally {
      setResolvingId("");
    }
  }

  async function loadInspect(taskId: string) {
    setTrace(null);
    setReplay(null);
    setWorkingMemory(null);
    const [trRes, rpRes, wmRes, detailRes] = await Promise.allSettled([
      api(`/v1/traces/${taskId}`),
      api(`/v1/replay/${taskId}`),
      api(`/v1/memory/working/${taskId}`),
      api<Task>(`/v1/tasks/${taskId}`),
    ]);
    if (trRes.status === "fulfilled") setTrace(trRes.value);
    if (rpRes.status === "fulfilled") setReplay(rpRes.value);
    if (wmRes.status === "fulfilled") setWorkingMemory(wmRes.value);
    if (detailRes.status === "fulfilled") {
      const detail = detailRes.value;
      setTasks((prev) => {
        const idx = prev.findIndex((t) => t.id === detail.id);
        if (idx < 0) return [detail, ...prev];
        const next = prev.slice();
        next[idx] = { ...next[idx], ...detail };
        return next;
      });
    }
  }

  async function saveLlmSettings() {
    if (!llmSettings) return;
    setSettingsBusy(true);
    setSettingsMsg("");
    try {
      const body: Record<string, any> = {
        llm_provider: llmSettings.llm_provider,
        openrouter_supervisor_model: llmSettings.openrouter_supervisor_model,
        openrouter_specialist_model: llmSettings.openrouter_specialist_model,
        openrouter_free_only: llmSettings.openrouter_free_only,
        embedding_provider: llmSettings.embedding_provider,
        ollama_host: llmSettings.ollama_host,
        openai_base_url: llmSettings.openai_base_url,
        supervisor_model: llmSettings.supervisor_model,
        specialist_model: llmSettings.specialist_model,
        embed_model: llmSettings.embed_model,
        openai_supervisor_model: llmSettings.openai_supervisor_model,
        openai_specialist_model: llmSettings.openai_specialist_model,
        openai_embed_model: llmSettings.openai_embed_model,
        anthropic_supervisor_model: llmSettings.anthropic_supervisor_model,
        anthropic_specialist_model: llmSettings.anthropic_specialist_model,
      };
      if (openaiKeyDraft.trim()) body.openai_api_key = openaiKeyDraft.trim();
      if (openrouterKeyDraft.trim()) body.openrouter_api_key = openrouterKeyDraft.trim();
      if (anthropicKeyDraft.trim()) body.anthropic_api_key = anthropicKeyDraft.trim();
      const saved = await api<LLMSettings>("/v1/settings/llm", {
        method: "PUT",
        body: JSON.stringify(body),
      });
      storeLlmSettings(saved);
      setOpenaiKeyDraft("");
      setOpenrouterKeyDraft("");
      setAnthropicKeyDraft("");
      setSettingsMsg("Saved. Workers pick this up on the next LLM call.");
      await refresh();
    } catch (e: any) {
      setSettingsMsg(errorText(e));
    } finally {
      setSettingsBusy(false);
    }
  }

  async function testLlmSettings() {
    setSettingsBusy(true);
    setSettingsMsg("");
    try {
      const res = await api<{ ok: boolean; sample?: string; error?: string; model?: string; provider?: string }>(
        "/v1/settings/llm/test",
        { method: "POST", body: "{}" }
      );
      if (res.ok) setSettingsMsg(`Connected · ${res.provider}/${res.model} · ${preview(res.sample, 80)}`);
      else setSettingsMsg(res.error || "Provider check failed");
    } catch (e: any) {
      setSettingsMsg(errorText(e));
    } finally {
      setSettingsBusy(false);
    }
  }

  async function connectOpenrouter() {
    setSettingsBusy(true);
    try {
      const result = await api<{ authorize_url: string }>("/v1/settings/openrouter/connect", { method: "POST" });
      window.location.href = result.authorize_url;
    } catch (e: any) { setSettingsMsg(e.message || "Could not connect OpenRouter"); }
    finally { setSettingsBusy(false); }
  }

  async function disconnectOpenrouter() {
    setSettingsBusy(true);
    try {
      storeLlmSettings(await api<LLMSettings>("/v1/settings/llm", {
        method: "PUT", body: JSON.stringify({ clear_openrouter_key: true }),
      }));
      setOpenrouterKeyDraft("");
      setSettingsMsg("Disconnected OpenRouter. You can also revoke Elio's key in your OpenRouter account.");
    } catch (e: any) { setSettingsMsg(e.message || "Could not disconnect"); }
    finally { setSettingsBusy(false); }
  }

  function patchSettings(partial: Partial<LLMSettings>) {
    setLlmSettings((prev) => (prev ? { ...prev, ...partial } : prev));
  }

  function onProviderChange(provider: string) {
    if (!llmSettings) return;
    const preset = llmSettings.presets[provider];
    const next: Partial<LLMSettings> = { llm_provider: provider };
    if (preset) {
      if (provider === "openrouter") {
        next.openrouter_supervisor_model = "openrouter/free";
        next.openrouter_specialist_model = "openrouter/free";
        next.openrouter_free_only = true;
        next.embedding_provider = "none";
      } else if (provider === "openai") {
        next.openai_supervisor_model = preset.supervisor_models[0];
        next.openai_specialist_model = preset.specialist_models[0];
        next.openai_embed_model = preset.embed_models[0];
      } else if (provider === "anthropic") {
        next.anthropic_supervisor_model = preset.supervisor_models[0];
        next.anthropic_specialist_model = preset.specialist_models[0];
      } else if (provider === "ollama") {
        next.supervisor_model = preset.supervisor_models[0];
        next.specialist_model = preset.specialist_models[0];
        next.embed_model = preset.embed_models[0];
      }
    }
    patchSettings(next);
  }

  function saveAccess() {
    setActor(actorDraft);
    setApiToken(apiTokenDraft);
    setSettingsMsg("Access settings saved in this browser.");
    refresh();
  }

  async function saveMcpConnectors() {
    setConnectorsBusy(true);
    setConnectorsMsg("");
    try {
      const servers = JSON.parse(mcpServersJson);
      if (!Array.isArray(servers)) throw new Error("MCP servers must be a JSON array");
      const res = await api("/v1/connectors/mcp", {
        method: "PUT",
        body: JSON.stringify({ enabled: mcpEnabled, servers }),
      });
      setConnectorsMsg(`Saved · ${(res.status?.registered || []).length} MCP tools registered`);
      await refresh();
    } catch (e: any) {
      setConnectorsMsg(errorText(e));
    } finally {
      setConnectorsBusy(false);
    }
  }

  async function reloadMcpConnectors() {
    setConnectorsBusy(true);
    setConnectorsMsg("");
    try {
      const res = await api("/v1/connectors/mcp/reload", { method: "POST", body: "{}" });
      setConnectorsMsg(`Reloaded · ${(res.registered || []).length} tools`);
      await refresh();
    } catch (e: any) {
      setConnectorsMsg(errorText(e));
    } finally {
      setConnectorsBusy(false);
    }
  }

  async function enableAppConnector(connectorId: string) {
    setConnectorsBusy(true);
    setConnectorsMsg("");
    try {
      const res = await api(`/v1/connectors/${connectorId}/enable`, {
        method: "POST",
        body: JSON.stringify({
          secrets: connectorDrafts[connectorId] || {},
          config: connectorConfigDrafts[connectorId] || {},
        }),
      });
      setConnectorsMsg(`Connected · ${(res.status?.registered || []).length} MCP tools live`);
      setConnectorDrafts((prev) => ({ ...prev, [connectorId]: {} }));
      await refresh();
    } catch (e: any) {
      setConnectorsMsg(errorText(e));
    } finally {
      setConnectorsBusy(false);
    }
  }

  async function disableAppConnector(connectorId: string) {
    setConnectorsBusy(true);
    setConnectorsMsg("");
    try {
      await api(`/v1/connectors/${connectorId}/disable`, { method: "POST", body: "{}" });
      setConnectorsMsg(`Disconnected ${connectorId}`);
      await refresh();
    } catch (e: any) {
      setConnectorsMsg(errorText(e));
    } finally {
      setConnectorsBusy(false);
    }
  }

  function patchConnectorSecret(connectorId: string, key: string, value: string) {
    setConnectorDrafts((prev) => ({
      ...prev,
      [connectorId]: { ...(prev[connectorId] || {}), [key]: value },
    }));
  }

  function patchConnectorConfig(connectorId: string, key: string, value: string) {
    setConnectorConfigDrafts((prev) => ({
      ...prev,
      [connectorId]: { ...(prev[connectorId] || {}), [key]: value },
    }));
  }

  function selectAgent(id: string) {
    const a = agentsConfig?.agents.find((x) => x.id === id);
    setSelectedAgentId(id);
    if (a) setAgentDraft({ ...a, tools: [...(a.tools || [])] });
  }

  async function saveAgent() {
    if (!agentDraft) return;
    setAgentsBusy(true);
    setAgentsMsg("");
    try {
      const saved = await api<AgentProfile>(`/v1/agents/${agentDraft.id}`, {
        method: "PUT",
        body: JSON.stringify({
          display_name: agentDraft.display_name,
          instructions: agentDraft.instructions,
          output_contract: agentDraft.output_contract,
          tools: agentDraft.tools,
          model: agentDraft.model,
          requires_hitl: agentDraft.requires_hitl,
          enabled: agentDraft.enabled,
        }),
      });
      setAgentDraft(saved);
      setAgentsMsg(`Saved ${saved.display_name}`);
      setAgentsConfig(await api<AgentsConfig>("/v1/agents"));
    } catch (e: any) {
      setAgentsMsg(errorText(e));
    } finally {
      setAgentsBusy(false);
    }
  }

  async function applyPreset(presetId: string) {
    setAgentsBusy(true);
    setAgentsMsg("");
    try {
      const snap = await api<AgentsConfig>(`/v1/agents/presets/${presetId}/apply`, {
        method: "POST",
        body: "{}",
      });
      setAgentsConfig(snap);
      const a = snap.agents.find((x) => x.id === selectedAgentId) || snap.agents[0];
      if (a) setAgentDraft({ ...a, tools: [...(a.tools || [])] });
      setAgentsMsg(`Applied pack · ${snap.presets.find((p) => p.id === presetId)?.name || presetId}`);
    } catch (e: any) {
      setAgentsMsg(errorText(e));
    } finally {
      setAgentsBusy(false);
    }
  }

  async function resetAgents() {
    setAgentsBusy(true);
    setAgentsMsg("");
    try {
      const snap = await api<AgentsConfig>("/v1/agents/reset", { method: "POST", body: "{}" });
      setAgentsConfig(snap);
      const a = snap.agents.find((x) => x.id === selectedAgentId) || snap.agents[0];
      if (a) setAgentDraft({ ...a, tools: [...(a.tools || [])] });
      setAgentsMsg("Reset to defaults");
    } catch (e: any) {
      setAgentsMsg(errorText(e));
    } finally {
      setAgentsBusy(false);
    }
  }

  async function saveCurrentAsPreset(forceHitl: boolean) {
    if (!savePresetId.trim() || !savePresetName.trim()) {
      setAgentsMsg("Preset id and name required");
      return;
    }
    setAgentsBusy(true);
    setAgentsMsg("");
    try {
      const snap = await api<AgentsConfig>("/v1/agents/presets", {
        method: "POST",
        body: JSON.stringify({
          id: savePresetId.trim(),
          name: savePresetName.trim(),
          description: "Saved from Elio",
          force_hitl: forceHitl,
        }),
      });
      setAgentsConfig(snap);
      setAgentsMsg(`Saved pack · ${savePresetName.trim()}`);
      setSavePresetId("");
      setSavePresetName("");
    } catch (e: any) {
      setAgentsMsg(errorText(e));
    } finally {
      setAgentsBusy(false);
    }
  }

  function toggleAgentTool(tool: string) {
    setAgentDraft((prev) => {
      if (!prev) return prev;
      const has = prev.tools.includes(tool);
      return {
        ...prev,
        tools: has ? prev.tools.filter((t) => t !== tool) : [...prev.tools, tool],
      };
    });
  }

  const value: WorkspaceValue = {
    page,
    setPage,
    videoId,
    setVideoId,
    goTo,
    openVideo,
    pickedStyle,
    setPickedStyle,
    health,
    tasks,
    approvals,
    selectedId,
    setSelectedId,
    selected,
    error,
    connectionIssue,
    workspaceWarnings,
    setError,
    refreshing,
    busy,
    resolvingId,
    softPoll,
    refresh,
    sendMessage,
    resolve,
    pendingForSelected,
    hasActiveRuns,
    deleteChat,
    connectedCount,
    agentsConfig,
    selectedAgentId,
    agentDraft,
    agentsMsg,
    agentsBusy,
    savePresetId,
    setSavePresetId,
    savePresetName,
    setSavePresetName,
    selectAgent,
    saveAgent,
    applyPreset,
    resetAgents,
    saveCurrentAsPreset,
    toggleAgentTool,
    setAgentDraft,
    connectors,
    mcpEnabled,
    setMcpEnabled,
    mcpServersJson,
    setMcpServersJson,
    connectorsMsg,
    connectorsBusy,
    connectorDrafts,
    connectorConfigDrafts,
    expandedConnector,
    setExpandedConnector,
    saveMcpConnectors,
    reloadMcpConnectors,
    enableAppConnector,
    disableAppConnector,
    patchConnectorSecret,
    patchConnectorConfig,
    llmSettings,
    llmDirty,
    openrouterKeyDraft,
    setOpenrouterKeyDraft,
    connectOpenrouter,
    disconnectOpenrouter,
    openaiKeyDraft,
    setOpenaiKeyDraft,
    anthropicKeyDraft,
    setAnthropicKeyDraft,
    settingsMsg,
    settingsBusy,
    apiTokenDraft,
    setApiTokenDraft,
    actorDraft,
    setActorDraft,
    costs,
    auditEvents,
    memoryItems,
    toolCatalog,
    workingMemory,
    saveLlmSettings,
    testLlmSettings,
    patchSettings,
    onProviderChange,
    saveAccess,
    trace,
    replay,
    loadInspect,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
