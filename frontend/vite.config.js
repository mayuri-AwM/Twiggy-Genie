import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_")
  const proxy = { "/api": { target: env.VITE_API_URL || "http://localhost:8000", changeOrigin: true } }
  return { plugins: [react(), tailwindcss()], server: { proxy }, preview: { proxy } }
})
