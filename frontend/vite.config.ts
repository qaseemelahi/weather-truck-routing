import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // The page calls /api on its own origin, as it does when Django serves the built files.
  server: { proxy: { '/api': process.env.API_URL ?? 'http://localhost:8000' } },
  // MapLibre alone is about 1 MB minified. It is in its own chunk, fetched after the form.
  build: { chunkSizeWarningLimit: 1100 },
})
