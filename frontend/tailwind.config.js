/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        blender: {
          bg: '#1D1D1D',
          surface: '#2D2D2D',
          border: '#3D3D3D',
          hover: '#404040',
          accent: '#4B7BEC',
          text: '#E0E0E0',
          muted: '#888888',
          success: '#4CAF50',
          warning: '#FF9800',
          error: '#F44336',
        },
      },
    },
  },
  plugins: [],
}
