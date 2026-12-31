import type { Metadata } from 'next'
import { ContactPage } from '../../../HotelPages'

export const metadata: Metadata = { title: 'Contact' }

export default function Page() {
  return <ContactPage />
}
