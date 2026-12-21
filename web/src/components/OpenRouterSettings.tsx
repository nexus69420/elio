import { useEffect, useState } from "react";
import { api } from "../api";
import { ModelSelect } from "./FormBits";
import { useWorkspace } from "../workspace/WorkspaceContext";

export function OpenRouterSettings() {
  const w = useWorkspace();
  const cfg = w.llmSettings!;
  const [models, setModels] = useState(["openrouter/free"]);
  const [discovery, setDiscovery] = useState("");
  useEffect(() => {
    let active = true;
    api<{ models: string[]; available: boolean }>("/v1/settings/openrouter/models")
      .then((r) => { if (active) { setModels(r.models); if (!r.available) setDiscovery("Model list unavailable. You can still use the default free pool or enter a free model ID."); } })
      .catch(() => { if (active) setDiscovery("Could not load model list. The default free pool is still selectable."); });
    return () => { active = false; };
  }, []);
  return <>
    <div className="actions">
      <button className="btn btn-primary" disabled={w.settingsBusy} onClick={w.connectOpenrouter}>
        {cfg.openrouter_api_key_set ? "Reconnect OpenRouter" : "Connect OpenRouter"}
      </button>
      {cfg.openrouter_api_key_set && <button className="btn btn-secondary" disabled={w.settingsBusy} onClick={w.disconnectOpenrouter}>Disconnect</button>}
      <span className="pill">{cfg.openrouter_api_key_set ? "Account connected" : "Not connected"}</span>
    </div>
    <p className="hint">Sign in with your own OpenRouter account. Your account's limits apply; a task can use several model requests.</p>
    <label className="check">
      <input type="checkbox" checked={cfg.openrouter_free_only} onChange={(e) => w.patchSettings({
        openrouter_free_only: e.target.checked,
        ...(e.target.checked ? { openrouter_supervisor_model: "openrouter/free", openrouter_specialist_model: "openrouter/free" } : {}),
      })} />
      <span>Free-only chat — block paid models and paid provider routes</span>
    </label>
    {!cfg.openrouter_free_only && <p className="hint">Paid models are allowed after Save and use your OpenRouter credits.</p>}
    <div className="grid-2">
      <ModelSelect label="Supervisor model" value={cfg.openrouter_supervisor_model} options={models} optionLabels={{ "openrouter/free": "Elio free pool (recommended)" }}
        onChange={(v) => w.patchSettings({ openrouter_supervisor_model: v })} />
      <ModelSelect label="Specialist model" value={cfg.openrouter_specialist_model} options={models} optionLabels={{ "openrouter/free": "Elio free pool (recommended)" }}
        onChange={(v) => w.patchSettings({ openrouter_specialist_model: v })} />
    </div>
    {discovery && <p className="hint">{discovery}</p>}
    <details>
      <summary>Advanced: use an API key</summary>
      <div className="field">
        <label>OpenRouter API key</label>
        <input type="password" autoComplete="off" placeholder={cfg.openrouter_api_key_set ? "Leave blank to keep current key" : "OpenRouter API key"}
          value={w.openrouterKeyDraft} onChange={(e) => w.setOpenrouterKeyDraft(e.target.value)} />
      </div>
    </details>
  </>;
}
