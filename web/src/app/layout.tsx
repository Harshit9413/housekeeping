import type { Metadata, Viewport } from 'next'
import type { ReactNode } from 'react'
import { Plus_Jakarta_Sans } from 'next/font/google'
import '../index.css'

// Self-hosted at build time (no Google call from the phone), so the app still looks right offline.
// One font for all text: Figtree left gaps inside words on phones ("Ho tel").
const font = Plus_Jakarta_Sans({ subsets: ['latin'], variable: '--ff', display: 'swap' })

export const metadata: Metadata = {
  title: 'Housekeeping',
  icons: '/icons/icon-192.png',
  manifest: '/manifest.webmanifest',
}
export const viewport: Viewport = { themeColor: '#f4f8f7' }

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      <body>{children}</body>
    </html>
  )
}
