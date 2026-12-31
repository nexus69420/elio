import { useEffect, useId, useRef, useState } from "react";

export function mergeOpts(presets: string[] = [], live?: string[]) {
  return Array.from(new Set([...(presets || []), ...(live || []).filter(Boolean)]));
}

const OTHER = "__other__";

/** A model from the list, or any other id typed in. */
export function ModelSelect({ label, value, options, onChange, optionLabels = {} }: {
  label: string; value: string; options: string[]; onChange: (v: string) => void; optionLabels?: Record<string, string>;
}) {
  const id = useId();
  const [typing, setTyping] = useState(false);
  const opts = value && !typing && !options.includes(value) ? [value, ...options] : options;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={typing ? OTHER : value} onChange={(e) => { const other = e.target.value === OTHER; setTyping(other); if (!other) onChange(e.target.value); }}>
        {opts.map((m) => <option key={m} value={m}>{optionLabels[m] || m}</option>)}
        <option value={OTHER}>Another model…</option>
      </select>
      {typing && <input autoFocus aria-label={`${label} id`} value={value} onChange={(e) => onChange(e.target.value)} placeholder="Model id" />}
    </div>
  );
}

export function PromptInput({
  value,
  onChange,
  disabled,
  minRows = 4,
  maxHeight = 280,
  placeholder,
  onSubmit,
}: {
  value: string;
  onChange: (v: string) => void;
  disabled?: boolean;
  minRows?: number;
  maxHeight?: number;
  placeholder?: string;
  onSubmit?: () => void;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    const next = Math.min(Math.max(el.scrollHeight, minRows * 24), maxHeight);
    el.style.height = `${next}px`;
  }, [value, minRows, maxHeight]);

  return (
    <textarea
      ref={ref}
      value={value}
      disabled={disabled}
      placeholder={placeholder}
      rows={minRows}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => {
        if (onSubmit && e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
          e.preventDefault();
          onSubmit();
        }
      }}
    />
  );
}
