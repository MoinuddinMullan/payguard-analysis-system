import forms from '@tailwindcss/forms'
import containerQueries from '@tailwindcss/container-queries'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: '#78A69A',
        'primary-deep': '#243B3A',
        surface: '#F4F6F3',
        card: '#FFFFFF',
        'text-primary': '#34413F',
        'text-secondary': '#5B6762',
        'text-muted': '#7D8984',
        'border-subtle': '#E5EAE5',
      },
    },
  },
  plugins: [forms, containerQueries],
}
