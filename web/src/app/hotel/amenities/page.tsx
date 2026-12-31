import type { Metadata } from 'next'
import { AmenitiesPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Amenities' }

export default function Page() {
  return <AmenitiesPage />
}
