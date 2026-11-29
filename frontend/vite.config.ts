import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// KAIRO_API cambia a dónde va el proxy de /api (por defecto, el backend en :8000)
const api = process.env.KAIRO_API ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: api, changeOrigin: true },
    },
  },
})
