/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      keyframes: {
        float: { "0%, 100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
        blob: {
          "0%, 100%": { transform: "translate(0, 0) scale(1)" },
          "33%": { transform: "translate(30px, -40px) scale(1.08)" },
          "66%": { transform: "translate(-25px, 20px) scale(0.95)" },
        },
        "fade-up": { from: { opacity: "0", transform: "translateY(12px)" }, to: { opacity: "1", transform: "translateY(0)" } },
        shimmer: { from: { backgroundPosition: "200% 0" }, to: { backgroundPosition: "-200% 0" } },
      },
      animation: {
        float: "float 4s ease-in-out infinite",
        blob: "blob 14s ease-in-out infinite",
        "fade-up": "fade-up 0.6s cubic-bezier(0.22, 1, 0.36, 1) both",
        shimmer: "shimmer 6s linear infinite",
      },
      colors: {
        // Primary clinical teal — trust, hygiene, calm (WCAG AA on white from 600 up)
        brand: {
          50: "#EFF8F9",
          100: "#D6EEF1",
          200: "#AEDDE3",
          300: "#76C3CD",
          400: "#3BA3B2",
          500: "#178696",
          600: "#0B6E7C",
          700: "#0A5865",
          800: "#0C4752",
          900: "#0D3B44",
        },
        // Deep navy for headings, dark bands and footer
        ink: {
          50: "#F4F7FA",
          100: "#E6ECF2",
          600: "#3B4F66",
          700: "#24374D",
          800: "#152A40",
          900: "#0B1F33",
          950: "#071526",
        },
        // Accents used only in gradients and highlights
        mint: { 100: "#D5F7EE", 300: "#7FE3C9", 400: "#3FD0AE", 500: "#14B892" },
        lilac: { 100: "#ECE9FE", 300: "#C4B8FD", 400: "#A391FB", 500: "#8670F5" },
        medical: {
          emergency: "#DC2626",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        heading: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        // Elegant serif for big display headlines (Pinterest-style editorial look)
        display: ["Fraunces", "Georgia", "serif"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(11,31,51,0.04), 0 4px 16px rgba(11,31,51,0.06)",
        lift: "0 2px 4px rgba(11,31,51,0.04), 0 12px 32px rgba(11,31,51,0.10)",
        glass: "0 1px 0 rgba(255,255,255,0.6) inset, 0 8px 32px rgba(11,31,51,0.08)",
        glow: "0 8px 24px -6px rgba(11,110,124,0.45)",
      },
    },
  },
  plugins: [],
};
