/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'Inter',
          'ui-sans-serif',
          'system-ui',
          '-apple-system',
          'BlinkMacSystemFont',
          '"Segoe UI"',
          'Roboto',
          'sans-serif',
        ],
        mono: [
          '"JetBrains Mono"',
          'ui-monospace',
          'SFMono-Regular',
          'Menlo',
          'Monaco',
          'Consolas',
          'monospace',
        ],
      },
      colors: {
        canvas: '#0a0b0d',
        panel: {
          DEFAULT: '#111215',
          subtle: '#141519',
          elevated: '#17191e',
          hover: '#1b1d22',
        },
        hairline: {
          subtle: '#1b1d22',
          DEFAULT: '#22242b',
          strong: '#2c2f38',
        },
        brand: {
          50: '#edf4ff',
          100: '#dbe8fe',
          200: '#bfd7fe',
          300: '#93bffc',
          400: '#60a0f8',
          500: '#3b82f6',
          600: '#2563eb',
          700: '#1d4ed8',
          800: '#1e40af',
          900: '#172554',
          950: '#0b1329',
        },
      },
    },
  },
  plugins: [],
}
