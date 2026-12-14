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
  const [hotel] = useState(phoneHotel) // read the setup link once, not on every render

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
  else if (me) screen = <RoleHome me={me} onLogout={() => { setMe(null); setEmail(false) }} />
  else if (hotel && !email) screen = <PinLogin hotel={hotel} onLogin={setMe} onEmail={() => setEmail(true)} />
  else screen = <Login onLogin={setMe} onBack={hotel ? () => setEmail(false) : undefined} />

  return (
    <>
      <UpdateBar />
      <div className="blob -top-20 -left-20 size-80 bg-indigo-400" aria-hidden />
      <div className="blob top-1/3 -right-24 size-96 bg-fuchsia-300 [animation-delay:-5s]" aria-hidden />
      <header className="sticky top-0 z-10 border-b border-white/40 bg-gradient-to-r from-indigo-700 via-violet-700 to-fuchsia-700 text-white shadow-lg">
        <p className="mx-auto flex max-w-5xl items-center gap-2 px-4 py-3 text-lg font-bold tracking-wide">
          <span className="grid size-9 place-items-center rounded-xl bg-white/20 text-xl ring-1 ring-white/40" aria-hidden>✦</span>
          {t('app.name')}
        </p>
      </header>
      <main className={`mx-auto animate-rise p-4 ${me && ['manager', 'supervisor', 'front_desk', 'admin'].includes(me.role) ? 'max-w-5xl' : 'max-w-md'}`}>{screen}</main>
    </>
  )
}
