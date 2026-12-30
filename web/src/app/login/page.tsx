'use client'
import dynamic from 'next/dynamic'
import '../../i18n'

// D-029: the app runs only in the browser (it reads the setup link, localStorage and the login cookie),
// so nothing is drawn at build time. The screens themselves are unchanged from the Vite version.
const App = dynamic(() => import('../../App'), { ssr: false })

export default function Page() {
  return <App />
}
