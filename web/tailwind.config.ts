import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        paper: {
          DEFAULT: "var(--paper)",
          raised: "var(--paper-raised)",
          sunken: "var(--paper-sunken)",
        },
        ink: {
          DEFAULT: "var(--ink)",
          muted: "var(--ink-muted)",
          faint: "var(--ink-faint)",
        },
        // The single accent voice: gold leaf. `brand` kept as an alias so
        // existing class names map onto the kinpaku ink without a sweep.
        kinpaku: {
          DEFAULT: "var(--kinpaku)",
          ink: "var(--kinpaku-ink)",
          deep: "var(--kinpaku-deep)",
        },
        brand: { DEFAULT: "var(--kinpaku-ink)", soft: "var(--kinpaku)" },
        patina: {
          DEFAULT: "var(--patina)",
          deep: "var(--patina-deep)",
        },
        rule: "var(--rule)",
      },
      fontFamily: {
        sans: ["var(--font-albert)", "Avenir Next", "Helvetica Neue", "system-ui", "sans-serif"],
        serif: ["var(--font-cormorant)", "Georgia", "serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SF Mono", "JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
