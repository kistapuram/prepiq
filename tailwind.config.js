/** PrepIQ design tokens. Rebuild the stylesheet with: npm run build:css */
module.exports = {
  content: ["./app/templates/**/*.html", "./app/static/js/**/*.js"],
  // Component classes whose names are assembled at render time (e.g. "badge-" + tone).
  safelist: [
    "badge-brand", "badge-success", "badge-warning", "badge-danger",
    "tone-success", "tone-warning", "tone-danger", "tone-muted", "tone-brand",
    "alert-info", "alert-success", "alert-warning", "alert-error",
    "chip-success", "chip-danger",
  ],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#07080c", 900: "#0b0d13", 850: "#10121a", 800: "#151824", 700: "#1d2130", 600: "#2a2f42" },
        line: "rgba(255,255,255,0.08)",
        brand: { 300: "#b9afff", 400: "#9584ff", 500: "#7462ff", 600: "#5d49f2" },
        aqua: "#3ddbd9",
        lime: "#c8f560",
        fg: "#eceef6",
        muted: "#959cb3",
        subtle: "#6b7289",
        success: "#3ddc97",
        warning: "#f7b955",
        danger: "#ff6b7a",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "Cascadia Code", "Consolas", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
      borderRadius: { xl: "0.875rem", "2xl": "1.125rem", "3xl": "1.5rem" },
      boxShadow: {
        card: "0 1px 0 0 rgba(255,255,255,0.04) inset, 0 12px 32px -16px rgba(0,0,0,0.6)",
        glow: "0 0 0 1px rgba(116,98,255,0.35), 0 12px 40px -12px rgba(116,98,255,0.55)",
        pop: "0 24px 64px -20px rgba(0,0,0,0.75)",
      },
      transitionTimingFunction: { spring: "cubic-bezier(0.22, 1, 0.36, 1)" },
      keyframes: {
        shimmer: { "100%": { transform: "translateX(100%)" } },
        "pulse-dot": { "0%,100%": { opacity: "1" }, "50%": { opacity: "0.35" } },
      },
      animation: {
        shimmer: "shimmer 1.6s infinite",
        "pulse-dot": "pulse-dot 1.4s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
