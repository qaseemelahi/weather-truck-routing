import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // MapLibre alone is about 1 MB minified. It is in its own chunk, fetched after the form.
  build: { chunkSizeWarningLimit: 1100 },
})
