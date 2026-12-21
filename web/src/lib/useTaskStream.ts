import { useEffect, useState } from "react";
import { API, Task, getActor, getApiToken } from "../api";

export type TaskSnapshot = { task: Task; label?: string; detail?: string; answer?: string; streaming?: boolean };

export function useTaskStream(taskId: string, enabled: boolean) {
  const [snapshot, setSnapshot] = useState<TaskSnapshot | null>(null);
  const [connected, setConnected] = useState(false);
  useEffect(() => {
    setSnapshot(null);
    setConnected(false);
    if (!taskId || !enabled) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function connect() {
      try {
        const headers: Record<string, string> = { "X-Actor": getActor(), Accept: "text/event-stream" };
        if (getApiToken()) headers["X-API-Key"] = getApiToken();
        const response = await fetch(`${API}/v1/tasks/${taskId}/events`, { headers, signal: controller.signal });
        if (!response.ok || !response.body) throw new Error("Stream unavailable");
        setConnected(true);
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let terminal = false;
        try {
          while (!controller.signal.aborted) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
            let end: number;
            while ((end = buffer.indexOf("\n\n")) >= 0) {
              const event = buffer.slice(0, end);
              buffer = buffer.slice(end + 2);
              const data = event.split("\n").filter((line) => line.startsWith("data:")).map((line) => line.slice(5).trimStart()).join("\n");
              if (!data) continue;
              const next: TaskSnapshot = JSON.parse(data);
              if (controller.signal.aborted) return;
              setSnapshot(next);
              terminal = ["completed", "failed", "rejected"].includes(next.task.status);
            }
            if (terminal) return;
          }
        } finally { await reader.cancel(); }
      } catch { /* Keep normal task polling as a fallback; reconnect with a full snapshot. */ }
      if (!controller.signal.aborted) {
        setConnected(false);
        timer = setTimeout(connect, 2000);
      }
    }
    connect();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [taskId, enabled]);
  return { snapshot: snapshot?.task.id === taskId ? snapshot : null, connected };
}
