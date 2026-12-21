import { useWorkspace } from "../workspace/WorkspaceContext";

export function ConnectionNotice() {
  const { connectionIssue, refresh, refreshing, setPage } = useWorkspace();
  if (!connectionIssue) return null;
  return <div className="connection-notice" role="status" aria-live="polite">
    <span>{connectionIssue}</span>
    <button type="button" disabled={refreshing} onClick={refresh}>{refreshing ? "Connecting…" : "Retry connection"}</button>
    {connectionIssue.includes("API token") && <button type="button" onClick={() => setPage("settings")}>Settings</button>}
  </div>;
}
