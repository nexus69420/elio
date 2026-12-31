import { useCallback, useEffect, useState } from "react";
import { Copy, ExternalLink, Loader2, Youtube, Instagram } from "lucide-react";
import { api, errorText, SocialAccount } from "../api";
import { ConfirmDialog, Dialog, useToast } from "./ui";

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
  const [showSetup, setShowSetup] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const toast = useToast();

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
      setShowSetup(false);
      toast(`Keys saved. Now connect ${meta.name}.`);
    } catch (e: any) {
      setMsg(errorText(e));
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
      setMsg(errorText(e));
      setBusy(false);
    }
  }

  async function disconnect() {
    setBusy(true);
    try {
      onChange(await api<Record<string, SocialAccount>>(`/v1/studio/social/${id}`, { method: "DELETE" }));
      toast(`${meta.name} disconnected`);
    } catch (e) {
      setMsg(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const state = acc.connected ? "Connected" : acc.configured ? "Ready to connect" : "Not set up";
  return (
    <section className="panel account">
      <div className="account-head">
        <span className="account-icon" style={{ background: meta.color }}><Icon size={20} /></span>
        <div>
          <h2>{meta.name}</h2>
          <p className="muted">{acc.connected ? acc.account?.name : id === "youtube" ? "Post to Shorts" : "Post to Reels"}{acc.connected && acc.account?.page ? ` · ${acc.account.page}` : ""}</p>
        </div>
        <span className={`pill ${acc.connected ? "good" : ""}`}><span className={`dot ${acc.connected ? "on" : ""}`} /> {state}</span>
      </div>
      <div className="actions">
        {!acc.connected && acc.configured && (
          <button type="button" className="btn btn-primary" disabled={busy} onClick={connect}>{busy && <Loader2 size={15} className="spin" />} Connect {meta.name}</button>
        )}
        {!acc.connected && <button type="button" className={`btn ${acc.configured ? "btn-ghost" : "btn-primary"}`} onClick={() => setShowSetup(true)}>{acc.configured ? "Change app keys" : `Set up ${meta.name}`}</button>}
        {acc.connected && <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => setLeaving(true)}>Disconnect</button>}
      </div>
      {msg && !showSetup && <p className="muted" role="status">{msg}</p>}
      <p className="muted">{acc.notes}</p>

      {leaving && (
        <ConfirmDialog title={`Disconnect ${meta.name}?`} confirm="Disconnect" onClose={() => setLeaving(false)} onConfirm={disconnect}>
          Elio can't post there, scheduled posts included, until you sign in again.
        </ConfirmDialog>
      )}
      {showSetup && (
        <Dialog label={`Set up ${meta.name}`} className="dialog account-setup" onClose={() => setShowSetup(false)}>
          <h2>Set up {meta.name}</h2>
          <p>You do this once. {meta.name} asks you to own a free developer app; its keys stay on this computer.</p>
          <ol>{acc.setup.map((step, i) => <li key={i}>{step}</li>)}</ol>
          <a className="btn btn-secondary" href={meta.console} target="_blank" rel="noreferrer">Open the developer site <ExternalLink size={14} /></a>
          <div className="field">
            <span>Redirect URI</span>
            <div className="copy-row">
              <code>{acc.redirect_uri}</code>
              <button type="button" className="btn btn-secondary" onClick={() => navigator.clipboard.writeText(acc.redirect_uri).then(() => toast("Copied"), () => toast("Select the address to copy it"))}>
                <Copy size={14} /> Copy
              </button>
            </div>
          </div>
          <div className="field">
            <label htmlFor={`${id}-client`}>{meta.idLabel}</label>
            <input id={`${id}-client`} value={clientId} onChange={(e) => setClientId(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`${id}-secret`}>{meta.secretLabel}{acc.client_secret ? ` (saved: ${acc.client_secret})` : ""}</label>
            <input id={`${id}-secret`} type="password" autoComplete="off" value={secret} placeholder={acc.client_secret ? "Leave blank to keep" : ""} onChange={(e) => setSecret(e.target.value)} />
          </div>
          {msg && <div className="alert">{msg}</div>}
          <div className="actions">
            <button type="button" className="btn btn-secondary" onClick={() => setShowSetup(false)}>Cancel</button>
            <button type="button" className="btn btn-primary" disabled={busy || !clientId} onClick={saveApp}>Save keys</button>
          </div>
        </Dialog>
      )}
    </section>
  );
}

export function SocialAccounts() {
  const [view, setView] = useState<Record<string, SocialAccount> | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    api<Record<string, SocialAccount>>("/v1/studio/social").then(setView).catch((e) => setError(errorText(e)));
  }, []);
  useEffect(load, [load]);

  if (error) return <div className="alert">{error}<button type="button" className="link-btn" onClick={() => { setError(""); load(); }}>Try again</button></div>;
  return (
    <div className="accounts">
      {view ? Object.entries(view).map(([id, acc]) => <AccountCard key={id} id={id} acc={acc} onChange={setView} />)
        : <><div className="skeleton account-loading" /><div className="skeleton account-loading" /></>}
    </div>
  );
}
