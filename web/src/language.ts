import { useSyncExternalStore } from "react";

export type Language = "en" | "nl";
const preference = "viesett.language";
const listeners = new Set<() => void>();

function initial(): Language {
  try {
    const saved = window.localStorage.getItem(preference);
    if (saved === "nl" || saved === "en") return saved;
  } catch {
    /* Storage can be disabled. Keep the choice in this tab. */
  }
  return typeof navigator !== "undefined" &&
    navigator.language?.startsWith("nl")
    ? "nl"
    : "en";
}

let active = initial();
export function language() {
  return active;
}
export function selectLanguage(next: string) {
  if (next !== "nl" && next !== "en") return;
  active = next;
  try {
    window.localStorage.setItem(preference, next);
  } catch {
    /* Memory only. */
  }
  for (const listener of listeners) listener();
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
export function useLanguage() {
  return useSyncExternalStore(subscribe, language, language);
}
export function say(en: string, nl: string) {
  return active === "nl" ? nl : en;
}
