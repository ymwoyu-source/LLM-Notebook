import { create } from "zustand";

export type Theme = "light" | "dark" | "system";

const KEY = "ln_theme";

function systemPrefersDark(): boolean {
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

function resolveDark(theme: Theme): boolean {
  if (theme === "system") return systemPrefersDark();
  return theme === "dark";
}

function apply(theme: Theme): void {
  const dark = resolveDark(theme);
  document.documentElement.classList.toggle("dark", dark);
}

interface ThemeState {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  init: () => void;
}

export const useThemeStore = create<ThemeState>((set) => ({
  theme: (localStorage.getItem(KEY) as Theme) || "system",
  setTheme(theme) {
    localStorage.setItem(KEY, theme);
    apply(theme);
    set({ theme });
  },
  init() {
    const theme = (localStorage.getItem(KEY) as Theme) || "system";
    apply(theme);
    set({ theme });
    if (theme === "system") {
      window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener("change", () => {
        if (useThemeStore.getState().theme === "system") apply("system");
      });
    }
  },
}));
