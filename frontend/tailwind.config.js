/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      keyframes: {
        float: { "0%, 100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
      },
      animation: { float: "float 4s ease-in-out infinite" },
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
        medical: {
          emergency: "#DC2626",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        heading: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(11,31,51,0.04), 0 4px 16px rgba(11,31,51,0.06)",
        lift: "0 2px 4px rgba(11,31,51,0.04), 0 12px 32px rgba(11,31,51,0.10)",
      },
    },
  },
  plugins: [],
};
