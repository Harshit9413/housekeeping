import type { Metadata, Viewport } from 'next'
import type { ReactNode } from 'react'
import '../index.css'

export const metadata: Metadata = {
  title: 'Housekeeping',
  icons: '/icons/icon-192.png',
  manifest: '/manifest.webmanifest',
}
export const viewport: Viewport = { themeColor: '#1d4ed8' }

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
