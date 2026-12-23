import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The dev server forwards API and media requests to Django,
// so the browser sees one origin and no CORS setup is needed.
const django = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': django,
      '/media': django,
    },
  },
})
