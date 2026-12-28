import type { Metadata } from 'next'
import { RoomsPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Rooms | Luxury Hotel' }

export default function Page() {
  return <RoomsPage />
}
