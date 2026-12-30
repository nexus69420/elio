import { GitHubConnect } from "../components/GitHubConnect";
import { ElevenLabsAccount } from "../components/ElevenLabsAccount";
import { SocialAccounts } from "../components/SocialAccounts";
import { useEffect, useState } from "react";
import { PageHead } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";

export function ConnectionsPage() {
  const w = useWorkspace();
  const {
    connectors,
    health,
    connectorsMsg,
    connectorsBusy,
    mcpEnabled,
    setMcpEnabled,
    mcpServersJson,
    setMcpServersJson,
    expandedConnector,
    setExpandedConnector,
    connectorDrafts,
    connectorConfigDrafts,
    reloadMcpConnectors,
    saveMcpConnectors,
    enableAppConnector,
    disableAppConnector,
    patchConnectorSecret,
    patchConnectorConfig,
  } = w;

  // a GitHub sign-in returns here: show the section it belongs to
  const [developer, setDeveloper] = useState(expandedConnector === "github");
  useEffect(() => { if (expandedConnector === "github") setDeveloper(true); }, [expandedConnector]);

  return (
    <div className="page narrow">
      <PageHead title="Accounts" sub="Where Elio posts your videos, and services it can use to make them. A video only goes out when you choose to post it." />

      {connectorsMsg && (
        <div className={/^(Connected|Reloaded|Disconnected|Saved)/.test(connectorsMsg) ? "settings-ok" : "alert"} role="status">{connectorsMsg}</div>
      )}

      <SocialAccounts />
      <p className="muted accounts-later">TikTok is planned. It needs an app review before posts can be public.</p>

      <h2 className="accounts-voices">Voices</h2>
      <ElevenLabsAccount />

      <details className="advanced" open={developer} onToggle={(e) => { if (e.target === e.currentTarget) setDeveloper(e.currentTarget.open); }}>
        <summary>Developer tools</summary>
        <div className="advanced-body">
        <p className="muted">Extra tools the Assistant can use in chat. You don't need these to make or post videos.</p>
        <div className="rows">
          {(connectors?.catalog || []).map((c: any) => (
            <div key={c.id} className="row row-wrap">
              <div>
                <strong>{c.name}</strong>
                <p className="muted">{c.description}{c.hitl_writes ? " Changes need your approval." : ""}</p>
              </div>
              {c.connected && <span className="pill good">{c.id === "github" && c.config?.GITHUB_DEFAULT_OWNER ? c.config.GITHUB_DEFAULT_OWNER : "On"}</span>}
              {c.id !== "github" && <button className="btn btn-secondary btn-sm" type="button" aria-expanded={expandedConnector === c.id} onClick={() => setExpandedConnector(expandedConnector === c.id ? null : c.id)}>
                {expandedConnector === c.id ? "Close" : c.connected ? "Manage" : "Set up"}
              </button>}
              {c.connected && <button className="btn btn-ghost btn-sm" type="button" disabled={connectorsBusy} onClick={() => disableAppConnector(c.id)}>Turn off</button>}

              {c.id === "github" && !c.connected && (
                <GitHubConnect configured={!!connectors?.github_device?.configured} onConnected={w.refresh} />
              )}

              {expandedConnector === c.id && c.id !== "github" && (
                <div className="connector-form">
                  {(c.secret_fields || []).map((f: any) => (
                    <div className="field" key={f.key}>
                      <label>
                        {f.label}
                        {c.secrets_masked?.[f.key] ? ` (saved: ${c.secrets_masked[f.key]})` : ""}
                      </label>
                      <input
                        type="password"
                        placeholder={c.secrets_set?.[f.key] ? "Leave blank to keep" : f.placeholder}
                        value={(connectorDrafts[c.id] || {})[f.key] || ""}
                        onChange={(e) => patchConnectorSecret(c.id, f.key, e.target.value)}
                      />
                    </div>
                  ))}
                  {(c.config_fields || []).map((f: any) => (
                    <div className="field" key={f.key}>
                      <label>{f.label}</label>
                      <input
                        placeholder={f.placeholder}
                        value={(connectorConfigDrafts[c.id] || {})[f.key] ?? c.config?.[f.key] ?? ""}
                        onChange={(e) => patchConnectorConfig(c.id, f.key, e.target.value)}
                      />
                    </div>
                  ))}
                  <button
                    className="btn btn-primary"
                    type="button"
                    disabled={connectorsBusy}
                    onClick={() => enableAppConnector(c.id)}
                  >
                    {c.connected ? "Save" : "Turn on"}
                  </button>
                </div>
              )}
            </div>
          ))}
          {!connectors?.catalog?.length && <p className="muted">Loading…</p>}
        </div>

        <details className="sub-details">
          <summary>Built-in tools and MCP servers</summary>
          <p className="muted">Built in: {(connectors?.builtins || []).map((t: any) => t.name.replace(/_/g, " ")).join(", ") || "none"}. Code runs in: {connectors?.code_sandbox || health?.code_sandbox || "local"}.</p>
          <label className="check">
            <input type="checkbox" checked={mcpEnabled} onChange={(e) => setMcpEnabled(e.target.checked)} />
            <span>Use MCP servers</span>
          </label>
          <div className="field">
            <label htmlFor="mcp-json">MCP servers (JSON)</label>
            <textarea id="mcp-json" className="mono" rows={8} value={mcpServersJson} onChange={(e) => setMcpServersJson(e.target.value)} />
          </div>
          <div className="actions">
            <button className="btn btn-primary" type="button" disabled={connectorsBusy} onClick={saveMcpConnectors}>Save servers</button>
            <button className="btn btn-secondary" type="button" disabled={connectorsBusy} onClick={reloadMcpConnectors}>Reload tools</button>
          </div>
        </details>
        </div>
      </details>
    </div>
  );
}
