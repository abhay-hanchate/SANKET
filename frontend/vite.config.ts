import path from 'path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  // host: true so tablets/phones on the same Wi-Fi can open the dev server
  server: {
    host: true,
    port: 5173,
    // backend (uvicorn, port 8000) behind the same origin: no CORS setup needed on tablets
    // /ws: live handshake updates (WebSocket), same backend
    proxy: {
      '/api': process.env.SANKET_API ?? 'http://127.0.0.1:8000',
      '/ws': { target: process.env.SANKET_API ?? 'http://127.0.0.1:8000', ws: true },
    },
  },
})
