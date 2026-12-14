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
      <span className="size-6 animate-spin rounded-full border-4 border-indigo-200 border-t-indigo-600" aria-hidden />{t('app.loading')}
    </p>
  )
  else if (me) screen = <RoleHome me={me} onLogout={() => { setMe(null); setEmail(false); setHotel(phoneHotel()) }} />
  else if (hotel && !email) screen = <PinLogin hotel={hotel} onLogin={setMe} onEmail={() => setEmail(true)} />
  else screen = <Login onLogin={setMe} onBack={hotel ? () => setEmail(false) : undefined} />

  return (
    <>
      <UpdateBar />
      <div className="blob -top-24 -left-24 size-80 bg-indigo-300" aria-hidden />
      <header className="sticky top-0 z-10 bg-indigo-950 text-white shadow-md">
        <p className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-2.5 font-bold tracking-wide">
          <span className="grid size-8 place-items-center rounded-lg bg-indigo-500 text-lg" aria-hidden>✦</span>
          {t('app.name')}
        </p>
      </header>
      <main className={`mx-auto animate-rise p-4 sm:p-6 ${me && ['manager', 'supervisor', 'front_desk', 'admin'].includes(me.role) ? 'max-w-6xl' : 'max-w-md'}`}>{screen}</main>
    </>
  )
}
