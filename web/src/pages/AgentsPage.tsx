import { StudioCrew } from "../components/StudioCrew";
import { PromptInput } from "../components/FormBits";
import { useState } from "react";
import { ConfirmDialog, PageHead } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";

function ChatAgentsSection() {
  const {
    agentsConfig,
    selectedAgentId,
    agentDraft,
    setAgentDraft,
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
  } = useWorkspace();
  const [confirmReset, setConfirmReset] = useState(false);

  return (
    <div className="advanced-body">
      <p className="muted">These answer in the Assistant. They don't make videos.</p>
      {agentsMsg && (
        <div className={/^(Saved|Applied|Reset)/.test(agentsMsg) ? "settings-ok" : "alert"}>{agentsMsg}</div>
      )}

      <section>
        <h3 className="section-title">Packs</h3>
        <div className="rows">
          {(agentsConfig?.presets || []).map((p) => (
            <div key={p.id} className="row">
              <div><strong>{p.name}</strong><p className="muted">{p.description}</p></div>
              {agentsConfig?.active_preset_id === p.id ? <span className="pill good">In use</span>
                : <button type="button" className="btn btn-secondary btn-sm" disabled={agentsBusy} onClick={() => applyPreset(p.id)}>Use</button>}
            </div>
          ))}
        </div>
        <details className="sub-details">
          <summary>Save the current set-up as a pack</summary>
          <div className="inline-form">
            <input aria-label="Pack id" placeholder="Short id, e.g. my_pack" value={savePresetId} onChange={(e) => setSavePresetId(e.target.value)} />
            <input aria-label="Pack name" placeholder="Name" value={savePresetName} onChange={(e) => setSavePresetName(e.target.value)} />
            <button className="btn btn-secondary" type="button" disabled={agentsBusy} onClick={() => saveCurrentAsPreset(true)}>Save pack</button>
          </div>
        </details>
      </section>

      <div className="crew">
        <div className="crew-list">
          {(agentsConfig?.agents || []).map((a) => (
            <button key={a.id} type="button" className={`crew-row ${selectedAgentId === a.id ? "on" : ""}`} onClick={() => selectAgent(a.id)}>
              <span className={`dot ${a.enabled ? "on" : ""}`} /><span className="crew-name">{a.display_name}</span><small>{a.enabled ? "" : "Off"}</small>
            </button>
          ))}
        </div>

        <div className="panel crew-detail">
          {!agentDraft ? (
            <div className="empty">Select an agent</div>
          ) : (
            <>
              <div className="crew-head"><h2>{agentDraft.display_name}</h2></div>
              <div className="field">
                <label>Display name</label>
                <input
                  value={agentDraft.display_name}
                  onChange={(e) => setAgentDraft({ ...agentDraft, display_name: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Instructions</label>
                <PromptInput
                  value={agentDraft.instructions}
                  onChange={(v) => setAgentDraft({ ...agentDraft, instructions: v })}
                  minRows={5}
                  maxHeight={220}
                />
              </div>
              <div className="field">
                <label>What it must return</label>
                <input
                  value={agentDraft.output_contract}
                  onChange={(e) => setAgentDraft({ ...agentDraft, output_contract: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Model</label>
                <input
                  value={agentDraft.model}
                  onChange={(e) => setAgentDraft({ ...agentDraft, model: e.target.value })}
                  placeholder="Same as in Settings"
                />
              </div>
              {agentDraft.kind === "specialist" && (
                <div className="field">
                  <label>Tools it may use</label>
                  <div className="tool-checks">
                    {(agentsConfig?.available_tools || []).map((t) => (
                      <label key={t} className="check">
                        <input
                          type="checkbox"
                          checked={agentDraft.tools.includes(t)}
                          onChange={() => toggleAgentTool(t)}
                        />
                        <span>{t}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}
              <div className="agents-flags">
                <label className="check">
                  <input
                    type="checkbox"
                    checked={agentDraft.requires_hitl}
                    onChange={(e) => setAgentDraft({ ...agentDraft, requires_hitl: e.target.checked })}
                  />
                  <span>Ask me before it acts</span>
                </label>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={agentDraft.enabled}
                    onChange={(e) => setAgentDraft({ ...agentDraft, enabled: e.target.checked })}
                  />
                  <span>On</span>
                </label>
              </div>
              <div className="save-bar">
                <button className="btn btn-primary" type="button" disabled={agentsBusy} onClick={saveAgent}>{agentsBusy ? "Saving…" : "Save changes"}</button>
                <button className="btn btn-ghost" type="button" disabled={agentsBusy} onClick={() => setConfirmReset(true)}>Reset all chat agents</button>
              </div>
              {confirmReset && (
                <ConfirmDialog title="Reset all chat agents?" confirm="Reset all" onClose={() => setConfirmReset(false)} onConfirm={resetAgents}>
                  Your changes to every chat agent are replaced by the defaults. The video crew isn't affected.
                </ConfirmDialog>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function AgentsPage() {
  return (
    <div className="page">
      <PageHead title="Agents" sub="The crew behind every video, in the order they work. Pick one to turn it on or off or change how it works." />
      <StudioCrew />
      <details className="advanced">
        <summary>Advanced: chat agents</summary>
        <ChatAgentsSection />
      </details>
    </div>
  );
}
