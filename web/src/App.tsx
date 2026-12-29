import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Me } from './api'
import Login from './Login'
import PickPerson, { type Person } from './PickPerson'
import PinLogin, { phoneHotel } from './PinLogin'
import RoleHome from './RoleHome'
import UpdateBar from './UpdateBar'

/** A hotel desk bell: the app's logo. */
function Bell() {
  return (
  <span className="grid size-10 animate-pop place-items-center rounded-xl bg-brand-50 text-brand-600 ring-1 ring-brand-100" aria-hidden>
    <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 17a8 8 0 0 1 16 0" /><path d="M2 20h20" /><path d="M12 9V6" /><path d="M10 6h4" />
    </svg>
  </span>
  )
}

export default function App() {
  const { t } = useTranslation()
  // undefined = still asking the server; null = not logged in.
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [people, setPeople] = useState<Person[]>([]) // not empty = logins are off (HK_NO_LOGIN): tap a name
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
    // Names first, so the login form never flashes up when logins are off.
    api<Person[]>('/auth/people').then(setPeople, () => {})
      .then(() => api<Me>('/auth/me')).then(setMe, () => setMe(null))
  }, [hotel])

  // Tells CSS where the pointer is inside a panel or card (index.css does the light, tilt and depth). Off for less motion.
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const move = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse') return
      const photo = document.querySelector<HTMLElement>('.login-photo') // it drifts, and light falls where the mouse is
      photo?.style.setProperty('--at', `${e.clientX}px ${e.clientY}px`)
      photo?.style.setProperty('--drift', `${(0.5 - e.clientX / innerWidth) * 28}px ${(0.5 - e.clientY / innerHeight) * 18}px`)
      photo?.style.setProperty('--seen', '1')
      const el = (e.target as Element).closest<HTMLElement>('.stage, .card, .tilt')
      if (!el) return
      const r = el.getBoundingClientRect()
      const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height
      el.style.setProperty('--x', String(x * 2 - 1))
      el.style.setProperty('--y', String(y * 2 - 1))
      el.style.setProperty('--mx', `${x * 100}%`)
      el.style.setProperty('--my', `${y * 100}%`)
    }
    document.addEventListener('pointermove', move, { passive: true })
    return () => document.removeEventListener('pointermove', move)
  }, [])

  let screen
  if (me === undefined) screen = (
    <p className="flex items-center gap-3 p-6 text-lg" role="status">
      <span className="size-6 animate-spin rounded-full border-4 border-brand-200 border-t-brand-600" aria-hidden />{t('app.loading')}
    </p>
  )
  else if (me) screen = (
    <RoleHome me={me} open={people.length > 0} onLogout={() => {
      setMe(null); setEmail(false); setHotel(phoneHotel())
      if (people.length) api<Person[]>('/auth/people').then(setPeople, () => {}) // Admin may have added someone
    }} />
  )
  else if (people.length) screen = <PickPerson people={people} onPick={setMe} />
  else if (hotel && !email) screen = <PinLogin hotel={hotel} onLogin={setMe} onEmail={() => setEmail(true)} />
  else screen = <Login onLogin={setMe} onBack={hotel ? () => setEmail(false) : undefined} />

  // Logged out: a hotel photo over the whole page with the form in a white box, the same for names, PIN and email.
  if (me === null) return (
    <>
      <UpdateBar />
      <div className="login-photo grid min-h-dvh max-lg:grid-rows-[auto_1fr] lg:grid-cols-2">
        <header className="flex flex-col justify-between gap-10 p-5 text-white sm:p-8 lg:sticky lg:top-0 lg:h-dvh lg:p-12">
          <p className="flex items-center gap-3 font-display text-xl font-extrabold tracking-tight sm:text-2xl"><Bell />{t('app.name')}</p>
          <div className="max-w-md space-y-2">
            <p className="font-display text-2xl font-extrabold tracking-tight sm:text-3xl lg:text-5xl">{t('login.photoTitle')}</p>
            <p className="lg:text-xl">{t('login.photoText')}</p>
          </div>
        </header>
        <main className="mx-auto w-full max-w-xl animate-rise p-4 sm:p-8 lg:self-center"><div className="rounded-3xl bg-white p-5 shadow-2xl sm:p-8">{screen}</div></main>
      </div>
    </>
  )

  const shift = me?.role === 'manager' ? 'md:pl-28' : ['supervisor', 'front_desk'].includes(me?.role ?? '') ? 'md:pl-56' : '' // room for the side menu
  return (
    <div className={shift}>
      <UpdateBar />
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/90 backdrop-blur-md">
        <p className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-2.5 sm:px-6">
          <Bell />
          <span className="font-display text-xl font-extrabold tracking-tight text-stone-800 sm:text-2xl">{t('app.name')}</span>
          {me && <span className="ml-auto hidden rounded-full bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 sm:block">{me.hotel_name}</span>}
        </p>
      </header>
      <div id="side" />
      <main className={`mx-auto animate-rise p-4 sm:p-6 ${me && ['manager', 'supervisor', 'front_desk', 'admin'].includes(me.role) ? 'max-w-7xl' : 'max-w-md'}`}>{screen}</main>
    </div>
  )
}
