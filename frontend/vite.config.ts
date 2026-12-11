import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev: `npm run dev` proxies /api to the FastAPI backend (:8010 by default, VITE_API_PORT).
// Prod: `npm run build` → dist/, served by FastAPI from the same origin.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { '/api': `http://localhost:${process.env.VITE_API_PORT ?? '8010'}` } },
  build: { chunkSizeWarningLimit: 1200 },
})
