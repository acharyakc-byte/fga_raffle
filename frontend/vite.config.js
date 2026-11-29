import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// /api calls are proxied to the FastAPI server in dev
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
