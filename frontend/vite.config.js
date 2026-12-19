import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Keep the development origin on the backend CORS allowlist.
  server: { port: 5173, strictPort: true },
})
