import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'

// In dev the browser talks only to this server; /api is passed on to the API (D-018).
// Inside docker compose the API is http://api:8000; on your own machine set API_URL.
const api = process.env.API_URL ?? 'http://api:8000'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      // "prompt" (the default): a new version waits until the user taps Reload.
      manifest: {
        name: 'Housekeeping',
        short_name: 'Housekeeping',
        description: 'Hotel housekeeping: rooms, tasks and status.',
        theme_color: '#1d4ed8',
        background_color: '#ffffff',
        display: 'standalone',
        icons: [
          { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
        ],
      },
      workbox: { navigateFallbackDenylist: [/^\/api\//] },
    }),
  ],
  server: { host: '0.0.0.0', proxy: { '/api': { target: api } } },
})
