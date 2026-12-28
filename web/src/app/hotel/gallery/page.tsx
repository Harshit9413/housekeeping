import type { Metadata } from 'next'
import { GalleryPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Gallery | Luxury Hotel' }

export default function Page() {
  return <GalleryPage />
}
