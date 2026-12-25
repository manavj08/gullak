/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './templates/**/*.html',
    './*/templates/**/*.html',
    './*/forms.py',
    './*/views.py',
    './static/js/**/*.js',
  ],
  theme: {
    extend: {
      colors: {
        // A ledger read at night: deep ink paper, marigold for the things
        // you choose to do, mint and chili for money moving in and out.
        ink: {
          900: '#0E1116',
          800: '#151A22',
          700: '#1E2530',
          600: '#2A3341',
        },
        paper: '#EAE7E0',
        muted: '#8C93A0',
        marigold: {
          DEFAULT: '#F5A524',
          dark: '#C9820F',
          soft: 'rgba(245,165,36,0.12)',
        },
        mint: '#3FBF9F',
        chili: '#F2584B',
      },
      fontFamily: {
        display: ['Fraunces', 'Georgia', 'serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 0 0 rgba(255,255,255,0.03) inset, 0 8px 24px -12px rgba(0,0,0,0.6)',
      },
      keyframes: {
        'rise-in': {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      animation: {
        'rise-in': 'rise-in 0.32s cubic-bezier(0.22, 1, 0.36, 1) both',
      },
    },
  },
  plugins: [],
};
