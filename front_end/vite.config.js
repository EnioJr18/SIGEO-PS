import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath, URL } from 'node:url'

const root = fileURLToPath(new URL('.', import.meta.url))

export function validateProductionApiUrl(value) {
  let url
  try {
    url = new URL(value?.trim())
  } catch {
    throw new Error('Defina VITE_API_URL com a URL HTTPS da API antes de gerar o build.')
  }
  if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash ||
      url.pathname.replace(/\/$/, '') !== '/api' ||
      ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname.replace(/\.$/, ''))) {
    throw new Error('VITE_API_URL precisa usar HTTPS, terminar em /api e não conter loopback, credenciais, consulta ou fragmento.')
  }
}

export default defineConfig(({ command, mode }) => {
  if (command === 'build') {
    validateProductionApiUrl(loadEnv(mode, root, 'VITE_').VITE_API_URL)
  }
  return {
    root,
    plugins: [react()],
    server: {
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  }
})
