import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const backendHost = `127.0.0.1:${process.env.TEXTQL_BACKEND_PORT ?? '8000'}`

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: `http://${backendHost}`, changeOrigin: true },
      '/ws': { target: `ws://${backendHost}`, ws: true },
    },
  },
  build: {
    chunkSizeWarningLimit: 1500,
    // Two pages: the app and the Studio (pipeline replay)
    rollupOptions: { input: { main: path.resolve(import.meta.dirname, 'index.html'),
      studio: path.resolve(import.meta.dirname, 'studio.html') } },
  },
})
