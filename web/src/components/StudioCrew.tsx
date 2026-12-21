import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2, RotateCcw, Save } from "lucide-react";
import { api, CrewAgent } from "../api";

const LLM_AGENTS = new Set(["researcher", "scriptwriter", "director", "scene_builder", "reviewer", "analyst"]);
const SETTING_LABELS: Record<string, string> = {
  voice: "Voice (blank = the style's voice)",
  rate: "Speaking speed (words per minute)",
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
        <label>{label}</label>
        <select value={value || ""} onChange={(e) => onChange(e.target.value)}>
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
        <label>{label}</label>
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="private">Private</option>
          <option value="unlisted">Unlisted</option>
          <option value="public">Public</option>
        </select>
      </div>
    );
  }
  return (
    <div className="field">
      <label>{label}</label>
      <input
        type={typeof value === "number" ? "number" : "text"}
        value={value ?? ""}
        step={name === "max_budget_usd" ? 0.5 : 1}
        onChange={(e) => onChange(typeof value === "number" ? Number(e.target.value) : e.target.value)}
      />
    </div>
  );
}

export function StudioCrew() {
  const [crew, setCrew] = useState<CrewAgent[]>([]);
  const [selectedId, setSelectedId] = useState("scriptwriter");
  const [draft, setDraft] = useState<CrewAgent | null>(null);
  const [voices, setVoices] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const list = await api<CrewAgent[]>("/v1/studio/crew");
    setCrew(list);
    return list;
  }, []);

  useEffect(() => {
    load().catch((e) => setMsg(String(e.message || e)));
    api<string[]>("/v1/studio/voices").then(setVoices).catch(() => undefined);
  }, [load]);

  useEffect(() => {
    const agent = crew.find((a) => a.id === selectedId);
    setDraft(agent ? JSON.parse(JSON.stringify(agent)) : null);
  }, [crew, selectedId]);

  const stages = useMemo(() => {
    const out: { stage: string; agents: CrewAgent[] }[] = [];
    for (const a of crew) {
      const last = out[out.length - 1];
      if (last && last.stage === a.stage) last.agents.push(a);
      else out.push({ stage: a.stage, agents: [a] });
    }
    return out;
  }, [crew]);

  async function toggle(agent: CrewAgent) {
    if (agent.required || agent.status !== "live") return;
    setBusy(true);
    try {
      await api(`/v1/studio/crew/${agent.id}`, { method: "PUT", body: JSON.stringify({ enabled: !agent.enabled }) });
      await load();
      setMsg(`${agent.name} is now ${agent.enabled ? "off" : "on"}`);
    } catch (e: any) {
      setMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!draft) return;
    setBusy(true);
    try {
      await api(`/v1/studio/crew/${draft.id}`, {
        method: "PUT",
        body: JSON.stringify({ instructions: draft.instructions, model: draft.model, settings: draft.settings }),
      });
      await load();
      setMsg(`Saved ${draft.name}`);
    } catch (e: any) {
      setMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  async function reset() {
    if (!draft) return;
    setBusy(true);
    try {
      await api(`/v1/studio/crew/${draft.id}/reset`, { method: "POST" });
      await load();
      setMsg(`${draft.name} is back to its default`);
    } catch (e: any) {
      setMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  }

  const dirty = draft && JSON.stringify(draft) !== JSON.stringify(crew.find((a) => a.id === draft.id));

  return (
    <div className="crew">
      <div className="topbar">
        <div>
          <h2>Studio crew</h2>
          <p>The agents that make every reel, in the order they work. Switch them on or off and edit how they think.</p>
        </div>
      </div>
      {msg && <div className={/^(Saved|.* is now|.* is back)/.test(msg) ? "settings-ok" : "alert"}>{msg}</div>}

      <div className="crew-flow">
        {stages.map((s, i) => (
          <div key={s.stage} className="crew-stage">
            <div className="crew-stage-name">
              <span>{i + 1}</span> {s.stage}
            </div>
            {s.agents.map((a) => (
              <button
                key={a.id}
                type="button"
                className={`crew-card ${selectedId === a.id ? "on" : ""} ${a.enabled && a.status === "live" ? "" : "off"}`}
                onClick={() => setSelectedId(a.id)}
              >
                <strong>{a.name}</strong>
                <span className={`pill ${a.status === "planned" ? "muted" : a.enabled ? "good" : "bad"}`}>
                  {a.status === "planned" ? "coming soon" : a.enabled ? "active" : "off"}
                </span>
              </button>
            ))}
          </div>
        ))}
        {!crew.length && (
          <div className="empty">
            <Loader2 size={16} className="spin" /> Loading the crew…
          </div>
        )}
      </div>

      {draft && (
        <div className="panel crew-detail">
          <div className="panel-head">
            <h3>{draft.name}</h3>
            <div className="actions">
              {draft.customized && <span className="pill warn">edited</span>}
              {draft.status === "planned" ? (
                <span className="pill muted">not wired yet</span>
              ) : draft.required ? (
                <span className="pill good">always on</span>
              ) : (
                <label className="switch" title={draft.enabled ? "Turn off" : "Turn on"}>
                  <input
                    type="checkbox"
                    checked={draft.enabled}
                    disabled={busy}
                    onChange={() => toggle(crew.find((a) => a.id === draft.id)!)}
                  />
                  <span>{draft.enabled ? "Active" : "Inactive"}</span>
                </label>
              )}
            </div>
          </div>
          <p className="muted">{draft.role}</p>
          {draft.status === "planned" && (
            <div className="settings-active">
              This agent is on the roadmap. You can already shape its instructions; it will use them once it is
              wired into the pipeline.
            </div>
          )}

          {(draft.default_instructions || draft.instructions) && (
            <div className="field">
              <label>Instructions (its prompt)</label>
              <textarea
                className="crew-prompt"
                value={draft.instructions}
                onChange={(e) => setDraft({ ...draft, instructions: e.target.value })}
              />
            </div>
          )}

          {LLM_AGENTS.has(draft.id) && (
            <div className="field">
              <label>Model override</label>
              <input
                value={draft.model}
                placeholder={draft.id === "scene_builder" ? "blank = Claude default (e.g. claude-sonnet-5-5)" : "blank = Settings default"}
                onChange={(e) => setDraft({ ...draft, model: e.target.value })}
              />
            </div>
          )}

          {Object.entries(draft.settings).map(([k, v]) => (
            <SettingField
              key={k}
              name={k}
              value={v}
              voices={voices}
              onChange={(nv) => setDraft({ ...draft, settings: { ...draft.settings, [k]: nv } })}
            />
          ))}

          <div className="actions" style={{ marginTop: 12 }}>
            <button type="button" className="btn btn-primary" disabled={busy || !dirty} onClick={save}>
              <Save size={15} /> Save changes
            </button>
            <button type="button" className="btn btn-secondary" disabled={busy || !draft.customized} onClick={reset}>
              <RotateCcw size={15} /> Reset to default
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
