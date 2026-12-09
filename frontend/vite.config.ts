import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Développement : /api est relayé vers l'API (uvicorn src.api.main:app --env-file .env). Pas de CORS côté API.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': process.env.API_URL || 'http://127.0.0.1:8000' } },
  test: { environment: 'node' },
})
