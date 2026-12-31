import { useCallback, useEffect, useRef, useState } from "react";
import { api, CrewAgent, errorText } from "../api";
import { useToast } from "./ui";

const LLM_AGENTS = new Set(["researcher", "scriptwriter", "director", "scene_builder", "reviewer", "analyst"]);
const SETTING_LABELS: Record<string, string> = {
  voice: "Voice",
  rate: "Speaking speed (words per minute)",
  max_pause: "Longest pause to keep (seconds)",
  cut_fillers: "Cut ums and uhs",
  music_volume: "Music volume (0 to 1)",
  max_budget_usd: "Max spend per reel (USD)",
  words_per_caption: "Words per caption",
  uppercase: "Uppercase captions",
  youtube_privacy: "Default YouTube visibility",
  add_shorts_tag: "Add #Shorts to YouTube titles",
};

function SettingField({
  name,
  value,
  voices,
  onChange,
}: {
  name: string;
  value: any;
  voices: string[];
  onChange: (v: any) => void;
}) {
  const label = SETTING_LABELS[name] || name;
  if (typeof value === "boolean") {
    return (
      <label className="check">
        <input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} />
        <span>{label}</span>
      </label>
    );
  }
  if (name === "voice") {
    return (
      <div className="field">
        <label htmlFor={`crew-${name}`}>{label}</label>
        <select id={`crew-${name}`} value={value || ""} onChange={(e) => onChange(e.target.value)}>
          <option value="">Style default</option>
          {voices.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>
      </div>
    );
  }
  if (name === "youtube_privacy") {
    return (
      <div className="field">
        <label htmlFor={`crew-${name}`}>{label}</label>
        <select id={`crew-${name}`} value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="private">Private</option>
          <option value="unlisted">Unlisted</option>
          <option value="public">Public</option>
        </select>
      </div>
    );
  }
  return (
    <div className="field">
      <label htmlFor={`crew-${name}`}>{label}</label>
      <input
        id={`crew-${name}`}
        type={typeof value === "number" ? "number" : "text"}
        value={value ?? ""}
        step={name === "max_budget_usd" ? 0.5 : name === "max_pause" || name === "music_volume" ? 0.05 : 1}
        onChange={(e) => onChange(typeof value === "number" ? Number(e.target.value) : e.target.value)}
      />
    </div>
  );
}

/** The agents that make every video, in working order, with the chosen one's controls beside the list. */
export function StudioCrew() {
  const toast = useToast();
  const [crew, setCrew] = useState<CrewAgent[]>([]);
  const [selectedId, setSelectedId] = useState("scriptwriter");
  const [drafts, setDrafts] = useState<Record<string, CrewAgent>>({}); // unsaved edits survive switching agents
  const [voices, setVoices] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const detail = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => setCrew(await api<CrewAgent[]>("/v1/studio/crew")), []);
  useEffect(() => {
    load().catch((e) => setError(errorText(e)));
    api<string[]>("/v1/studio/voices").then(setVoices).catch(() => undefined);
  }, [load]);

  const saved = crew.find((a) => a.id === selectedId) || crew[0];
  const draft = saved && (drafts[saved.id] || saved);
  const edited = (a: CrewAgent) => {
    const d = drafts[a.id];
    return !!d && (d.instructions !== a.instructions || d.model !== a.model || JSON.stringify(d.settings) !== JSON.stringify(a.settings));
  };
  const patch = (part: Partial<CrewAgent>) => draft && setDrafts((all) => ({ ...all, [draft.id]: { ...draft, ...part } }));

  async function run(work: () => Promise<unknown>, done: string, dropDraft = false) {
    setBusy(true);
    setError("");
    try {
      await work();
      await load();
      if (dropDraft) setDrafts(({ [saved.id]: _, ...rest }) => rest);
      toast(done);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }
  const put = (body: unknown) => api(`/v1/studio/crew/${saved.id}`, { method: "PUT", body: JSON.stringify(body) });

  function choose(id: string) {
    setSelectedId(id);
    // stacked layout: the controls are below the list
    if (window.innerWidth <= 900) requestAnimationFrame(() => detail.current?.scrollIntoView({ block: "start" }));
  }

  if (!crew.length) return error ? <div className="alert">{error}</div> : <div className="crew"><div className="skeleton crew-loading" /><div className="skeleton crew-loading" /></div>;

  return (
    <div className="crew">
      <ol className="crew-list" aria-label="Agents in working order">
        {crew.map((a) => (
          <li key={a.id}>
            <button type="button" className={`crew-row ${saved.id === a.id ? "on" : ""}`} aria-current={saved.id === a.id || undefined} onClick={() => choose(a.id)}>
              <span className={`dot ${a.status === "live" && a.enabled ? "on" : ""}`} />
              <span className="crew-name">{a.name}</span>
              <small>{edited(a) ? "Unsaved" : a.status === "planned" ? "Coming soon" : a.enabled ? "" : "Off"}</small>
            </button>
          </li>
        ))}
      </ol>

      <div className="panel crew-detail" ref={detail}>
        <div className="crew-head">
          <div>
            <h2>{draft.name}</h2>
            <p className="muted">{draft.role}</p>
          </div>
          {saved.status === "planned" ? <span className="pill">Coming soon</span> : saved.required ? <span className="pill">Always on</span> : (
            <label className="switch">
              <span>{saved.enabled ? "On" : "Off"}</span>
              <input type="checkbox" role="switch" aria-label={`${saved.name} on or off`} checked={saved.enabled} disabled={busy}
                onChange={() => run(() => put({ enabled: !saved.enabled }), `${saved.name} is ${saved.enabled ? "off" : "on"}`)} />
            </label>
          )}
        </div>
        {error && <div className="alert">{error}</div>}
        {saved.status === "planned" && <p className="muted">This agent isn't working yet. Anything you write here is kept for when it is.</p>}

        {(draft.default_instructions || draft.instructions) && (
          <div className="field">
            <label htmlFor="crew-prompt">Instructions</label>
            <textarea id="crew-prompt" className="crew-prompt" value={draft.instructions} onChange={(e) => patch({ instructions: e.target.value })} />
          </div>
        )}
        {LLM_AGENTS.has(draft.id) && (
          <div className="field">
            <label htmlFor="crew-model">Model</label>
            <input id="crew-model" value={draft.model} placeholder={draft.id === "scene_builder" ? "Claude's default" : "Same as in Settings"} onChange={(e) => patch({ model: e.target.value })} />
          </div>
        )}
        {Object.entries(draft.settings).map(([k, v]) => (
          <SettingField key={k} name={k} value={v} voices={voices} onChange={(nv) => patch({ settings: { ...draft.settings, [k]: nv } })} />
        ))}
        {!draft.default_instructions && !draft.instructions && !LLM_AGENTS.has(draft.id) && !Object.keys(draft.settings).length && (
          <p className="muted">There is nothing to set up for this one.</p>
        )}

        {(edited(saved) || saved.customized) && (
          <div className="save-bar">
            {edited(saved) && <button type="button" className="btn btn-primary" disabled={busy}
              onClick={() => run(() => put({ instructions: draft.instructions, model: draft.model, settings: draft.settings }), `${saved.name} saved`, true)}>Save changes</button>}
            {edited(saved) && <button type="button" className="btn btn-secondary" disabled={busy} onClick={() => setDrafts(({ [saved.id]: _, ...rest }) => rest)}>Discard</button>}
            {saved.customized && <button type="button" className="btn btn-ghost" disabled={busy}
              onClick={() => run(() => api(`/v1/studio/crew/${saved.id}/reset`, { method: "POST" }), `${saved.name} is back to its default`, true)}>Reset to default</button>}
          </div>
        )}
      </div>
    </div>
  );
}
