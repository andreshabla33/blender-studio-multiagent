import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        configure: (proxy) => {
          proxy.on('error', () => {})
          proxy.on('proxyRes', (proxyRes) => {
            // Desactivar chunked transfer para evitar "Separator not found"
            delete proxyRes.headers['transfer-encoding']
          })
        },
      },
    },
  },
})
