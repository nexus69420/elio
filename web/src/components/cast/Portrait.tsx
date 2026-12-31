import { useEffect, useRef, useState } from "react";
import { apiText, type CastMember } from "../../api";

let page: Promise<string> | null = null;
const portraitPage = () => (page ??= apiText("/v1/studio/characters/portrait").catch((e) => { page = null; throw e; }));

type Look = Pick<CastMember, "character" | "outfit" | "color" | "art">;

/* 3D characters share one hidden page: each card asks it for a picture. A browser allows only a few 3D canvases. */
let studio: Promise<Window> | null = null;
const asked = new Map<number, (picture: ImageBitmap) => void>();
let next = 0;
function open3d() {
  return (studio ??= apiText("/v1/studio/characters/portrait?art=3d").then((html) => new Promise<Window>((done) => {
    const frame = document.createElement("iframe");
    frame.setAttribute("sandbox", "allow-scripts");
    frame.setAttribute("aria-hidden", "true");
    frame.tabIndex = -1;
    frame.className = "portrait-studio";
    addEventListener("message", (e) => {
      if (e.source !== frame.contentWindow) return;
      if (e.data?.portrait === "ready") return done(frame.contentWindow!);
      asked.get(e.data?.portrait)?.(e.data.picture);
      asked.delete(e.data?.portrait);
    });
    frame.srcdoc = html;
    document.body.append(frame);
  })).catch((e) => { studio = null; throw e; }));
}

function Portrait3d({ who, live }: { who: Look; live: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let open = true;
    const from = performance.now();
    const ask = async () => {
      const page = await open3d();
      if (!open) return;
      const id = ++next;
      asked.set(id, (picture) => {
        if (open) {
          canvas.current?.getContext("2d")?.drawImage(picture, 0, 0);
          setReady(true);
          if (live) requestAnimationFrame(() => { if (open) ask(); });
        }
        picture.close();
      });
      page.postMessage({ id, wear: { character: who.character, outfit: who.outfit, color: who.color }, live, t: (performance.now() - from) / 1000 }, "*");
    };
    ask().catch(() => undefined);
    return () => { open = false; };
  }, [who.character, who.outfit, who.color, live]);
  return <span className="portrait" aria-hidden="true"><canvas ref={canvas} width={520} height={600} className={ready ? "ready" : ""} /></span>;
}

/** A character drawn by the same code that draws the video. `live` makes them move and talk. */
export function Portrait({ who, live = false }: { who: Look; live?: boolean }) {
  return who.art === "3d" ? <Portrait3d who={who} live={live} /> : <PortraitDrawn who={who} live={live} />;
}

function PortraitDrawn({ who, live }: { who: Look; live: boolean }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const [html, setHtml] = useState("");
  const [ready, setReady] = useState(false);
  useEffect(() => {
    let open = true;
    portraitPage().then((h) => open && setHtml(h)).catch(() => undefined);
    return () => { open = false; };
  }, []);
  useEffect(() => {
    if (ready) frame.current?.contentWindow?.postMessage({ wear: { character: who.character, outfit: who.outfit, color: who.color }, live }, "*");
  }, [ready, who.character, who.outfit, who.color, live]);
  return (
    <span className="portrait" aria-hidden="true">
      {html && <iframe ref={frame} srcDoc={html} sandbox="allow-scripts" tabIndex={-1} title="" className={ready ? "ready" : ""} onLoad={() => setReady(true)} />}
    </span>
  );
}
