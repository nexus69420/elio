import { useCallback, useEffect, useState } from "react";
import { Copy, ExternalLink, Loader2, LogOut, Youtube, Instagram } from "lucide-react";
import { api, SocialAccount } from "../api";

const META: Record<string, { name: string; idLabel: string; secretLabel: string; icon: any; color: string; console: string }> = {
  youtube: {
    name: "YouTube",
    idLabel: "OAuth client ID",
    secretLabel: "OAuth client secret",
    icon: Youtube,
    color: "#ff0033",
    console: "https://console.cloud.google.com/apis/credentials",
  },
  instagram: {
    name: "Instagram",
    idLabel: "Meta App ID",
    secretLabel: "Meta App secret",
    icon: Instagram,
    color: "#e1306c",
    console: "https://developers.facebook.com/apps/",
  },
};

function AccountCard({
  id,
  acc,
  onChange,
}: {
  id: string;
  acc: SocialAccount;
  onChange: (v: Record<string, SocialAccount>) => void;
}) {
  const meta = META[id];
  const Icon = meta.icon;
  const [clientId, setClientId] = useState(acc.client_id);
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [showSetup, setShowSetup] = useState(!acc.configured);

  async function saveApp() {
    setBusy(true);
    setMsg("");
    try {
      const v = await api<Record<string, SocialAccount>>(`/v1/studio/social/${id}/app`, {
        method: "PUT",
        body: JSON.stringify({ client_id: clientId, client_secret: secret }),
      });
      setSecret("");
      onChange(v);
      setMsg("Saved. Now press Connect.");
    } catch (e: any) {
      setMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  async function connect() {
    setBusy(true);
    setMsg("");
    try {
      const { url } = await api<{ url: string }>(`/v1/studio/social/${id}/connect`, { method: "POST" });
      window.location.href = url;
    } catch (e: any) {
      setMsg(String(e.message || e));
      setBusy(false);
    }
  }

  async function disconnect() {
    setBusy(true);
    try {
      onChange(await api<Record<string, SocialAccount>>(`/v1/studio/social/${id}`, { method: "DELETE" }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={`social-card ${acc.connected ? "connected" : ""}`} style={{ ["--brand" as any]: meta.color }}>
      <div className="social-head">
        <span className="social-icon">
          <Icon size={20} />
        </span>
        <div>
          <strong>{meta.name}</strong>
          <div className="muted">{id === "youtube" ? "Shorts upload" : "Reels publishing"}</div>
        </div>
        <span className={`pill ${acc.connected ? "good" : acc.configured ? "warn" : "muted"}`}>
          {acc.connected ? "connected" : acc.configured ? "ready to connect" : "set up"}
        </span>
      </div>

      {acc.connected ? (
        <div className="social-account">
          {acc.account?.avatar && <img src={acc.account.avatar} alt="" />}
          <div>
            <strong>{acc.account?.name}</strong>
            {acc.account?.page && <div className="muted">Page: {acc.account.page}</div>}
          </div>
          <button type="button" className="btn btn-secondary" disabled={busy} onClick={disconnect}>
            <LogOut size={14} /> Disconnect
          </button>
        </div>
      ) : (
        <>
          {acc.configured && (
            <button type="button" className="btn btn-primary social-connect" disabled={busy} onClick={connect}>
              {busy ? <Loader2 size={15} className="spin" /> : <Icon size={15} />} Connect {meta.name}
            </button>
          )}
          <button type="button" className="link-btn" onClick={() => setShowSetup(!showSetup)}>
            {showSetup ? "Hide setup" : acc.configured ? "Change app keys" : "How to set up"}
          </button>
          {showSetup && (
            <div className="social-setup">
              <ol>
                {acc.setup.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ol>
              <div className="field">
                <label>Redirect URI to register</label>
                <div className="copy-row">
                  <code>{acc.redirect_uri}</code>
                  <button type="button" className="btn btn-secondary" onClick={() => navigator.clipboard.writeText(acc.redirect_uri)}>
                    <Copy size={14} /> Copy
                  </button>
                </div>
              </div>
              <a className="link-btn" href={meta.console} target="_blank" rel="noreferrer">
                Open the developer console <ExternalLink size={12} />
              </a>
              <div className="field">
                <label>{meta.idLabel}</label>
                <input value={clientId} onChange={(e) => setClientId(e.target.value)} />
              </div>
              <div className="field">
                <label>
                  {meta.secretLabel}
                  {acc.client_secret ? ` (saved: ${acc.client_secret})` : ""}
                </label>
                <input
                  type="password"
                  value={secret}
                  placeholder={acc.client_secret ? "Leave blank to keep" : ""}
                  onChange={(e) => setSecret(e.target.value)}
                />
              </div>
              <button type="button" className="btn btn-primary" disabled={busy || !clientId} onClick={saveApp}>
                Save app keys
              </button>
            </div>
          )}
        </>
      )}
      {msg && <div className="muted social-msg">{msg}</div>}
      <p className="muted social-note">{acc.notes}</p>
    </div>
  );
}

export function SocialAccounts() {
  const [view, setView] = useState<Record<string, SocialAccount> | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    api<Record<string, SocialAccount>>("/v1/studio/social")
      .then(setView)
      .catch((e) => setError(String(e.message || e)));
  }, []);
  useEffect(load, [load]);

  return (
    <div className="panel" style={{ marginBottom: 12 }}>
      <div className="panel-head">
        <h3>Social accounts</h3>
        <span className="pill">{view ? Object.values(view).filter((v) => v.connected).length : 0} connected</span>
      </div>
      <p className="muted" style={{ marginTop: 0 }}>
        Elio posts approved reels straight to your accounts. Each platform needs a free developer app that you own;
        your keys and sign-in stay on this machine.
      </p>
      {error && <div className="alert">{error}</div>}
      <div className="social-grid">
        {view && Object.entries(view).map(([id, acc]) => <AccountCard key={id} id={id} acc={acc} onChange={setView} />)}
        <div className="social-card soon">
          <div className="social-head">
            <span className="social-icon">♪</span>
            <div>
              <strong>TikTok</strong>
              <div className="muted">Content Posting API</div>
            </div>
            <span className="pill muted">later</span>
          </div>
          <p className="muted social-note">
            TikTok requires an audited app before posts can be public, so it comes after YouTube and Instagram.
          </p>
        </div>
      </div>
    </div>
  );
}
