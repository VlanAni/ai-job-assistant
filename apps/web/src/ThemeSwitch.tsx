import {useState} from "react";

import {demoStorage} from "./data/demo-storage";

const themeKey = "kiko.theme";

export function initializeTheme() {
  document.documentElement.dataset.theme = demoStorage.getItem(themeKey) === "dark" ? "dark" : "light";
}

export function ThemeSwitch() {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === "dark");

  function switchTheme() {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    demoStorage.setItem(themeKey, next);
    setDark(next === "dark");
  }

  return (
    <button
      type="button"
      className="theme-switch"
      role="switch"
      aria-label="Тёмная тема"
      aria-checked={dark}
      onClick={switchTheme}
    >
      <span className="theme-sun" aria-hidden="true">☀</span>
      <span className="theme-moon" aria-hidden="true">☾</span>
    </button>
  );
}
