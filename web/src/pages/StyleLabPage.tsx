import { Check, ChevronDown, Loader2, Plus, RefreshCw, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { API, api, apiForm, errorText, LabEvidence, LabFootage, LabStyle, LabTry, StudioLayouts } from "../api";
import { ConfirmDialog, Menu } from "../components/ui";
import { useWorkspace } from "../workspace/WorkspaceContext";
import { StylesHead } from "./styles/StylesHead";

const BUSY = new Set(["scanning", "reading", "trying"]);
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

type Step = "add" | "saw" | "recipe" | "try" | "save";
const STEPS: { id: Step; label: string }[] = [
  { id: "add", label: "Add a reel" },
  { id: "saw", label: "What Elio saw" },
  { id: "recipe", label: "The recipe" },
  { id: "try", label: "Try it" },
  { id: "save", label: "Save the style" },
];
const NEW = "new";

/** The step waiting for the creator (or being worked on) in this style. */
function currentStep(lab: LabStyle | null): Step {
  if (!lab) return "add";
  if (lab.status === "saved") return "save";
  if (lab.status === "trying" || lab.tries.length) return "try";
  return lab.info ? "recipe" : "saw";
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
  const { setPage, setPickedStyle } = useWorkspace();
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
  const [yamlMsg, setYamlMsg] = useState("");
  const [saveName, setSaveName] = useState("");
  const [open, setOpen] = useState<Step | "">("");
  const [deleting, setDeleting] = useState(false);

  const selected = labs.find((l) => l.id === selectedId) || null;

  const load = useCallback(async () => {
    try {
      const list = await api<LabStyle[]>("/v1/studio/lab");
      setLabs(list);
      setSelectedId((cur) => (cur === NEW || list.some((l) => l.id === cur) ? cur : list[0]?.id || NEW));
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

  // open the step that needs attention when the style changes or moves on to its next step
  useEffect(() => {
    if (selectedId) setOpen(currentStep(selected));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId, selected?.id, selected?.status]);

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

  const latest: LabTry | undefined = selected?.tries[selected.tries.length - 1];
  const info = selected?.info || null;
  const media = selected ? `${API}/studio-media/lab/${selected.id}/${selected.media_token}/` : "";

  const working = !!selected && BUSY.has(selected.status);
  const locked = busy || working;
  const now = currentStep(selected);
  const at = STEPS.findIndex((s) => s.id === now);
  const saved = selected?.status === "saved";

  const summary: Record<Step, string> = {
    add: selected ? "Scanned, and the video was deleted" : "",
    saw: selected?.scan.typical_shot !== undefined ? `A new shot every ${secs(selected.scan.typical_shot)}` : "",
    recipe: info ? `${info.pace.label} pace, ${info.section_name}` : "",
    try: latest ? `${latest.match.score}% match` : "",
    save: saved ? "In My styles" : "",
  };

  function next(step: Step, label: string) {
    return <button className="btn btn-primary" type="button" onClick={() => setOpen(step)}>{label}</button>;
  }

  const bodies: Record<Step, () => ReactNode> = {
    add: () => (
      <div className="lab-new">
        <p className="muted">Elio learns the editing (pace, shot order, moves), never the content.</p>
        <label className="lab-drop">
          <Upload size={20} />
          <strong>{file ? file.name : "Choose a reel"}</strong>
          <span className="muted">{file ? "Click to choose another" : "MP4 or MOV"}</span>
          <input type="file" accept="video/*" aria-label="Reel to learn from" onChange={(e) => { setFile(e.target.files?.[0] || file); e.target.value = ""; }} />
        </label>
        <label className="field">
          <span>Name (optional)</span>
          <input value={newName} maxLength={60} onChange={(e) => setNewName(e.target.value)} />
        </label>
        <label className="lab-rights">
          <input type="checkbox" checked={rights} onChange={(e) => setRights(e.target.checked)} />
          <span>
            I made this reel or have the right to use it. Elio keeps only measurements and a private contact sheet; the
            video is deleted after the scan.
          </span>
        </label>
        <button className="btn btn-primary" type="button" disabled={busy || !file || !rights} onClick={learn}>
          {busy && <Loader2 size={15} className="spin" />} Learn this style
        </button>
      </div>
    ),
    saw: () => selected && (
      <>
        {selected.scan.typical_shot !== undefined && (
          <dl className="lab-stats">
            <Stat label="Typical shot" value={secs(selected.scan.typical_shot)} />
            <Stat label="Cuts per 10 s" value={String(selected.scan.cuts_per_10s ?? "–")} />
            <Stat label="Longest shot" value={secs(selected.scan.longest_shot)} />
            <Stat
              label="Speech"
              value={
                selected.reference.speech?.has_voice
                  ? `${selected.reference.speech.words_per_sec} words/s`
                  : selected.status === "scanning" ? "…" : "No voice"
              }
            />
            <Stat label="Still frames" value={pct(selected.scan.still_share)} />
            <Stat label="Motion" value={String(selected.scan.motion ?? "–")} />
            <Stat label="Brightness" value={pct(selected.look.brightness)} />
            <Stat label="Captions sit" value={selected.look.caption_band || "–"} />
          </dl>
        )}
        {!!selected.look.palette?.length && (
          <div className="lab-palette" aria-label="Colours in the reel">
            {selected.look.palette.map((c) => <span key={c} title={c} style={{ background: c }} />)}
          </div>
        )}
        {selected.sheet && (
          <details className="lab-more">
            <summary>Contact sheet: a frame after every cut and big move</summary>
            <a href={`${media}${selected.sheet}`} target="_blank" rel="noreferrer">
              <img className="lab-sheet" src={`${media}${selected.sheet}`} alt="Contact sheet of the reel" />
            </a>
          </details>
        )}
        {info && <div className="actions">{next("recipe", "See the recipe")}</div>}
      </>
    ),
    recipe: () => selected && info && (
      <>
        <p className="lab-rule">{info.rule}</p>
        <dl className="lab-facts">
          <dt>Pace</dt><dd>{info.pace.label}, a change every {info.pace.shot[0]} to {info.pace.shot[1]} seconds</dd>
          <dt>On camera</dt><dd><Order ids={[info.shots.opener, ...info.shots.cycle]} name={layoutName} /></dd>
          <dt>No speaker</dt><dd><Order ids={[info.shots.no_face_opener, ...info.shots.no_face_cycle]} name={layoutName} /></dd>
          <dt>Captions</dt><dd>{info.captions.preset}, {info.captions.words} words at a time; lines up to {info.pace_full.line_words} words</dd>
          <dt>Look</dt><dd>{info.skin} design, {info.grade} colour (swap for your brand)</dd>
        </dl>
        {!!info.moves.length && (
          <details className="lab-more">
            <summary>Editing moves ({info.moves.length})</summary>
            <ul className="lab-moves">
              {info.moves.map((m, i) => (
                <li key={i}>
                  On <b>{TRIGGER_LABEL[m.when] || m.when}</b>: {moveLabel(m.do, layoutName)}
                  {m.note && <span className="muted"> ({m.note})</span>}
                </li>
              ))}
            </ul>
          </details>
        )}
        {!!selected.evidence.length && (
          <details className="lab-more">
            <summary>How each part was decided</summary>
            <p className="muted">Drafted by {selected.reader === "model" ? "a vision model" : "rules (no AI model set)"}.</p>
            <div className="lab-evidence">
              <table><tbody>{selected.evidence.map((e, i) => <EvidenceRow key={i} e={e} />)}</tbody></table>
            </div>
          </details>
        )}
        <details className="lab-more">
          <summary>Edit the recipe by hand</summary>
          <textarea className="lab-yaml" spellCheck={false} aria-label="Recipe" value={yaml} onChange={(e) => setYaml(e.target.value)} />
          <div className="lab-row">
            <button className="btn btn-secondary" type="button" disabled={locked} onClick={saveYaml}>Save recipe</button>
            {yamlMsg && <span className={yamlMsg.startsWith("Saved") ? "lab-good" : "lab-err"} role="status">{yamlMsg}</span>}
          </div>
        </details>
        <div className="actions">{next("try", latest ? "See the test" : "Try it on footage")}</div>
      </>
    ),
    try: () => selected && (
      <>
        {latest ? <TryResult key={`${latest.reel_id}-${latest.n}`} t={latest} earlier={selected.tries.slice(0, -1)} /> : (
          <p className="muted">Elio edits footage with this recipe, then measures the result against the reel. If the pace is off, it corrects the recipe once.</p>
        )}
        <div className="lab-row">
          <select value={tryOn} onChange={(e) => setTryOn(e.target.value)} aria-label="Footage to try it on">
            {footage.map((f) => (
              <option key={f.id} value={f.id}>
                {f.id === "sample" ? f.title : `${f.title} (${f.mode.replace("_", " ")}${f.seconds ? `, ${f.seconds}s` : ""})`}
              </option>
            ))}
          </select>
          <button className={`btn ${latest ? "btn-secondary" : "btn-primary"}`} type="button" disabled={locked} onClick={() => act("/try", { footage: tryOn })}>
            {selected.status === "trying" && <Loader2 size={15} className="spin" />}
            {selected.status === "trying" ? "Trying it…" : latest ? "Try again" : "Try it"}
          </button>
          {info && !working && (latest ? next("save", saved ? "Next" : "Save this style") : (
            <button className="btn btn-ghost" type="button" onClick={() => setOpen("save")}>Skip the test</button>
          ))}
        </div>
      </>
    ),
    save: () => saved ? (
      <>
        <p>Saved to My styles. It comes first in the list for the kinds of video it fits.</p>
        <div className="actions">
          <button className="btn btn-primary" type="button" onClick={() => { setPickedStyle(selected!.style_id); setPage("home"); }}>Make a video with it</button>
        </div>
      </>
    ) : (
      <div className="lab-row">
        <input value={saveName} maxLength={60} onChange={(e) => setSaveName(e.target.value)} placeholder="Style name" aria-label="Style name" />
        <button className="btn btn-primary" type="button" disabled={locked} onClick={() => act("/save", { name: saveName })}>Save to My styles</button>
        {!selected?.tries.length && <span className="muted">Not tested yet, so the match is unknown.</span>}
      </div>
    ),
  };

  return (
    <div className="page">
      <StylesHead tab="lab" />
      <div className="lab">
        {!!labs.length && (
          <div className="lab-picker" role="group" aria-label="Styles you are learning">
            <button type="button" className={`lab-pick ${selectedId === NEW ? "on" : ""}`} aria-pressed={selectedId === NEW} onClick={() => setSelectedId(NEW)}>
              <Plus size={15} /> New
            </button>
            {labs.map((l) => (
              <button key={l.id} type="button" className={`lab-pick ${l.id === selectedId ? "on" : ""}`} aria-pressed={l.id === selectedId} onClick={() => setSelectedId(l.id)}>
                {BUSY.has(l.status) && <Loader2 size={13} className="spin" />}
                {l.status === "saved" && <Check size={14} aria-label="Saved" />}
                {l.status === "failed" && <span className="dot off" title="Failed" />}
                {l.name}
              </button>
            ))}
          </div>
        )}
        {error && <div className="alert" role="alert">{error}</div>}
        {selected && (
          <header className="lab-head">
            <div>
              <h2>{selected.name}</h2>
              {working && <p className="muted" role="status"><Loader2 size={13} className="spin" /> {selected.stage_detail}</p>}
            </div>
            <Menu items={[
              { label: "Refresh", icon: RefreshCw, onClick: load },
              { label: "Delete", icon: Trash2, danger: true, disabled: locked, onClick: () => setDeleting(true) },
            ]} />
          </header>
        )}
        {selected?.error && <div className="alert">{selected.error}</div>}

        {!!selectedId && (
          <ol className="lab-steps">
            {STEPS.map((s, i) => {
              const done = saved || i < at;
              // a finished scan has nothing left to show in "Add a reel"; later steps wait for a recipe
              const can = selected ? (i === 1 ? selected.scan.typical_shot !== undefined || !!selected.sheet : i > 1 && !!info) : i === 0;
              const isOpen = can && open === s.id;
              return (
                <li key={s.id} className={`lab-step ${done ? "done" : i === at ? "now" : ""} ${isOpen ? "open" : ""}`} aria-current={i === at ? "step" : undefined}>
                  <button type="button" className="lab-step-head" disabled={!can} aria-expanded={isOpen} onClick={() => setOpen(isOpen ? "" : s.id)}>
                    <span className="lab-step-dot">{done ? <Check size={13} aria-label="Done" /> : i + 1}</span>
                    <strong>{s.label}</strong>
                    <span className="lab-step-sum">{!isOpen && summary[s.id]}</span>
                    {can && selected && <ChevronDown size={16} />}
                  </button>
                  {isOpen && <div className="lab-step-body">{bodies[s.id]()}</div>}
                </li>
              );
            })}
          </ol>
        )}
      </div>
      {deleting && selected && (
        <ConfirmDialog title={`Delete "${selected.name}"?`} confirm="Delete" onClose={() => setDeleting(false)} onConfirm={() => act("", undefined, "DELETE")}>
          Its contact sheet, recipe and test results go for good.{saved && " It also leaves My styles."}
        </ConfirmDialog>
      )}
    </div>
  );
}

function Order({ ids, name }: { ids: string[]; name: (id: string) => string }) {
  return <>{ids.map(name).join(" → ")}</>;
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

function Stat({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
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
  const groups: Record<string, string> = { pace: "Editing pace", footage: "Depends on the footage", look: "Look" };
  return (
    <div className="lab-result">
      <video src={`${API}/studio-media/${t.reel_id}/${t.media_token}/${t.video}`} controls playsInline preload="metadata" />
      <div className="lab-metrics">
        <p className="lab-score"><b>{m.score}%</b> match</p>
        <p className={m.within_pace ? "lab-good" : "lab-err"}>
          {m.within_pace ? "Pace is right" : "Pace is off"}: a new shot every {m.shot.toFixed(2)}s, the style wants {m.pace[0]} to {m.pace[1]}s.
        </p>
        {!!t.revision.length && <p className="muted">Elio corrected the recipe: {t.revision.join("; ")}.</p>}
        {m.notes.map((n, i) => <p key={i} className="muted">{n}</p>)}
        <details className="lab-more">
          <summary>All measurements</summary>
          {(["pace", "footage", "look"] as const).map((g) => (
            <div key={g}>
              <h3>{groups[g]}</h3>
              {m.parts.filter((p) => p.group === g).map((p) => (
                <div key={p.key} className="lab-metric">
                  <span>{p.label}</span>
                  <span className="muted">{fmt(p, p.got)}, reel {fmt(p, p.ref)}</span>
                  <b>{p.score}%</b>
                </div>
              ))}
            </div>
          ))}
          <p className="muted">Pace overall {m.pace_score}%. Try {t.n}, on {t.footage === "sample" ? "the Elio sample" : "your video"}.</p>
          {!!earlier.length && <p className="muted">Earlier: {earlier.map((e) => `try ${e.n}, ${e.match.score}%`).join("; ")}</p>}
        </details>
      </div>
    </div>
  );
}
