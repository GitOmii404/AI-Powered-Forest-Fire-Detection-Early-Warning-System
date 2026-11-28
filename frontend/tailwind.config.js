/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        "on-tertiary": "#27313f",
        "surface-variant": "#323533",
        "outline-variant": "#404944",
        "secondary": "#c0c6db",
        "surface-container": "#1d201e",
        "on-primary-fixed": "#002117",
        "surface-container-high": "#272b29",
        "on-secondary-container": "#aeb5c9",
        "primary-fixed-dim": "#95d3ba",
        "background": "#111412",
        "secondary-container": "#404758",
        "primary-fixed": "#b0f0d6",
        "on-error": "#690005",
        "surface-bright": "#373a38",
        "on-background": "#e1e3e0",
        "on-surface-variant": "#bfc9c3",
        "secondary-fixed": "#dce2f7",
        "on-tertiary-container": "#a8b2c4",
        "on-secondary": "#293040",
        "surface-container-lowest": "#0c0f0d",
        "on-secondary-fixed": "#141b2b",
        "outline": "#89938d",
        "tertiary-fixed-dim": "#bdc7d9",
        "surface-container-highest": "#323533",
        "error-container": "#93000a",
        "inverse-surface": "#e1e3e0",
        "tertiary-container": "#3b4554",
        "on-primary-container": "#80bea6",
        "on-primary": "#003829",
        "tertiary-fixed": "#d9e3f6",
        "surface-dim": "#111412",
        "inverse-on-surface": "#2e312f",
        "on-primary-fixed-variant": "#0b513d",
        "on-tertiary-fixed": "#121c2a",
        "surface-tint": "#95d3ba",
        "primary-container": "#064e3b",
        "inverse-primary": "#2b6954",
        "tertiary": "#bdc7d9",
        "on-surface": "#e1e3e0",
        "error": "#ffb4ab",
        "surface-container-low": "#191c1b",
        "primary": "#95d3ba",
        "on-error-container": "#ffdad6",
        "secondary-fixed-dim": "#c0c6db",
        "surface": "#111412"
      },
      borderRadius: {
        "DEFAULT": "0.125rem",
        "lg": "0.25rem",
        "xl": "0.5rem",
        "full": "0.75rem"
      },
      spacing: {
        "component-gap-md": "16px",
        "unit": "4px",
        "component-gap-sm": "8px",
        "container-margin": "24px",
        "section-gap": "32px",
        "gutter": "16px"
      },
      fontFamily: {
        sans: ["Inter", "sans-serif"],
        mono: ["Geist", "monospace"]
      }
    },
  },
  plugins: [],
}
