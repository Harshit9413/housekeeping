import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, LOGIN_ENDED, saveTabToken, tabToken, type Me } from './api'
import Login from './Login'
import { isPageOf, PAGES, ROLE_PATH } from './pages'
import { usePath } from './usePage'
import PickPerson, { type Person } from './PickPerson'
import PinLogin, { phoneHotel } from './PinLogin'
import RoleHome from './RoleHome'
import Signup from './Signup'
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
  const [people, setPeople] = useState<Person[]>([]) // not empty = the names screen is on (HK_NO_LOGIN)
  const [who, setWho] = useState<Person>() // the name chosen on the names screen
  const [email, setEmail] = useState(false) // a manager can still use email on a set-up phone
  const [at] = usePath()
  const signup = at === 'signup'
  const [hotel, setHotel] = useState(phoneHotel) // opened with the staff phone link
  // Someone logged in never sees the login on the main address or /login: RoleHome opens their start page.
  // Only "Log in as someone else" (/login?other, on another role's page) shows it to them.
  const atLogin = (at === undefined || at === 'login') && !phoneHotel()
  const other = !!me && atLogin && new URLSearchParams(location.search).has('other')
  useEffect(() => { if (me) { setWho(undefined); setEmail(false) } }, [at]) // eslint-disable-line react-hooks/exhaustive-deps
  /** Opens the page asked for before the login (`next`, only one of this role's pages), or the start page. */
  const loggedIn = (is: Me) => {
    const mine = ROLE_PATH[is.role], next = new URLSearchParams(location.search).get('next') ?? ''
    if (atLogin) history.pushState(null, '', isPageOf(mine, next) ? next : `/${mine}`)
    setMe(is)
  }

  useEffect(() => {
    // The login cookie is httponly, so only the server can say who we are (a refresh keeps the login).
    // Names first, so the login form never flashes up when logins are off.
    api<Person[]>('/auth/people').then(setPeople, () => {})
      .then(() => api<Me>('/auth/me')).catch((e) => {
        // This tab's own login has ended, but the browser may hold a newer one (logged in again in another tab): use that.
        if (!(e instanceof ApiError && e.status === 401 && tabToken())) throw e
        saveTabToken(null)
        return api<Me>('/auth/me')
      }).then(setMe, () => setMe(null))
  }, [])

  // Logged out on a staff page: the login has its own address, and `next` brings the person back to the page they asked for.
  useEffect(() => {
    // location, not `at`: right after a log out `at` is still the old page
    if (me === null && location.pathname.split('/')[1] in PAGES) history.replaceState(null, '', `/login?next=${encodeURIComponent(location.pathname)}`)
  }, [me, at])

  // The login ended while a page was open (time is over, logged out elsewhere, turned off): leave the page.
  // No answer from the server is not a log out. Someone else's login in this browser never takes over an open page.
  const now = useRef(me)
  now.current = me
  useEffect(() => {
    let busy = false
    const check = async () => {
      const was = now.current
      if (!was || busy) return
      busy = true
      const ended = (e: unknown) => { if (e instanceof ApiError && e.status === 401) return null; throw e }
      try {
        let is = await api<Me>('/auth/me').catch(ended)
        if (!is && tabToken()) { saveTabToken(null); is = await api<Me>('/auth/me').catch(ended) }
        if (is?.user_id !== was.user_id) loggedOut(was)
      } catch { /* no network: stay */ } finally { busy = false }
    }
    window.addEventListener(LOGIN_ENDED, check)
    return () => window.removeEventListener(LOGIN_ENDED, check)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  /** Cleaners and maintenance go back to their phone link, everyone else to the login. */
  function loggedOut(was: Me, next = location.pathname) {
    const q = new URLSearchParams(['staff', 'maintenance'].includes(was.role) ? { hotel: was.hotel_id } : next ? { next } : {})
    history.replaceState(null, '', `/login${q.size ? `?${q}` : ''}`)
    setMe(null); setEmail(false); setWho(undefined); setHotel(phoneHotel())
    if (people.length) api<Person[]>('/auth/people').then(setPeople, () => {}) // Admin may have added someone
  }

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
  else if (me && !other) screen = (
    <RoleHome me={me} onLogout={() => loggedOut(me, '')} />
  )
  else if (signup) screen = <Signup onBack={() => history.pushState(null, '', '/login')} />
  else if (people.length && !who) screen = <PickPerson people={people} onLogin={setWho} />
  else if (who && ['staff', 'maintenance'].includes(who.role)) screen = <PinLogin person={who} onLogin={loggedIn} onEmail={() => setEmail(true)} onBack={() => setWho(undefined)} />
  else if (hotel && !email && !who) screen = <PinLogin hotel={hotel} onLogin={loggedIn} onEmail={() => setEmail(true)} />
  else screen = <Login who={who} onLogin={loggedIn} onSignup={me ? undefined : () => history.pushState(null, '', '/signup')}
                       onBack={who || hotel ? () => { setWho(undefined); setEmail(false) } : undefined} />

  // Logged out, or logging in as someone else: a hotel photo over the whole page with the form in a white box, the same for names, PIN and email.
  if (me === null || other) return (
    <>
      <UpdateBar />
      <div className="login-photo grid min-h-dvh max-lg:grid-rows-[auto_1fr] lg:grid-cols-2">
        <header className="flex flex-col justify-end p-5 text-white sm:p-8 lg:sticky lg:top-0 lg:h-dvh lg:p-12">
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
