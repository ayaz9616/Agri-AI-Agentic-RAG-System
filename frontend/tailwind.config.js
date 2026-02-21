export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['GT America', 'system-ui', 'sans-serif'],
      },
      colors: {
        primary: '#22c55e',
        secondary: '#16a34a',
      }
    },
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
}
