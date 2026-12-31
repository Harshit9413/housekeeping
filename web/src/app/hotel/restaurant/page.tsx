import type { Metadata } from 'next'
import { RestaurantPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Restaurant' }

export default function Page() {
  return <RestaurantPage />
}
