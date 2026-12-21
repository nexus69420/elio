import { useEffect, useRef, useState } from "react";
import { api } from "../api";

type Device = {
  session_id: string;
  user_code: string;
  verification_uri: string;
  interval: number;
  expires_in: number;
  expiresAt: number;
};

export function GitHubConnect({ configured, onConnected }: {
  configured: boolean;
  onConnected: () => Promise<void>;
}) {
  const [device, setDevice] = useState<Device | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const current = useRef<string | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (current.current) void api(`/v1/connectors/github/device/${current.current}`, { method: "DELETE" }).catch(() => {});
    };
  }, []);

  async function cancel() {
    const id = current.current;
    current.current = null;
    setDevice(null);
    if (id) await api(`/v1/connectors/github/device/${id}`, { method: "DELETE" }).catch(() => {});
  }

  async function start() {
    setBusy(true);
    setMessage("");
    try {
      await cancel();
      const result = await api<Device>("/v1/connectors/github/device", { method: "POST" });
      if (!mounted.current) {
        void api(`/v1/connectors/github/device/${result.session_id}`, { method: "DELETE" }).catch(() => {});
        return;
      }
      current.current = result.session_id;
      setDevice({ ...result, expiresAt: Date.now() + result.expires_in * 1000 });
    } catch (e: any) {
      setMessage(e.message || "Could not start GitHub sign-in. Try again.");
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  useEffect(() => {
    if (!device) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      if (Date.now() >= device!.expiresAt) {
        if (!stopped) { setMessage("This code expired. Connect again for a new code."); void cancel(); }
        return;
      }
      try {
        const result = await api<{ status: string; login?: string; interval?: number }>(
          `/v1/connectors/github/device/${device!.session_id}/poll`, { method: "POST" }
        );
        if (stopped || current.current !== device!.session_id) return;
        if (result.status === "connected") {
          current.current = null;
          setDevice(null);
          setMessage(`Connected as ${result.login}`);
          await onConnected();
        } else if (result.status === "pending") {
          timer = setTimeout(poll, (result.interval || device!.interval) * 1000);
        } else {
          current.current = null;
          setDevice(null);
          setMessage(result.status === "denied" ? "Sign-in was cancelled on GitHub." : "This code expired. Connect again.");
        }
      } catch {
        if (!stopped) { setMessage("Could not check sign-in. Connect again to retry."); void cancel(); }
      }
    }
    timer = setTimeout(poll, device.interval * 1000);
    return () => { stopped = true; clearTimeout(timer); };
  }, [device]);

  return <div className="connector-form">
    {!configured && <p className="hint">GitHub sign-in is not available on this installation yet.</p>}
    {!device && <button className="btn btn-primary" disabled={!configured || busy} onClick={start}>
      {busy ? "Starting sign-in…" : "Connect GitHub"}
    </button>}
    {device && <div role="status" aria-live="polite">
      <p>Enter this code on GitHub to connect your account.</p>
      <div className="device-code">{device.user_code}</div>
      <div className="actions">
        <a className="btn btn-primary" href={device.verification_uri} target="_blank" rel="noreferrer">Open GitHub</a>
        <button className="btn btn-secondary" onClick={() => navigator.clipboard.writeText(device.user_code).catch(() => setMessage("Select the code above to copy it."))}>Copy code</button>
        <button className="btn btn-secondary" onClick={() => void cancel()}>Cancel</button>
      </div>
      <p className="hint">Waiting for authorization. This code expires in {Math.ceil(device.expires_in / 60)} minutes.</p>
    </div>}
    {message && <p role="status">{message}</p>}
  </div>;
}
