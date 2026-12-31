/** The dark/light choice, shared by the menu and Settings. */
import { useSyncExternalStore } from "react";

export type Theme = "dark" | "light";
const listeners = new Set<() => void>();
const read = (): Theme => (document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark");

function setTheme(theme: Theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("elio_theme", theme);
  listeners.forEach((fn) => fn());
}

export function useTheme() {
  const theme = useSyncExternalStore((fn) => { listeners.add(fn); return () => listeners.delete(fn); }, read);
  return { theme, setTheme };
}
