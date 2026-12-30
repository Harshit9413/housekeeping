import type { Metadata } from 'next'
import { NotFoundPage } from '../HotelPages'

export const metadata: Metadata = { title: 'Page not found | Luxury Hotel' }

// Every wrong address, /hotel/abc or /abc. Still answers 404.
export default function NotFound() {
  return <NotFoundPage />
}
