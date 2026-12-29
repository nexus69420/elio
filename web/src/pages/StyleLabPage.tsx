import { Check, FlaskConical, Loader2, RefreshCw, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { API, api, apiForm, errorText, LabEvidence, LabFootage, LabStyle, LabTry, StudioLayouts } from "../api";
import { useWorkspace } from "../workspace/WorkspaceContext";

const BUSY = new Set(["scanning", "reading", "trying"]);
const STEPS = [
  { id: "scan", label: "Scan" },
  { id: "read", label: "Read" },
  { id: "try", label: "Try" },
  { id: "match", label: "Match" },
  { id: "save", label: "Save" },
];
const SOURCE_LABEL: Record<string, string> = {
  measured: "Measured",
  estimated: "Estimated",
  seen: "Seen in frames",
  guessed: "Guessed",
};
const TRIGGER_LABEL: Record<string, string> = {
  line_start: "each line",
  line_end: "the end of a line",
  first_line: "the first line",
  last_line: "the last line",
  layout_change: "a layout change",
  card: "a card",
  list: "a spoken list",
  punch: "the punchline",
  number: "a line with numbers",
  "word:emphasis": "the key word",
  "word:number": "a spoken number",
  "word:keyword": "a keyword",
  "word:longest": "the longest word",
  beat: "the beat",
};

function stepState(lab: LabStyle, step: string): "done" | "on" | "todo" {
  const s = lab.status;
  const order = ["scan", "read", "try", "match", "save"];
  const at =
    s === "scanning" ? 0 : s === "reading" ? 1 : s === "drafted" ? 2 : s === "trying" ? 2 : s === "ready" ? 4 : s === "saved" ? 5 : 0;
  const i = order.indexOf(step);
  if (s === "failed") return i === 0 ? "on" : "todo";
  if (i < at) return "done";
  if (i === at && BUSY.has(s)) return "on";
  if (i === at) return "on";
  return "todo";
}

function pct(v?: number) {
  return v === undefined ? "–" : `${Math.round(v * 100)}%`;
}

function secs(v?: number) {
  return v === undefined ? "–" : `${v.toFixed(v < 10 ? 2 : 1)}s`;
}

function fmt(part: { unit: string }, v: number) {
  if (part.unit === "%") return `${Math.round(v * 100)}%`;
  if (part.unit === "s") return `${v.toFixed(2)}s`;
  return v.toFixed(1);
}

export function StyleLabPage() {
  const { setPage } = useWorkspace();
  const [labs, setLabs] = useState<LabStyle[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [footage, setFootage] = useState<LabFootage[]>([]);
  const [layouts, setLayouts] = useState<StudioLayouts | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [rights, setRights] = useState(false);
  const [newName, setNewName] = useState("");
  const [tryOn, setTryOn] = useState("sample");
  const [yaml, setYaml] = useState("");
  const [yamlOpen, setYamlOpen] = useState(false);
  const [yamlMsg, setYamlMsg] = useState("");
  const [saveName, setSaveName] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const selected = labs.find((l) => l.id === selectedId) || null;

  const load = useCallback(async () => {
    try {
      const list = await api<LabStyle[]>("/v1/studio/lab");
      setLabs(list);
      setSelectedId((cur) => (cur && list.some((l) => l.id === cur) ? cur : list[0]?.id || ""));
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  useEffect(() => {
    load();
    api<LabFootage[]>("/v1/studio/lab/footage").then(setFootage).catch(() => setFootage([]));
    api<StudioLayouts>("/v1/studio/layouts").then(setLayouts).catch(() => setLayouts(null));
  }, [load]);

  // poll while any style is being scanned, read or tried
  const anyBusy = labs.some((l) => BUSY.has(l.status));
  useEffect(() => {
    if (!anyBusy) return;
    const t = window.setInterval(load, 2500);
    return () => window.clearInterval(t);
  }, [anyBusy, load]);

  useEffect(() => {
    setYaml(selected?.recipe || "");
    setYamlMsg("");
    setSaveName(selected?.name || "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id, selected?.recipe]);

  const layoutName = useMemo(() => {
    const names: Record<string, string> = {};
    for (const l of layouts?.layouts || []) names[l.id] = l.name;
    for (const h of layouts?.hits || []) names[h.id] = h.name;
    return (id: string) => names[id] || id;
  }, [layouts]);

  async function learn() {
    if (!file) return setError("Choose a reel to learn from.");
    if (!rights) return setError("Confirm you made this reel or have the right to use it.");
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("rights", "true");
      form.append("name", newName);
      const lab = await apiForm<LabStyle>("/v1/studio/lab", form);
      setFile(null);
      setNewName("");
      setRights(false);
      if (fileRef.current) fileRef.current.value = "";
      await load();
      setSelectedId(lab.id);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function act(path: string, body?: any, method = "POST") {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/v1/studio/lab/${selected.id}${path}`, { method, body: body ? JSON.stringify(body) : undefined });
      await load();
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function saveYaml() {
    if (!selected) return;
    setBusy(true);
    try {
      await api(`/v1/studio/lab/${selected.id}/recipe`, { method: "PUT", body: JSON.stringify({ recipe: yaml }) });
      setYamlMsg("Saved. Try it again to see the change.");
      await load();
    } catch (e) {
      setYamlMsg(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!selected || !window.confirm(`Delete "${selected.name}"? Its contact sheet and recipe go too.`)) return;
    await act("", undefined, "DELETE");
    setSelectedId("");
  }

  const latest: LabTry | undefined = selected?.tries[selected.tries.length - 1];
  const info = selected?.info || null;
  const media = selected ? `${API}/studio-media/lab/${selected.id}/${selected.media_token}/` : "";

  return (
    <div className="lab">
      <div className="topbar">
        <div>
          <h3>
            <FlaskConical size={18} /> Style Lab
          </h3>
          <p>
            Teach Elio a style from a reel you like. It learns the editing (pace, shot order, moves), never the
            content, then proves it by rendering your footage the same way.
          </p>
        </div>
        <div className="actions">
          <button className="btn btn-secondary" type="button" onClick={load}>
            <RefreshCw size={15} /> Refresh
          </button>
        </div>
      </div>
      {error && <div className="alert">{error}</div>}

      <div className="lab-grid">
        <aside className="lab-side">
          <div className="panel lab-new">
            <h4>Learn a new style</h4>
            <label className="lab-drop">
              <Upload size={18} />
              <span>{file ? file.name : "Choose a reel (MP4, MOV)"}</span>
              <input
                ref={fileRef}
                type="file"
                accept="video/*"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
            </label>
            <input
              className="input"
              placeholder="Name (optional)"
              value={newName}
              maxLength={60}
              onChange={(e) => setNewName(e.target.value)}
            />
            <label className="lab-rights">
              <input type="checkbox" checked={rights} onChange={(e) => setRights(e.target.checked)} />
              <span>
                I made this reel or have the right to use it. Elio keeps only measurements and a private contact
                sheet; the video is deleted after the scan.
              </span>
            </label>
            <button className="btn btn-primary" type="button" disabled={busy || !file || !rights} onClick={learn}>
              {busy ? <Loader2 size={15} className="spin" /> : <FlaskConical size={15} />} Learn this style
            </button>
          </div>

          <div className="lab-list">
            {labs.map((l) => (
              <button
                key={l.id}
                type="button"
                className={`lab-item ${l.id === selectedId ? "on" : ""}`}
                onClick={() => setSelectedId(l.id)}
              >
                <span className="lab-item-name">{l.name}</span>
                <span className={`lab-chip lab-${l.status}`}>
                  {BUSY.has(l.status) && <Loader2 size={11} className="spin" />}
                  {l.status === "saved" ? "My style" : l.status}
                </span>
                <span className="lab-item-meta">
                  {l.info ? `${l.info.pace.label} · ${l.info.section_name}` : l.stage_detail || "…"}
                  {l.tries.length > 0 && ` · ${l.tries[l.tries.length - 1].match.score}% match`}
                </span>
              </button>
            ))}
            {!labs.length && <p className="muted">No styles yet. Upload a reel to start.</p>}
          </div>
        </aside>

        {selected ? (
          <section className="lab-main">
            <div className="lab-head">
              <div>
                <h2>{selected.name}</h2>
                <p className="muted">
                  {BUSY.has(selected.status) && <Loader2 size={13} className="spin" />} {selected.stage_detail}
                  {selected.reader && !BUSY.has(selected.status) &&
                    ` · drafted by ${selected.reader === "model" ? "a vision model" : "rules (no AI model set)"}`}
                </p>
              </div>
              <button className="btn btn-secondary" type="button" disabled={busy || BUSY.has(selected.status)} onClick={remove}>
                <Trash2 size={15} /> Delete
              </button>
            </div>
            {selected.error && <div className="alert">{selected.error}</div>}

            <ol className="lab-steps">
              {STEPS.map((s, i) => {
                const st = stepState(selected, s.id);
                return (
                  <li key={s.id} className={`lab-step ${st}`}>
                    <span className="lab-step-dot">{st === "done" ? <Check size={12} /> : i + 1}</span>
                    {s.label}
                  </li>
                );
              })}
            </ol>

            {selected.scan.typical_shot !== undefined && (
              <div className="panel">
                <h4>What Elio measured</h4>
                <div className="lab-stats">
                  <Stat label="Typical shot" value={secs(selected.scan.typical_shot)} />
                  <Stat label="Cuts per 10 s" value={String(selected.scan.cuts_per_10s ?? "–")} />
                  <Stat label="Longest shot" value={secs(selected.scan.longest_shot)} />
                  <Stat label="Still frames" value={pct(selected.scan.still_share)} />
                  <Stat label="Motion" value={String(selected.scan.motion ?? "–")} />
                  <Stat
                    label="Speaking rate"
                    value={
                      selected.reference.speech?.has_voice
                        ? `${selected.reference.speech.words_per_sec} words/s`
                        : selected.status === "scanning" ? "…" : "no voice"
                    }
                  />
                  <Stat label="Brightness" value={pct(selected.look.brightness)} />
                  <Stat label="Captions sit" value={selected.look.caption_band || "–"} cap />
                </div>
                {!!selected.look.palette?.length && (
                  <div className="lab-palette">
                    {selected.look.palette.map((c) => (
                      <span key={c} title={c} style={{ background: c }} />
                    ))}
                    <span className="muted">colours, from {selected.scan.seconds}s of video</span>
                  </div>
                )}
              </div>
            )}

            {selected.sheet && (
              <div className="panel">
                <h4>
                  Contact sheet <span className="muted">· a frame after every cut and at each big move</span>
                </h4>
                <a href={`${media}${selected.sheet}`} target="_blank" rel="noreferrer">
                  <img className="lab-sheet" src={`${media}${selected.sheet}`} alt="Contact sheet of the reference" />
                </a>
              </div>
            )}

            {info && (
              <div className="panel">
                <h4>The draft recipe</h4>
                <blockquote className="lab-rule">{info.rule}</blockquote>
                <div className="lab-facts">
                  <span>
                    <b>Kind</b> {info.section_name}
                  </span>
                  <span>
                    <b>Pace</b> {info.pace.label}, a change every {info.pace.shot[0]}–{info.pace.shot[1]}s
                  </span>
                  <span>
                    <b>Lines</b> up to {info.pace_full.line_words} words
                  </span>
                  <span>
                    <b>Captions</b> {info.captions.preset}, {info.captions.words} words
                  </span>
                  <span>
                    <b>Grade</b> {info.grade}
                  </span>
                  <span>
                    <b>Look</b> {info.skin} (swap for your brand)
                  </span>
                </div>
                <div className="lab-order">
                  <b>Shot order with you on camera</b>
                  <div>
                    {[info.shots.opener, ...info.shots.cycle].map((l, i) => (
                      <span key={i} className="ed-chip">
                        {layoutName(l)}
                      </span>
                    ))}
                  </div>
                  <b>Without a speaker</b>
                  <div>
                    {[info.shots.no_face_opener, ...info.shots.no_face_cycle].map((l, i) => (
                      <span key={i} className="ed-chip">
                        {layoutName(l)}
                      </span>
                    ))}
                  </div>
                </div>
                <ul className="lab-moves">
                  {info.moves.map((m, i) => (
                    <li key={i}>
                      On <b>{TRIGGER_LABEL[m.when] || m.when}</b>: {moveLabel(m.do, layoutName)}
                      {m.note && <span className="muted"> · {m.note}</span>}
                    </li>
                  ))}
                </ul>
                {!!selected.evidence.length && (
                  <details className="lab-evidence" open>
                    <summary>How each part was decided</summary>
                    <table>
                      <tbody>
                        {selected.evidence.map((e, i) => (
                          <EvidenceRow key={i} e={e} />
                        ))}
                      </tbody>
                    </table>
                  </details>
                )}
                <details className="lab-yaml" open={yamlOpen} onToggle={(e) => setYamlOpen((e.target as HTMLDetailsElement).open)}>
                  <summary>Edit the recipe by hand</summary>
                  <textarea spellCheck={false} value={yaml} onChange={(e) => setYaml(e.target.value)} />
                  <div className="lab-row">
                    <button className="btn btn-secondary" type="button" disabled={busy || BUSY.has(selected.status)} onClick={saveYaml}>
                      Save recipe
                    </button>
                    {yamlMsg && <span className={yamlMsg.startsWith("Saved") ? "settings-ok" : "lab-err"}>{yamlMsg}</span>}
                  </div>
                </details>
              </div>
            )}

            {info && (
              <div className="panel">
                <h4>Try it on footage</h4>
                <p className="muted">
                  Elio edits the footage with this recipe, renders it, scans the render and compares it with the
                  reference. If the pace is off it revises the recipe once and tries again.
                </p>
                <div className="lab-row">
                  <select className="input" value={tryOn} onChange={(e) => setTryOn(e.target.value)}>
                    {footage.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.id === "sample" ? f.title : `${f.title} (${f.mode.replace("_", " ")}${f.seconds ? `, ${f.seconds}s` : ""})`}
                      </option>
                    ))}
                  </select>
                  <button
                    className="btn btn-primary"
                    type="button"
                    disabled={busy || BUSY.has(selected.status)}
                    onClick={() => act("/try", { footage: tryOn })}
                  >
                    {selected.status === "trying" ? <Loader2 size={15} className="spin" /> : null}
                    {selected.status === "trying" ? selected.stage_detail : selected.tries.length ? "Try again" : "Try it"}
                  </button>
                </div>
              </div>
            )}

            {latest && <TryResult key={`${latest.reel_id}-${latest.n}`} t={latest} earlier={selected.tries.slice(0, -1)} />}

            {info && (
              <div className="panel lab-save">
                {selected.status === "saved" ? (
                  <>
                    <p>
                      <Check size={15} /> In <b>My styles</b>. It shows first in the style picker on Home and in the
                      editor.
                    </p>
                    <button className="btn btn-primary" type="button" onClick={() => setPage("home")}>
                      Make a video with it
                    </button>
                  </>
                ) : (
                  <>
                    <input
                      className="input"
                      value={saveName}
                      maxLength={60}
                      onChange={(e) => setSaveName(e.target.value)}
                      placeholder="Style name"
                    />
                    <button
                      className="btn btn-primary"
                      type="button"
                      disabled={busy || BUSY.has(selected.status)}
                      onClick={() => act("/save", { name: saveName })}
                    >
                      Save to My styles
                    </button>
                    {!selected.tries.length && <span className="muted">Tip: try it first to check the match.</span>}
                  </>
                )}
              </div>
            )}
          </section>
        ) : (
          <section className="lab-main lab-empty">
            <FlaskConical size={36} />
            <p>Upload a reel on the left. Elio measures its editing, drafts a recipe and renders a test.</p>
          </section>
        )}
      </div>
    </div>
  );
}

function moveLabel(action: string, name: (id: string) => string) {
  const [kind, what] = action.split(".");
  if (kind === "block") return name(what);
  if (kind === "layout") return `switch to ${name(what)}`;
  if (kind === "camera") return `camera ${what}`;
  if (kind === "card") return `card ${what}s in`;
  if (kind === "caption") return `caption ${what}`;
  if (kind === "sfx") return `${what} sound`;
  return action;
}

function Stat({ label, value, cap }: { label: string; value: string; cap?: boolean }) {
  return (
    <div className="lab-stat">
      <span>{label}</span>
      <b className={cap ? "cap" : undefined}>{value}</b>
    </div>
  );
}

function EvidenceRow({ e }: { e: LabEvidence }) {
  return (
    <tr>
      <td>{e.field}</td>
      <td>{e.value === "" || e.value === undefined ? "" : String(e.value)}</td>
      <td>
        <span className={`lab-src lab-src-${e.source}`}>{SOURCE_LABEL[e.source] || e.source}</span>
      </td>
      <td className="muted">{e.why}</td>
    </tr>
  );
}

function TryResult({ t, earlier }: { t: LabTry; earlier: LabTry[] }) {
  const m = t.match;
  const video = `${API}/studio-media/${t.reel_id}/${t.media_token}/${t.video}`;
  const groups: Record<string, string> = { pace: "Editing pace", footage: "Depends on the footage", look: "Look" };
  return (
    <div className="panel lab-result">
      <div className="lab-result-head">
        <div className={`lab-score ${m.score >= 80 ? "good" : m.score >= 65 ? "ok" : "low"}`}>
          <b>{m.score}%</b>
          <span>match</span>
        </div>
        <div>
          <p className={m.within_pace ? "settings-ok" : "lab-err"}>
            {m.within_pace ? "Within" : "Outside"} the style's pace range: shots scan at {m.shot.toFixed(2)}s, the
            style wants {m.pace[0]}–{m.pace[1]}s.
          </p>
          <p className="muted">
            Try {t.n} on {t.footage === "sample" ? "the Elio sample" : "your video"} · pace match {m.pace_score}%
          </p>
          {!!t.revision.length && (
            <p className="lab-rev">
              Revised automatically: {t.revision.join("; ")}.
            </p>
          )}
        </div>
      </div>
      <div className="lab-result-body">
        <video src={video} controls playsInline preload="metadata" />
        <div className="lab-metrics">
          {(["pace", "footage", "look"] as const).map((g) => (
            <div key={g}>
              <h5>{groups[g]}</h5>
              {m.parts
                .filter((p) => p.group === g)
                .map((p) => (
                  <div key={p.key} className="lab-metric">
                    <span>{p.label}</span>
                    <span className="muted">
                      {fmt(p, p.got)} <small>vs {fmt(p, p.ref)}</small>
                    </span>
                    <span className="lab-bar">
                      <i style={{ width: `${p.score}%` }} />
                    </span>
                    <b>{p.score}</b>
                  </div>
                ))}
            </div>
          ))}
          {!!m.notes.length && (
            <ul className="lab-notes">
              {m.notes.map((n, i) => (
                <li key={i}>{n}</li>
              ))}
            </ul>
          )}
          {!!earlier.length && (
            <p className="muted">
              Earlier: {earlier.map((e) => `try ${e.n} ${e.match.score}% (${e.match.shot.toFixed(2)}s)`).join(" · ")}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
