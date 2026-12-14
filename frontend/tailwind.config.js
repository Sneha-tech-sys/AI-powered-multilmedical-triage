/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        medical: {
          rose: "#E11D6C",
          "rose-dark": "#BE185D",
          "rose-light": "#FDF2F6",
          "rose-soft": "#FFF5F8",
          "rose-border": "#F5D0E0",
          teal: "#E11D6C",
          "teal-dark": "#BE185D",
          "teal-light": "#FCE7F3",
          emergency: "#DC2626",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "Poppins", "system-ui", "sans-serif"],
        heading: ["Poppins", '"Plus Jakarta Sans"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
