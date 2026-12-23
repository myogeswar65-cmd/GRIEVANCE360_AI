/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        civic: {
          navy: "#142B4A",
          deep: "#1D416B",
          accent: "#3976B9",
          cream: "#F7F3E9",
          card: "#FFFDF7",
          lightblue: "#EAF1F8",
        },
      },
      fontFamily: {
        sans: ["'Inter'", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
}
