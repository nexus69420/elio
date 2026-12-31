import { useCallback, useEffect, useState } from "react";
import { AudioLines, Loader2 } from "lucide-react";
import { api, errorText } from "../api";
import { ConfirmDialog, useToast } from "./ui";

type View = { connected: boolean; connected_at: string; subtitles: boolean };

/** Sign in to ElevenLabs on their own page. No key to copy, and Elio never sees the password. */
export function ElevenLabsAccount() {
  const [view, setView] = useState<View | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [leaving, setLeaving] = useState(false);
  const toast = useToast();
  const load = useCallback(() => { api<View>("/v1/studio/elevenlabs").then(setView).catch((e) => setError(errorText(e))); }, []);
  useEffect(load, [load]);

  async function connect() {
    setBusy(true);
    setError("");
    try {
      window.location.href = (await api<{ url: string }>("/v1/studio/elevenlabs/connect", { method: "POST" })).url;
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  }

  async function disconnect() {
    setBusy(true);
    try {
      setView(await api<View>("/v1/studio/elevenlabs", { method: "DELETE" }));
      toast("ElevenLabs disconnected");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function subtitles(on: boolean) {
    setError("");
    try {
      setView(await api<View>("/v1/studio/elevenlabs/subtitles", { method: "PUT", body: JSON.stringify({ on }) }));
    } catch (e) {
      setError(errorText(e));
    }
  }

  return (
    <section className="panel account">
      <div className="account-head">
        <span className="account-icon" style={{ background: "#111" }}><AudioLines size={20} /></span>
        <div>
          <h2>ElevenLabs</h2>
          <p className="muted">Natural voices and subtitles from your own account</p>
        </div>
        {view && <span className={`pill ${view.connected ? "good" : ""}`}><span className={`dot ${view.connected ? "on" : ""}`} /> {view.connected ? "Connected" : "Not connected"}</span>}
      </div>
      <div className="actions">
        {view && !view.connected && <button type="button" className="btn btn-primary" disabled={busy} onClick={connect}>{busy && <Loader2 size={15} className="spin" />} Connect ElevenLabs</button>}
        {view?.connected && <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => setLeaving(true)}>Disconnect</button>}
      </div>
      {view && <label className="check"><input type="checkbox" checked={view.subtitles} onChange={(e) => subtitles(e.target.checked)} /><span>Use it for subtitles on videos I upload. This sends their sound to ElevenLabs, never the picture, and uses about 830 credits a minute.</span></label>}
      {error && <p className="muted" role="alert">{error}{!view && <> <button type="button" className="link-btn" onClick={() => { setError(""); load(); }}>Try again</button></>}</p>}
      <p className="muted">You sign in on ElevenLabs' page. Scripts Elio reads aloud are sent there too. ElevenLabs' free plan is for non-commercial use only.</p>
      {leaving && <ConfirmDialog title="Disconnect ElevenLabs?" confirm="Disconnect" onClose={() => setLeaving(false)} onConfirm={disconnect}>Elio stops using your ElevenLabs account until you sign in again.</ConfirmDialog>}
    </section>
  );
}
