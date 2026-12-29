import { useEffect, useState } from "react";
import { OpenRouterSettings } from "../components/OpenRouterSettings";
import { api, errorText, formatUsd, preview, StudioDoctor } from "../api";
import { mergeOpts, ModelSelect } from "../components/FormBits";
import { useTheme } from "../lib/theme";
import { PageHead, Segmented, Tabs } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";

type Tab = "model" | "video" | "access" | "activity";

const OK = /^(Connected|Saved|Access|Disconnected)/;

function ModelTab() {
  const {
    health, llmSettings, llmDirty, openaiKeyDraft, setOpenaiKeyDraft, anthropicKeyDraft, setAnthropicKeyDraft,
    settingsMsg, settingsBusy, saveLlmSettings, testLlmSettings, patchSettings, onProviderChange,
  } = useWorkspace();
  if (!llmSettings) return <div className="empty">Loading settings…</div>;
  const provider = llmSettings.llm_provider;
  return (
    <form className="settings-form" onSubmit={(e) => { e.preventDefault(); if (llmDirty) saveLlmSettings(); }}>
      <p className="muted">The AI that writes scripts, plans edits and answers in the Assistant.</p>
      <div className="field">
        <label htmlFor="provider">Provider</label>
        <select id="provider" value={provider} onChange={(e) => onProviderChange(e.target.value)}>
          {Object.entries(llmSettings.presets).map(([id, p]) => <option key={id} value={id}>{id === "stub" ? "None (placeholder replies)" : p.label}</option>)}
        </select>
      </div>
      {provider === "stub" && <p className="muted">Without a model Elio returns placeholder text. Editing your own footage still works.</p>}
          {llmSettings.presets[llmSettings.llm_provider]?.note && (
            <p className="hint">{llmSettings.presets[llmSettings.llm_provider].note}</p>
          )}

          {llmSettings.llm_provider === "ollama" && (
            <>
              <div className="field">
                <label>Ollama address</label>
                <input
                  value={llmSettings.ollama_host}
                  onChange={(e) => patchSettings({ ollama_host: e.target.value })}
                />
              </div>
              <div className="grid-2">
                <ModelSelect
                  label="Planning model"
                  value={llmSettings.supervisor_model}
                  options={mergeOpts(llmSettings.presets.ollama?.supervisor_models, health?.llm?.models)}
                  onChange={(v) => patchSettings({ supervisor_model: v })}
                />
                <ModelSelect
                  label="Writing model"
                  value={llmSettings.specialist_model}
                  options={mergeOpts(llmSettings.presets.ollama?.specialist_models, health?.llm?.models)}
                  onChange={(v) => patchSettings({ specialist_model: v })}
                />
              </div>
            </>
          )}

          {llmSettings.llm_provider === "openai" && (
            <>
              <div className="field">
                <label>
                  API key {llmSettings.openai_api_key_set ? `(saved: ${llmSettings.openai_api_key_masked})` : ""}
                </label>
                <input
                  type="password"
                  autoComplete="off"
                  placeholder={llmSettings.openai_api_key_set ? "Leave blank to keep" : "sk-..."}
                  value={openaiKeyDraft}
                  onChange={(e) => setOpenaiKeyDraft(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Server address (OpenAI or compatible)</label>
                <input
                  value={llmSettings.openai_base_url}
                  onChange={(e) => patchSettings({ openai_base_url: e.target.value })}
                />
              </div>
              <div className="grid-2">
                <ModelSelect
                  label="Planning model"
                  value={llmSettings.openai_supervisor_model}
                  options={llmSettings.presets.openai?.supervisor_models || []}
                  onChange={(v) => patchSettings({ openai_supervisor_model: v })}
                />
                <ModelSelect
                  label="Writing model"
                  value={llmSettings.openai_specialist_model}
                  options={llmSettings.presets.openai?.specialist_models || []}
                  onChange={(v) => patchSettings({ openai_specialist_model: v })}
                />
              </div>
            </>
          )}

          {llmSettings.llm_provider === "anthropic" && (
            <>
              <div className="field">
                <label>
                  API key{" "}
                  {llmSettings.anthropic_api_key_set ? `(saved: ${llmSettings.anthropic_api_key_masked})` : ""}
                </label>
                <input
                  type="password"
                  autoComplete="off"
                  placeholder={llmSettings.anthropic_api_key_set ? "Leave blank to keep" : "sk-ant-..."}
                  value={anthropicKeyDraft}
                  onChange={(e) => setAnthropicKeyDraft(e.target.value)}
                />
              </div>
              <div className="grid-2">
                <ModelSelect
                  label="Planning model"
                  value={llmSettings.anthropic_supervisor_model}
                  options={llmSettings.presets.anthropic?.supervisor_models || []}
                  onChange={(v) => patchSettings({ anthropic_supervisor_model: v })}
                />
                <ModelSelect
                  label="Writing model"
                  value={llmSettings.anthropic_specialist_model}
                  options={llmSettings.presets.anthropic?.specialist_models || []}
                  onChange={(v) => patchSettings({ anthropic_specialist_model: v })}
                />
              </div>
            </>
          )}

          {llmSettings.llm_provider === "openrouter" && <OpenRouterSettings />}

          {llmSettings.llm_provider !== "stub" && <details className="sub-details">
            <summary>Memory between chats</summary>
            <div className="field">
              <label>Find related past chats with</label>
              <select value={llmSettings.embedding_provider} onChange={(e) => patchSettings({ embedding_provider: e.target.value as typeof llmSettings.embedding_provider })}>
                <option value="auto">Provider default ({llmSettings.effective_embedding_provider})</option>
                <option value="none">Off</option>
                <option value="ollama">Local Ollama embeddings</option>
                <option value="openai">OpenAI embeddings (may cost money)</option>
              </select>
              <p className="hint">Chats are always saved. This only controls whether Elio looks through old ones for context.</p>
            </div>
            {(llmSettings.embedding_provider === "ollama" || (llmSettings.embedding_provider === "auto" && llmSettings.effective_embedding_provider === "ollama")) && <>
              {llmSettings.llm_provider !== "ollama" && <div className="field"><label>Ollama address</label><input value={llmSettings.ollama_host} onChange={(e) => patchSettings({ ollama_host: e.target.value })} /></div>}
              <ModelSelect label="Embedding model" value={llmSettings.embed_model} options={llmSettings.presets.ollama?.embed_models || []} onChange={(v) => patchSettings({ embed_model: v })} />
            </>}
            {(llmSettings.embedding_provider === "openai" || (llmSettings.embedding_provider === "auto" && llmSettings.llm_provider === "openai")) && <>
              <ModelSelect label="OpenAI embedding model" value={llmSettings.openai_embed_model} options={llmSettings.presets.openai?.embed_models || []} onChange={(v) => patchSettings({ openai_embed_model: v })} />
              {llmSettings.llm_provider !== "openai" && <div className="field"><label>OpenAI key for embeddings</label><input type="password" autoComplete="off" value={openaiKeyDraft} onChange={(e) => setOpenaiKeyDraft(e.target.value)} placeholder={llmSettings.openai_api_key_set ? "Leave blank to keep" : "OpenAI API key"} /></div>}
            </>}
          </details>}

      {settingsMsg && !settingsMsg.startsWith("Access") && !llmDirty && <div className={OK.test(settingsMsg) ? "settings-ok" : "alert"} role="status">{settingsMsg}</div>}
      {settingsMsg && llmDirty && !OK.test(settingsMsg) && <div className="alert" role="status">{settingsMsg}</div>}
      <div className="save-bar">
        <button className="btn btn-primary" type="submit" disabled={settingsBusy || !llmDirty}>{settingsBusy ? "Working…" : "Save"}</button>
        <button className="btn btn-secondary" type="button" disabled={settingsBusy || llmDirty || provider === "stub"} onClick={testLlmSettings}>Test connection</button>
        <span className="muted">{llmDirty ? "Unsaved changes" : "All changes saved"}</span>
      </div>
    </form>
  );
}

const CHECK_NAMES: Record<string, string> = {
  node: "Node.js", hyperframes_cli: "Renderer", ffmpeg: "FFmpeg", ffprobe: "FFprobe", browser: "Render browser", voice: "Voiceover voice", agent_sdk: "Claude scene builder",
};

function VideoTab() {
  const { setPage } = useWorkspace();
  const [doctor, setDoctor] = useState<StudioDoctor | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<StudioDoctor>("/v1/studio/doctor").then(setDoctor).catch((e) => setError(errorText(e))); }, []);
  if (error) return <div className="alert">{error}</div>;
  if (!doctor) return <div className="empty">Checking this computer…</div>;
  return (
    <>
      <p className="settings-lead">{doctor.render_ready ? "This computer is ready to make videos." : "This computer can't make videos yet. Fix the items marked below."}</p>
      <div className="rows">
        {Object.entries(doctor.checks).map(([id, c]) => (
          <div className="row" key={id}>
            <span className={`dot ${c.ok ? "on" : c.optional ? "" : "off"}`} />
            <div>
              <strong>{CHECK_NAMES[id] || id}</strong>
              {!c.ok && <p className="muted">{id === "agent_sdk" ? "Off. Add an Anthropic key in AI model to get richer animated scenes." : c.fix || c.detail}</p>}
            </div>
            <span className="muted">{c.ok ? "Ready" : c.optional ? "Optional" : "Missing"}</span>
          </div>
        ))}
      </div>
      <p className="muted">Voice, captions, pace and music are set for each agent. <button type="button" className="link-btn" onClick={() => setPage("agents")}>Open Agents</button></p>
    </>
  );
}

function AccessTab() {
  const { health, apiTokenDraft, setApiTokenDraft, actorDraft, setActorDraft, saveAccess, settingsMsg } = useWorkspace();
  return (
    <form className="settings-form" onSubmit={(e) => { e.preventDefault(); saveAccess(); }}>
      <p className="muted">Kept in this browser only.</p>
      <div className="field">
        <label htmlFor="actor">Your name in the activity log</label>
        <input id="actor" value={actorDraft} onChange={(e) => setActorDraft(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="token">API token</label>
        <input id="token" type="password" autoComplete="off" value={apiTokenDraft} onChange={(e) => setApiTokenDraft(e.target.value)} />
        <span className="muted">{health?.auth_required ? "This server needs a token." : "Not needed: this server doesn't ask for one."}</span>
      </div>
      {settingsMsg.startsWith("Access") && <div className="settings-ok" role="status">Saved in this browser.</div>}
      <div className="save-bar"><button className="btn btn-primary" type="submit">Save</button></div>
    </form>
  );
}

function when(iso?: string) {
  return iso ? new Date(iso).toLocaleString([], { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "";
}

function ActivityTab() {
  const { costs, auditEvents, memoryItems, toolCatalog, setSelectedId, setPage } = useWorkspace();
  const [all, setAll] = useState(false);
  const events = all ? auditEvents : auditEvents.slice(0, 8);
  return (
    <>
      <section>
        <h2 className="section-title">Chat spending <span className="muted">{formatUsd(costs?.total_cost_usd)} in recent chats</span></h2>
        {costs?.tasks?.length ? (
          <div className="rows">
            {costs.tasks.slice(0, 8).map((row) => (
              <button key={row.task_id} type="button" className="row" onClick={() => { setSelectedId(row.task_id); setPage("chat"); }}>
                <span className="row-text">{preview(row.prompt_preview, 80)}</span>
                <span className="muted">{formatUsd(row.cost_usd)}</span>
              </button>
            ))}
          </div>
        ) : <p className="muted">Nothing spent yet.</p>}
      </section>
      <section>
        <h2 className="section-title">Recent activity</h2>
        {events.length ? (
          <div className="rows">
            {events.map((ev) => (
              <div className="row" key={ev.id}>
                <span className="row-text">{ev.action.replace(/^studio\./, "").replace(/[._]/g, " ")}</span>
                <span className="muted">{when(ev.created_at)}</span>
              </div>
            ))}
          </div>
        ) : <p className="muted">Nothing has happened yet.</p>}
        {auditEvents.length > 8 && <button type="button" className="link-btn" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${auditEvents.length}`}</button>}
      </section>
      <details className="sub-details">
        <summary>Assistant tools ({toolCatalog.length}) and memory ({memoryItems.length})</summary>
        <div className="rows">
          {toolCatalog.map((t) => <div className="row" key={t.name}><div><strong>{t.name}</strong><p className="muted">{preview(t.description, 100)}</p></div>{t.requires_approval && <span className="muted">Asks first</span>}</div>)}
          {memoryItems.slice(0, 12).map((m) => <div className="row" key={m.id}><span className="row-text">{preview(m.document, 120)}</span><span className="muted">Memory</span></div>)}
        </div>
      </details>
    </>
  );
}

export function SettingsPage() {
  const { connectionIssue, workspaceWarnings, refresh, setPage } = useWorkspace();
  const { theme, setTheme } = useTheme();
  const [tab, setTab] = useState<Tab>("model");
  return (
    <div className="page narrow">
      <PageHead title="Settings">
        <Segmented label="Theme" value={theme} onChange={setTheme} options={[{ id: "dark", label: "Dark" }, { id: "light", label: "Light" }]} />
      </PageHead>
      <div className="phone-links">
        <button type="button" className="btn btn-secondary" onClick={() => setPage("agents")}>Agents</button>
        <button type="button" className="btn btn-secondary" onClick={() => setPage("connections")}>Accounts</button>
      </div>
      {!connectionIssue && workspaceWarnings.length > 0 && (
        <div className="alert" role="status">Couldn't load: {workspaceWarnings.join(", ")}.<button type="button" className="link-btn" onClick={refresh}>Try again</button></div>
      )}
      <Tabs label="Settings" value={tab} onChange={setTab} tabs={[
        { id: "model", label: "AI model" }, { id: "video", label: "Video engine" }, { id: "access", label: "Access" }, { id: "activity", label: "Activity" },
      ]} />
      <div className="settings-body">
        {tab === "model" && <ModelTab />}
        {tab === "video" && <VideoTab />}
        {tab === "access" && <AccessTab />}
        {tab === "activity" && <ActivityTab />}
      </div>
    </div>
  );
}
