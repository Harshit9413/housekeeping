'use client'
import dynamic from 'next/dynamic'
import '../../i18n'

// The guest page reads the room code from location.hash, so like the main app it runs only in the browser.
const Guest = dynamic(() => import('../../Guest'), { ssr: false })

export default function Page() {
  return <Guest />
}
