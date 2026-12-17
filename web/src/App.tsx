import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Me } from './api'
import Login from './Login'
import PinLogin, { phoneHotel } from './PinLogin'
import RoleHome from './RoleHome'
import UpdateBar from './UpdateBar'

export default function App() {
  const { t } = useTranslation()
  // undefined = still asking the server; null = not logged in.
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [email, setEmail] = useState(false) // a manager can still use email on a set-up phone
  const [hotel, setHotel] = useState(phoneHotel) // read the setup link once, not on every render

  useEffect(() => {
    // Tidy the saved setup link out of the address bar. Not during render: Next.js turns replaceState into a router update.
    const url = new URL(location.href)
    if (hotel && url.searchParams.get('hotel') === hotel) {
      url.searchParams.delete('hotel')
      history.replaceState(null, '', url)
    }
    // The login cookie is httponly, so only the server can say who we are (a refresh keeps the login).
    api<Me>('/auth/me').then(setMe, () => setMe(null))
  }, [hotel])

  let screen
  if (me === undefined) screen = (
    <p className="flex items-center gap-3 p-6 text-lg" role="status">
      <span className="size-6 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" aria-hidden />{t('app.loading')}
    </p>
  )
  else if (me) screen = <RoleHome me={me} onLogout={() => { setMe(null); setEmail(false); setHotel(phoneHotel()) }} />
  else if (hotel && !email) screen = <PinLogin hotel={hotel} onLogin={setMe} onEmail={() => setEmail(true)} />
  else screen = <Login onLogin={setMe} onBack={hotel ? () => setEmail(false) : undefined} />

  return (
    <>
      <UpdateBar />
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/90 backdrop-blur-md">
        <p className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2.5">
          {/* A hotel desk bell: the app's logo. */}
          <span className="grid size-10 animate-pop place-items-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-brand-100" aria-hidden>
            <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 17a8 8 0 0 1 16 0" /><path d="M2 20h20" /><path d="M12 9V6" /><path d="M10 6h4" />
            </svg>
          </span>
          <span className="font-display text-xl font-extrabold tracking-tight text-stone-800 sm:text-2xl">{t('app.name')}</span>
        </p>
      </header>
      <main className={`mx-auto animate-rise p-4 sm:p-6 ${me && ['manager', 'supervisor', 'front_desk', 'admin'].includes(me.role) ? 'max-w-6xl' : 'max-w-md'}`}>{screen}</main>
    </>
  )
}
