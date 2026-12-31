/** Loads one video into the editor and saves every change to it. */
import { useCallback, useEffect, useRef, useState } from "react";
import { API, api, apiForm, CastMember, errorText, EditLine, Reel, ScriptLine, StudioAsset, StudioEdit, StudioLayouts, StudioStyle, StudioTimeline } from "../../api";
import { WORKING } from "../../lib/videos";
import { artOf } from "../../components/cast/cast";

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
  const pending = useRef<{ id: string; edit: StudioEdit; style?: string; place?: string } | null>(null); // changed here, not saved yet
  const [unsaved, setUnsaved] = useState<"" | "waiting" | "failed">("");
  const dirty = useRef(false);
  const bases = useRef<Record<string, { at: string; edit: string }>>({}); // for each video, the saved version the edit here started from
  const round = useRef(0); // goes up when another window's version is taken over, so older saves still waiting are dropped
  const from = (r: Reel) => { bases.current[r.id] = { at: r.updated_at, edit: JSON.stringify(r.edit) }; };
  const timer = useRef<number>();
  const queue = useRef<Promise<unknown>>(Promise.resolve()); // saves go out one at a time, in order

  // undo: whole edits, newest last. They only fit the recording they were made on.
  type Step = { edit: StudioEdit; style: string; place?: string };
  const past = useRef<Step[]>([]);
  const future = useRef<Step[]>([]);
  const typed = useRef(0); // when the last typed or dragged change was, so a word typed is one step
  const [steps, setSteps] = useState([0, 0]);
  const count = () => setSteps([past.current.length, future.current.length]);
  const recording = edit ? edit.words.map((w) => `${w.start}-${w.end}`).join() : "";
  useEffect(() => { past.current = []; future.current = []; count(); }, [reelId, recording]);
  function remember(coalesce = false) {
    if (!edit || !reel) return;
    const now = Date.now();
    if (!coalesce || now - typed.current > 900) past.current = [...past.current, { edit, style: reel.style, place: reel.place }].slice(-100);
    typed.current = coalesce ? now : 0;
    future.current = [];
    count();
  }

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
      if (!keepDraft || !dirty.current) { from(r); setEdit(r.edit ? structuredClone(r.edit) : null); }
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
    from(r);
    setReel(r);
    setEdit(r.edit ? structuredClone(r.edit) : null);
    setError("");
    if (r.edit?.words?.length) loadTimeline(r.id);
    setPreviewKey((k) => k + 1);
  }, [loadTimeline]);

  const save = useCallback((id: string, next: StudioEdit, style = "", place = "") => {
    setSaving((n) => n + 1);
    const mine = round.current;
    const job = queue.current.then(async () => {
      if (mine !== round.current) { setSaving((n) => n - 1); throw new NotSaved(); }
      const started = bases.current[id] || { at: "", edit: "" };
      const put = () => api<Reel>(`/v1/studio/reels/${id}/edit`, { method: "PUT", body: JSON.stringify({ edit: next, style, place, base: started.at }) });
      try {
        let r: Reel;
        try {
          r = await put();
        } catch (e: any) {
          if (e?.status !== 412) throw e;
          const now = await api<Reel>(`/v1/studio/reels/${id}`);
          const saved = JSON.stringify(now.edit);
          if (saved !== started.edit && saved !== JSON.stringify(next)) {
            round.current += 1;
            pending.current = null;
            dirty.current = false;
            setUnsaved("");
            accept(now);
            if (current.current === id) setError("This video was changed in another window, so your last change here was not saved. This is the newest version.");
            throw new NotSaved();
          }
          started.at = now.updated_at; // only its name or status changed
          r = await put();
        }
        from(r);
        if (current.current !== id) return;
        setReel(r);
        setError("");
        if (!pending.current) { dirty.current = false; setUnsaved(""); }
        await loadTimeline(id);
        setPreviewKey((k) => k + 1);
      } catch (e) {
        if (current.current !== id) return;
        if (e instanceof NotSaved) throw e;
        if (!pending.current) pending.current = { id, edit: next, style, place }; // keep it: Retry, or the next save, sends it
        setUnsaved("failed");
        setError(`Your last change is not saved yet: ${errorText(e)}`);
        throw new NotSaved();
      } finally {
        setSaving((n) => n - 1);
      }
    });
    queue.current = job.catch(() => undefined);
    return job;
  }, [loadTimeline, accept]);

  /** Send what is waiting to be saved, and wait for it. Throws NotSaved when it could not be. */
  const flush = useCallback(async () => {
    window.clearTimeout(timer.current);
    const p = pending.current;
    pending.current = null;
    if (p) await save(p.id, p.edit, p.style, p.place);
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
      const body = JSON.stringify({ edit: p.edit, style: p.style || "", place: p.place || "", base: bases.current[p.id]?.at || "" });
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

  useEffect(() => {
    // back from another window: show what was changed there
    async function onReturn() {
      if (document.visibilityState !== "visible" || !reelId || dirty.current || active) return;
      const r = await api<Reel>(`/v1/studio/reels/${reelId}`).catch(() => null);
      if (r && !dirty.current && current.current === r.id && JSON.stringify(r.edit) !== bases.current[r.id]?.edit) accept(r);
    }
    window.addEventListener("focus", onReturn);
    document.addEventListener("visibilitychange", onReturn);
    return () => { window.removeEventListener("focus", onReturn); document.removeEventListener("visibilitychange", onReturn); };
  }, [reelId, active, accept]);

  const retry = () => { flush().catch(() => undefined); };

  function change(mut: (e: StudioEdit) => void, { now = false } = {}) {
    if (!edit || !reel) return;
    const next = structuredClone(edit);
    mut(next);
    remember(!now);
    setEdit(next);
    dirty.current = true;
    pending.current = { id: reel.id, edit: next };
    setUnsaved("waiting");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(retry, now ? 0 : 700);
  }

  /** Go one step back or forward, style included. */
  function travel(from: typeof past, to: typeof past) {
    const step = from.current[from.current.length - 1];
    if (!step || !edit || !reel || busy || active) return;
    from.current = from.current.slice(0, -1);
    to.current = [...to.current, { edit, style: reel.style, place: reel.place }];
    typed.current = 0;
    count();
    setEdit(step.edit);
    const moved = step.style !== reel.style || step.place !== reel.place;
    setReel({ ...reel, style: step.style, place: step.place });
    dirty.current = true;
    pending.current = { id: reel.id, edit: step.edit, style: moved ? step.style : "", place: moved ? step.place : "" };
    setUnsaved("waiting");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(retry, 0);
    if (place) recordVoices(); // the characters are filmed again if this step showed them another way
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
    if (path === "/edit/redirect" || path === "/music") remember();
    accept(r);
    return r;
  });

  const latest = useRef(post);
  latest.current = post;

  const ask = (note: string) => run(async (id) => {
    const res = await api<{ reel: Reel; summary: string }>(`/v1/studio/reels/${id}/edit/ask`, { method: "POST", body: JSON.stringify({ note }) });
    remember();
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

  const applyStyle = async (style: string, at = "") => {
    if (!edit || !reel) return;
    window.clearTimeout(timer.current);
    pending.current = null;
    setBusy(true);
    try {
      await save(reel.id, edit, style, at);
      const r = await api<Reel>(`/v1/studio/reels/${reel.id}/edit/redirect?style_too=true`, { method: "POST" });
      remember();
      accept(r); // a style is how the video is cut, not only its colours; the words you cut stay cut
    } catch (e) {
      if (!(e instanceof NotSaved)) setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const saveScript = (lines: ScriptLine[]) => run(async (id) => accept(await api<Reel>(`/v1/studio/reels/${id}/script`, { method: "PUT", body: JSON.stringify({ lines, base: bases.current[id]?.at || "" }) })));
  const recordVoices = () => window.setTimeout(() => { latest.current("/voices"); }, 0); // after the change that needs it is on its way
  const saveCast = (cast: CastMember[]) => run(async (id) => accept(await api<Reel>(`/v1/studio/reels/${id}/cast`, { method: "PUT", body: JSON.stringify({ cast }) })));

  const readWith = (engine: "elevenlabs" | "say") => run(async (id) => accept(await api<Reel>(`/v1/studio/reels/${id}/voices`, { method: "PUT", body: JSON.stringify({ engine }) })));

  const rename = (name: string) => run(async (id) => {
    const r = await api<Reel>(`/v1/studio/reels/${id}`, { method: "PATCH", body: JSON.stringify({ name }) });
    if (current.current === id) setReel(r);
    setProjects((all) => all && all.map((p) => (p.id === id ? r : p)));
  });

  const recipe = styles.find((s) => s.id === reel?.style)?.recipe;
  const kind = recipe?.kind || "classic";
  const ownFace = reel?.mode === "talking_head";
  /** Where this video's characters are: the scene itself, or where an editing style films them. */
  const place = styles.find((s) => s.id === (kind === "world" ? reel?.style : kind === "look" && !ownFace ? reel?.place : ""));

  return {
    projects, loadProjects, reel, edit, timeline, meta, styles, base, previewKey, saving: saving > 0 || unsaved === "waiting", unsaved: unsaved === "failed", retry, forgetMissing: () => setMissing(""), busy, missing, error, setError,
    active, change, changeLine, applyStyle, saveCast, saveScript, recordVoices, undo: () => travel(past, future), redo: () => travel(future, past), canUndo: steps[0] > 0, canRedo: steps[1] > 0,
    /** Elio reads the words aloud, so they can be rewritten. */
    spoken: ["faceless", "broll"].includes(reel?.mode || "") && ["say", "elevenlabs"].includes(reel?.voice || ""),
    readWith, post, ask, upload, removeAsset, rename, flush,
    broll: (reel?.assets || []).filter((a) => a.role === "broll"),
    hasFace: ownFace || (kind === "look" && !!place),
    ownFace,
    place,
    /** The cast this video plays with, when its characters can be picked. */
    art: artOf(place?.recipe?.section),
    kind,
  };
}

export type Editor = ReturnType<typeof useEditor>;
export type LoadedEditor = Editor & { reel: Reel; edit: StudioEdit };
