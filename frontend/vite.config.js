import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const flask = 'http://127.0.0.1:5000'
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '^/(login|register|logout|profile|chat|feedback|health|ready)$': flask,
      '/api/': flask,
      '/admin/': {
        target: flask,
        // Direct navigation belongs to React Router. Admin writes go to Flask.
        bypass(req) {
          if (req.method === 'GET' && req.headers.accept?.includes('text/html')) return '/index.html'
        },
      },
    },
  },
})
