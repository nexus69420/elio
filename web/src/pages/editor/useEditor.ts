/** Loads one video into the editor and saves every change to it. */
import { useCallback, useEffect, useRef, useState } from "react";
import { API, api, apiForm, errorText, EditLine, Reel, StudioAsset, StudioEdit, StudioLayouts, StudioStyle, StudioTimeline } from "../../api";
import { WORKING } from "../../lib/videos";

/** The change stays in the editor; the reason is already on screen. */
class NotSaved extends Error {}

export function useEditor(reelId: string) {
  const [projects, setProjects] = useState<Reel[] | null>(null);
  const [reel, setReel] = useState<Reel | null>(null);
  const [edit, setEdit] = useState<StudioEdit | null>(null);
  const [timeline, setTimeline] = useState<StudioTimeline | null>(null);
  const [meta, setMeta] = useState<StudioLayouts | null>(null);
  const [styles, setStyles] = useState<StudioStyle[]>([]);
  const [base, setBase] = useState("");
  const [previewKey, setPreviewKey] = useState(0);
  const [saving, setSaving] = useState(0);
  const [busy, setBusy] = useState(false);
  const [missing, setMissing] = useState(""); // id of a video that is not there
  const [error, setError] = useState("");

  const current = useRef(reelId);
  current.current = reelId;
  const pending = useRef<{ id: string; edit: StudioEdit; style?: string } | null>(null); // changed here, not saved yet
  const [unsaved, setUnsaved] = useState<"" | "waiting" | "failed">("");
  const dirty = useRef(false);
  const timer = useRef<number>();
  const queue = useRef<Promise<unknown>>(Promise.resolve()); // saves go out one at a time, in order

  const loadProjects = useCallback(async () => {
    try {
      const list = await api<Reel[]>("/v1/studio/reels?limit=100");
      setProjects(list.filter((r) => r.edit));
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  useEffect(() => {
    loadProjects();
    api<StudioLayouts>("/v1/studio/layouts").then(setMeta).catch(() => undefined);
    api<StudioStyle[]>("/v1/studio/styles").then(setStyles).catch(() => undefined);
  }, [loadProjects]);

  const loadTimeline = useCallback(async (id: string) => {
    const t = await api<StudioTimeline>(`/v1/studio/reels/${id}/timeline`).catch(() => null);
    if (current.current === id) setTimeline(t);
  }, []);

  const loadReel = useCallback(async (id: string, keepDraft = false) => {
    try {
      const r = await api<Reel>(`/v1/studio/reels/${id}`);
      if (current.current !== id) return;
      setReel(r);
      if (!keepDraft || !dirty.current) setEdit(r.edit ? structuredClone(r.edit) : null);
      if (r.edit?.words?.length) loadTimeline(id);
    } catch (e: any) {
      if (current.current !== id) return;
      if (e?.status === 404) setMissing(id);
      else setError(errorText(e));
    }
  }, [loadTimeline]);

  /** Take over a video the server just returned. */
  const accept = useCallback((r: Reel) => {
    if (current.current !== r.id) return;
    setReel(r);
    setEdit(r.edit ? structuredClone(r.edit) : null);
    setError("");
    if (r.edit?.words?.length) loadTimeline(r.id);
    setPreviewKey((k) => k + 1);
  }, [loadTimeline]);

  const save = useCallback((id: string, next: StudioEdit, style = "") => {
    setSaving((n) => n + 1);
    const job = queue.current.then(async () => {
      try {
        const r = await api<Reel>(`/v1/studio/reels/${id}/edit`, { method: "PUT", body: JSON.stringify({ edit: next, style }) });
        if (current.current !== id) return;
        setReel(r);
        setError("");
        if (!pending.current) { dirty.current = false; setUnsaved(""); }
        await loadTimeline(id);
        setPreviewKey((k) => k + 1);
      } catch (e) {
        if (current.current !== id) return;
        if (!pending.current) pending.current = { id, edit: next, style }; // keep it: Retry, or the next save, sends it
        setUnsaved("failed");
        setError(`Your last change is not saved yet: ${errorText(e)}`);
        throw new NotSaved();
      } finally {
        setSaving((n) => n - 1);
      }
    });
    queue.current = job.catch(() => undefined);
    return job;
  }, [loadTimeline]);

  /** Send what is waiting to be saved, and wait for it. Throws NotSaved when it could not be. */
  const flush = useCallback(async () => {
    window.clearTimeout(timer.current);
    const p = pending.current;
    pending.current = null;
    if (p) await save(p.id, p.edit, p.style);
    else await queue.current;
  }, [save]);

  useEffect(() => {
    setReel(null);
    setEdit(null);
    setTimeline(null);
    setBase("");
    setError("");
    setUnsaved("");
    dirty.current = false;
    if (!reelId) return;
    loadReel(reelId);
    api<{ base: string }>(`/v1/studio/reels/${reelId}/media`)
      .then((m) => { if (current.current === reelId) setBase(`${API}${m.base}`); })
      .catch(() => undefined);
    return () => { flush().catch(() => undefined); }; // leaving this video: keep the change made a moment ago
  }, [reelId, loadReel, flush]);

  useEffect(() => {
    // closing or reloading the page a moment after a change: send it on the way out
    function onLeave(e: BeforeUnloadEvent) {
      const p = pending.current;
      if (!p) return;
      const body = JSON.stringify({ edit: p.edit, style: p.style || "" });
      if (unsaved === "failed" || body.length > 60_000) { e.preventDefault(); return; } // browsers cap these requests at 64 KB
      api(`/v1/studio/reels/${p.id}/edit`, { method: "PUT", body, keepalive: true }).catch(() => undefined);
    }
    window.addEventListener("beforeunload", onLeave);
    return () => window.removeEventListener("beforeunload", onLeave);
  }, [unsaved]);

  const active = !!reel && WORKING.includes(reel.status);
  useEffect(() => {
    if (!active || !reelId) return;
    const t = window.setInterval(async () => {
      const before = reel?.status;
      await loadReel(reelId, true);
      if (before === "ingesting") setPreviewKey((k) => k + 1);
    }, 2500);
    return () => window.clearInterval(t);
  }, [active, reelId, loadReel, reel?.status]);

  const retry = () => { flush().catch(() => undefined); };

  function change(mut: (e: StudioEdit) => void, { now = false } = {}) {
    if (!edit || !reel) return;
    const next = structuredClone(edit);
    mut(next);
    setEdit(next);
    dirty.current = true;
    pending.current = { id: reel.id, edit: next };
    setUnsaved("waiting");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(retry, now ? 0 : 700);
  }

  function changeLine(id: string, mut: (l: EditLine) => void, opts = {}) {
    change((e) => {
      const l = e.lines.find((x) => x.id === id);
      if (l) mut(l);
    }, opts);
  }

  /** Run a server action after anything unsaved has been sent. */
  async function run<T>(fn: (id: string) => Promise<T>): Promise<T | undefined> {
    if (!reel) return;
    setBusy(true);
    try {
      await flush();
      return await fn(reel.id);
    } catch (e) {
      if (current.current === reel.id && !(e instanceof NotSaved)) setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  const post = (path: string, body?: unknown) => run(async (id) => {
    const r = await api<Reel>(`/v1/studio/reels/${id}${path}`, { method: "POST", body: body ? JSON.stringify(body) : undefined });
    accept(r);
    return r;
  });

  const ask = (note: string) => run(async (id) => {
    const res = await api<{ reel: Reel; summary: string }>(`/v1/studio/reels/${id}/edit/ask`, { method: "POST", body: JSON.stringify({ note }) });
    accept(res.reel);
    return res.summary;
  });

  const upload = (role: "broll" | "music", files: FileList | null) => files?.length ? run(async (id) => {
    const form = new FormData();
    form.append("role", role);
    Array.from(files).forEach((f) => form.append("files", f));
    accept(await apiForm<Reel>(`/v1/studio/reels/${id}/assets`, form));
  }) : undefined;

  const removeAsset = (a: StudioAsset) => run(async (id) => accept(await api<Reel>(`/v1/studio/reels/${id}/assets/${a.id}`, { method: "DELETE" })));

  const applyStyle = async (style: string) => {
    if (!edit || !reel) return;
    window.clearTimeout(timer.current);
    pending.current = null;
    setBusy(true);
    try {
      await save(reel.id, edit, style);
      const r = await api<Reel>(`/v1/studio/reels/${reel.id}/edit/redirect?style_too=true`, { method: "POST" });
      accept(r); // a style is how the video is cut, not only its colours; the words you cut stay cut
    } catch (e) {
      if (!(e instanceof NotSaved)) setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const rename = (name: string) => run(async (id) => {
    const r = await api<Reel>(`/v1/studio/reels/${id}`, { method: "PATCH", body: JSON.stringify({ name }) });
    if (current.current === id) setReel(r);
    setProjects((all) => all && all.map((p) => (p.id === id ? r : p)));
  });

  return {
    projects, loadProjects, reel, edit, timeline, meta, styles, base, previewKey, saving: saving > 0 || unsaved === "waiting", unsaved: unsaved === "failed", retry, forgetMissing: () => setMissing(""), busy, missing, error, setError,
    active, change, changeLine, applyStyle, post, ask, upload, removeAsset, rename, flush,
    broll: (reel?.assets || []).filter((a) => a.role === "broll"),
    hasFace: reel?.mode === "talking_head",
    kind: styles.find((s) => s.id === reel?.style)?.recipe?.kind || "classic",
  };
}

export type Editor = ReturnType<typeof useEditor>;
export type LoadedEditor = Editor & { reel: Reel; edit: StudioEdit };
