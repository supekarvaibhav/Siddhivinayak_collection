/** @type {import('tailwindcss').Config} */
module.exports = {
  // Tell Tailwind to scan all Django templates and JS files for class names
  content: [
    "./app/templates/**/*.html",
    "./app/**/templates/**/*.html",
    "./app/static/js/**/*.js",
  ],

  theme: {
    extend: {
      colors: {
        brand:   { DEFAULT: '#D4638F', dark: '#B84872', light: '#E899B8' },
        accent:  { DEFAULT: '#C8956E' },
        rose:    { DEFAULT: '#F9E8EF' },
        blush:   { DEFAULT: '#FFF0F5' },
        surface: { DEFAULT: '#FDECE4' },
        muted:   { DEFAULT: '#8B7E82' },
      },
      fontFamily: {
        heading: ['Outfit', 'sans-serif'],
        body:    ['DM Sans', 'sans-serif'],
        serif:   ['Cormorant Garamond', 'serif'],
      },
      scale: {
        '108': '1.08',
      },
    },
  },

  plugins: [
    require('daisyui'),
  ],

  daisyui: {
    themes: [
      {
        // Custom DaisyUI theme that matches the site's design system
        siddhivinayak: {
          "primary":          "#D4638F",
          "primary-focus":    "#B84872",
          "primary-content":  "#ffffff",
          "secondary":        "#C8956E",
          "secondary-focus":  "#a87858",
          "secondary-content":"#ffffff",
          "accent":           "#C8956E",
          "accent-focus":     "#a87858",
          "accent-content":   "#ffffff",
          "neutral":          "#3D2B33",
          "neutral-focus":    "#2E1F26",
          "neutral-content":  "#ffffff",
          "base-100":         "#FDECE4",
          "base-200":         "#F9E8EF",
          "base-300":         "#FFF0F5",
          "base-content":     "#3D2B33",
          "info":             "#3abff8",
          "success":          "#36d399",
          "warning":          "#fbbd23",
          "error":            "#f87272",
          "--rounded-box":    "1rem",
          "--rounded-btn":    "0.5rem",
          "--rounded-badge":  "1.9rem",
          "--animation-btn":  "0.25s",
          "--animation-input":"0.2s",
          "--btn-focus-scale":"0.95",
        },
      },
    ],
    // Suppress DaisyUI logs during build
    logs: false,
  },
}
