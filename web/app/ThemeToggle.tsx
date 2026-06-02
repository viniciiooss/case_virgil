"use client";

import { useEffect, useState } from "react";

// Toggles `light` / `dark` on <html> and persists the choice. The initial class
// is set by the inline script in layout.tsx, so this only mirrors + flips it.
export function ThemeToggle({ className = "" }: { className?: string }) {
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    setTheme(document.documentElement.classList.contains("dark") ? "dark" : "light");
  }, []);

  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    const root = document.documentElement;
    root.classList.remove("light", "dark");
    root.classList.add(next);
    try { localStorage.setItem("vigil-theme", next); } catch {}
    setTheme(next);
  };

  // Render a stable, theme-agnostic placeholder until mounted to avoid a
  // hydration mismatch (server can't know the resolved theme).
  const label = !mounted ? "Alternar tema" : theme === "dark" ? "Tema claro" : "Tema escuro";
  const glyph = !mounted ? "◐" : theme === "dark" ? "☀" : "☾";

  return (
    <button onClick={toggle} aria-label={label} title={label}
      className={`inline-flex h-8 w-8 items-center justify-center rounded-md border border-rule text-sm text-ink-muted transition hover:bg-paper-sunken hover:text-ink ${className}`}>
      <span aria-hidden="true" suppressHydrationWarning>{glyph}</span>
    </button>
  );
}
