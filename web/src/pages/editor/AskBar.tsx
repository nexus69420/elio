import { useState } from "react";
import { ArrowUp, Loader2, Sparkles } from "lucide-react";
import { useToast } from "../../components/ui";
import type { Editor } from "./useEditor";

export function AskBar({ ed }: { ed: Editor }) {
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false);
  const toast = useToast();
  const ready = note.trim().length >= 2 && !asking && !ed.active; // wait while something is being recorded or rendered
  async function ask() {
    if (!ready) return;
    setAsking(true);
    const summary = await ed.ask(note.trim());
    setAsking(false);
    if (summary === undefined) return; // the error is shown above; keep what was typed
    setNote("");
    toast(summary || "Done");
  }
  return (
    <form className="ed-ask" onSubmit={(e) => { e.preventDefault(); ask(); }}>
      <Sparkles size={15} />
      <input value={note} onChange={(e) => setNote(e.target.value)} placeholder={ed.hasFace ? "Ask for a change, e.g. warm grade" : "Ask for a change, e.g. funnier ending"} aria-label="Ask Elio for a change" title='Try "line 3 split", "no music" or cut "aur haan"' />
      <button type="submit" className="icon-btn" disabled={!ready} aria-label="Apply">{asking ? <Loader2 size={15} className="spin" /> : <ArrowUp size={16} />}</button>
    </form>
  );
}
