import { PHASE_DEVELOPMENT_SERVER } from 'next/constants.js'

// D-029. Dev (`next dev`, what docker compose runs): the browser talks only to this server and /api is passed on
// to the API (D-018), so the httponly login cookie stays on one address. Inside compose the API is http://api:8000;
// on your own machine set API_URL.
// Build (`next build`): plain files in out/ (static export), no Node server needed; the API must be served on the same address.
export default (phase) =>
  phase === PHASE_DEVELOPMENT_SERVER
    ? {
        // phones on your local network (HK_WEB_BIND), and an ngrok link
        allowedDevOrigins: ['127.0.0.1', '192.168.*.*', '10.*.*.*', '*.ngrok-free.dev', '*.ngrok-free.app'],
        devIndicators: false, // the small "N" badge sat on top of the phone's Finish button; error pop-ups still show
        async rewrites() {
          return [{ source: '/api/:path*', destination: `${process.env.API_URL ?? 'http://api:8000'}/api/:path*` }]
        },
      }
    : { output: 'export', trailingSlash: true }
