import type { Metadata } from 'next'
import { BookingPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'My booking', robots: 'noindex' }

export default function Page() {
  return <BookingPage />
}
