import {
  Bot, Clapperboard, Home, LayoutGrid, MessageCircle, Moon, PanelLeftClose, PanelLeftOpen, Scissors, Settings, Share2, Sun, X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { taskLabel } from "./api";
import { ConnectionNotice } from "./components/ConnectionNotice";
import { ToastProvider } from "./components/ui";
import { useTheme } from "./lib/theme";
import { AgentsPage } from "./pages/AgentsPage";
import { ChatPage } from "./pages/ChatPage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { EditorPage } from "./pages/EditorPage";
import { HomePage } from "./pages/HomePage";
import { SettingsPage } from "./pages/SettingsPage";
import { StudioPage } from "./pages/StudioPage";
import { StyleLabPage } from "./pages/StyleLabPage";
import { StylesPage } from "./pages/StylesPage";
import { useWorkspace, WorkspaceProvider, type Page } from "./workspace/WorkspaceContext";

type NavEntry = { page: Page; label: string; icon: LucideIcon; also?: Page[] };
/** Making videos first, then help, then set-up. */
const MAKE: NavEntry[] = [
  { page: "home", label: "Home", icon: Home },
  { page: "studio", label: "Studio", icon: Clapperboard },
  { page: "editor", label: "Editor", icon: Scissors },
  { page: "styles", label: "Styles", icon: LayoutGrid, also: ["lab"] },
];
const HELP: NavEntry[] = [{ page: "chat", label: "Assistant", icon: MessageCircle }];
const SETUP: NavEntry[] = [
  { page: "agents", label: "Agents", icon: Bot },
  { page: "connections", label: "Accounts", icon: Share2 },
  { page: "settings", label: "Settings", icon: Settings },
];

function Sidebar() {
  const { page, goTo, approvals, health, connectionIssue } = useWorkspace();
  const { theme, setTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("elio_nav") === "collapsed");
  useEffect(() => localStorage.setItem("elio_nav", collapsed ? "collapsed" : "open"), [collapsed]);

  const item = ({ page: p, label, icon: Icon, also }: NavEntry) => {
    const on = page === p || !!also?.includes(page);
    const waiting = p === "chat" ? approvals.length : 0;
    return (
      <button key={p} type="button" className={`nav-item ${on ? "on" : ""}`} aria-current={on ? "page" : undefined} title={collapsed ? label : undefined} onClick={() => goTo(p)}>
        <Icon size={18} strokeWidth={1.75} />
        <span className="nav-label">{label}</span>
        {waiting > 0 && <span className="nav-count" title={`${waiting} waiting for you`}>{waiting}</span>}
      </button>
    );
  };

  return (
    <nav className={`nav ${collapsed ? "collapsed" : ""}`} aria-label="Main">
      <div className="nav-top">
        <button type="button" className="nav-brand" onClick={() => goTo("home")}>Elio</button>
        <button type="button" className="icon-btn" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand menu" : "Collapse menu"}>
          {collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
        </button>
      </div>
      {MAKE.map(item)}
      <div className="nav-gap" />
      {HELP.map(item)}
      <div className="nav-bottom">
        {(connectionIssue || (health && !health.ok)) && (
          <div className="nav-status"><span className="dot off" /><span>Elio is offline</span></div>
        )}
        {SETUP.map(item)}
        <button type="button" className="nav-item nav-theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} title={collapsed ? "Switch theme" : undefined}>
          {theme === "dark" ? <Sun size={18} strokeWidth={1.75} /> : <Moon size={18} strokeWidth={1.75} />}
          <span className="nav-label">{theme === "dark" ? "Light theme" : "Dark theme"}</span>
        </button>
      </div>
    </nav>
  );
}

function InspectPane({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { selected, selectedId, loadInspect, trace, replay, workingMemory } = useWorkspace();
  useEffect(() => {
    if (open && selectedId) loadInspect(selectedId);
  }, [open, selectedId]);

  if (!open) return null;
  const json = (v: unknown, max: number) => JSON.stringify(v, null, 2).slice(0, max);
  return (
    <aside className="run-pane" aria-label="Run details">
      <header>
        <h2>Run details</h2>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Close run details"><X size={16} /></button>
      </header>
      <div className="run-pane-body">
        {!selected && <p className="muted">Open a chat to see how Elio worked on it.</p>}
        {selected && (
          <>
            <p><strong>{taskLabel(selected)}</strong></p>
            <p className="muted">{selected.status.replace(/_/g, " ")} · {selected.id}</p>
            <details open><summary>Working notes</summary><pre>{json(workingMemory ?? {}, 6000)}</pre></details>
            <details><summary>Steps</summary><pre>{json({ trace, replay }, 12000)}</pre></details>
          </>
        )}
      </div>
    </aside>
  );
}

function Shell() {
  const { page, videoId } = useWorkspace();
  const [inspectOpen, setInspectOpen] = useState(false);
  const main = useRef<HTMLElement>(null);
  useLayoutEffect(() => { main.current?.scrollTo(0, 0); }, [page, page === "studio" && videoId]); // every page starts at its top
  return (
    <div className="shell">
      <Sidebar />
      <main ref={main} className={`main ${page === "chat" || page === "editor" ? "fixed" : ""}`}>
        {page !== "chat" && <ConnectionNotice />}
        {page === "home" && <HomePage />}
        {page === "studio" && <StudioPage />}
        {page === "editor" && <EditorPage />}
        {page === "styles" && <StylesPage />}
        {page === "lab" && <StyleLabPage />}
        {page === "chat" && <ChatPage inspectOpen={inspectOpen} onToggleInspect={() => setInspectOpen((v) => !v)} />}
        {page === "agents" && <AgentsPage />}
        {page === "connections" && <ConnectionsPage />}
        {page === "settings" && <SettingsPage />}
      </main>
      {page === "chat" && <InspectPane open={inspectOpen} onClose={() => setInspectOpen(false)} />}
    </div>
  );
}

export default function App() {
  return (
    <WorkspaceProvider>
      <ToastProvider>
        <Shell />
      </ToastProvider>
    </WorkspaceProvider>
  );
}
