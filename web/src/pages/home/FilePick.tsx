import { useState } from "react";
import { Check, Upload } from "lucide-react";

/** A drop zone that is also a file button. `big` is the page's main input; small ones are optional extras. */
export function FilePick({ label, accept, multiple, files, onFiles, hint, big }: {
  label: string; accept: string; multiple?: boolean; files: File[]; onFiles: (f: File[]) => void; hint: string; big?: boolean;
}) {
  const [over, setOver] = useState(false);
  const add = (list: FileList | null) => {
    const picked = Array.from(list || []);
    if (picked.length) onFiles(multiple ? [...files, ...picked] : picked.slice(0, 1));
  };
  const has = files.length > 0;
  return (
    <div
      className={`dropzone ${big ? "big" : ""} ${over ? "over" : ""} ${has ? "has" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}
    >
      <input type="file" aria-label={label} accept={accept} multiple={multiple} title="" onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
      {has ? <Check size={big ? 24 : 16} /> : <Upload size={big ? 24 : 16} />}
      <div>
        <strong>{has && big ? files.map((f) => f.name).join(", ") : label}</strong>
        <span className="muted">{!has ? hint : big ? "Drop another file to replace it" : files.map((f) => f.name).join(", ")}</span>
      </div>
      {has && <button type="button" className="link-btn dz-clear" onClick={() => onFiles([])}>Remove</button>}
    </div>
  );
}
