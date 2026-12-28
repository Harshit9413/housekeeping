import type { Metadata } from 'next'
import { BookingPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'My booking | Luxury Hotel', robots: 'noindex' }

export default function Page() {
  return <BookingPage />
}
