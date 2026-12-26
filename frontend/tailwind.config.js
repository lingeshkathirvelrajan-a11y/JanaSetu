/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // JanaSetu Civic Design System Tokens
        navy: {
          50: '#f0f4f8',
          100: '#d9e2ec',
          200: '#bcccdc',
          300: '#9fb3c8',
          400: '#627d98',
          500: '#334e68',
          600: '#243b53',
          700: '#1b2e44',
          800: '#122236',
          900: '#0b1726',
        },
        saffron: {
          50: '#fff8ec',
          100: '#feecd0',
          200: '#fcd59a',
          300: '#f9ba5c',
          400: '#e89122',
          500: '#c96f10',
          600: '#a3540a',
          700: '#7f3f0c',
        },
        civicteal: {
          50: '#eefaf7',
          100: '#d3f2ea',
          500: '#0f766e',
          600: '#0d5e58',
          700: '#0a4a45',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          'Noto Sans Devanagari',
          'Noto Sans Tamil',
          'system-ui',
          '-apple-system',
          'Segoe UI',
          'sans-serif',
        ],
      },
      boxShadow: {
        card: '0 1px 3px rgba(11, 23, 38, 0.06), 0 1px 2px rgba(11, 23, 38, 0.04)',
        elevated: '0 10px 28px -12px rgba(11, 23, 38, 0.16)',
      },
    },
  },
  plugins: [],
};
