import type { Metadata } from 'next'
import { GalleryPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Gallery' }

export default function Page() {
  return <GalleryPage />
}
