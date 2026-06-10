import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // バックエンド(FastAPI, :8000)へAPIをプロキシ
      '/api': 'http://localhost:8000',
    },
  },
})
