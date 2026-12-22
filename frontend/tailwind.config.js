/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        parchment: '#F5EFE6',
        card: '#FCF9F3',
        sand: '#EFE7DA',
        borderline: '#E2D9C8',
        ink: '#1B1917',
        umber: '#5C554C',
        alpha: {
          DEFAULT: '#2451D1',
          soft: '#E8EEFF',
        },
        beta: {
          DEFAULT: '#0F766E',
          soft: '#E3F5F1',
        },
        gamma: {
          DEFAULT: '#D94B2B',
          soft: '#FDECE7',
        },
        marigold: '#D9820B',
        plum: '#7C3AED',
        crimson: '#C81E4B',
      },
      fontFamily: {
        display: ['"Fraunces"', 'Georgia', 'serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}
