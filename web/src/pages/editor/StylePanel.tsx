import { Sparkles } from "lucide-react";
import { API, StudioStyle } from "../../api";
import type { LoadedEditor } from "./useEditor";

const SECTIONS = ["talking_head", "faceless", "story", "tutorial", "promo", "addon"];
const TRIGGER_TEXT: Record<string, string> = {
  first_line: "First line", last_line: "Last line", line_start: "Each line", line_end: "End of a line",
  layout_change: "Layout change", card: "Each card", list: "Lists", punch: "Punch-in", number: "Numbers",
  word: "On a word", beat: "On the beat",
};

function Grid({ items, ed }: { items: StudioStyle[]; ed: LoadedEditor }) {
  const sectionOf = (s: StudioStyle) => s.recipe?.section || "talking_head";
  const known = [...SECTIONS, ...new Set(items.map(sectionOf).filter((s) => !SECTIONS.includes(s)))];
  return (
    <>
      {known.map((sec) => {
        const list = items.filter((s) => sectionOf(s) === sec);
        if (!list.length) return null;
        return (
          <section key={sec}>
            <h4>{list.find((s) => s.recipe)?.recipe?.section_name || "More"}</h4>
            <div className="ed-style-grid">
              {list.map((s) => (
                <button key={s.id} type="button" className={`ed-style ${ed.reel.style === s.id ? "on" : ""}`} aria-pressed={ed.reel.style === s.id} title={s.recipe?.rule || s.tagline} onClick={() => ed.applyStyle(s.id)}>
                  <span className="ed-style-pic" style={{ background: s.bg, color: s.accent }}>
                    {s.example ? <img src={API + s.example.poster} alt="" loading="lazy" /> : "Aa"}
                  </span>
                  {s.name}
                </button>
              ))}
            </div>
          </section>
        );
      })}
    </>
  );
}

export function StylePanel({ ed }: { ed: LoadedEditor }) {
  const { styles, reel, meta } = ed;
  const now = styles.find((s) => s.id === reel.style);
  const recipe = now?.recipe;
  const fits = (s: StudioStyle) => !s.recipe || s.recipe.modes.includes(reel.mode || "");
  const others = styles.filter((s) => !fits(s));
  const blockName = (b: string) => meta?.layouts.find((l) => l.id === b)?.name || meta?.hits.find((h) => h.id === b)?.name || b;
  return (
    <>
      <h3>Style</h3>
      {recipe && (
        <div className="ed-card">
          <strong>{now.name}</strong>
          <p>{recipe.rule}</p>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => ed.post("/edit/redirect?style_too=true")}>
            <Sparkles size={14} /> Re-cut in this style
          </button>
          <details>
            <summary>How it edits</summary>
            <dl className="ed-moves">
              <dt>Pace</dt><dd>{recipe.pace.label}, {recipe.pace.shot[0]}–{recipe.pace.shot[1]}s shots</dd>
              {recipe.moves.map((m, i) => {
                const [when, at] = m.when.split(":");
                return [
                  <dt key={`t${i}`}>{TRIGGER_TEXT[when] || when}{at ? ` (${at})` : ""}</dt>,
                  <dd key={`d${i}`}>{m.note || m.do.replace(".", " ")}</dd>,
                ];
              })}
              {!!recipe.never.length && <><dt>Never</dt><dd>{recipe.never.join(" · ")}</dd></>}
              <dt>Bring</dt><dd>{recipe.footage}</dd>
              {!!recipe.blocks?.length && <><dt>Built from</dt><dd>{recipe.blocks.map(blockName).join(" · ")}</dd></>}
            </dl>
          </details>
        </div>
      )}
      <p className="muted">Pick one to change the look. Your cuts stay as they are until you re-cut.</p>
      <Grid items={styles.filter(fits)} ed={ed} />
      {!!others.length && (
        <details className="ed-more">
          <summary>Made for other kinds of video ({others.length})</summary>
          <Grid items={others} ed={ed} />
        </details>
      )}
    </>
  );
}
