import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, errorKey, saveTabToken, type Me } from './api'
import Admin from './Admin'
import Cleaner from './Cleaner'
import { date, setZone } from './dates'
import FrontDesk from './FrontDesk'
import Maintenance from './Maintenance'
import Manager from './Manager'
import { PAGES, ROLE_PATH } from './pages'
import { Logout } from './Profile'
import { usePath } from './usePage'
import Supervisor from './Supervisor'
import { Icon, Stage } from './ui'

const SCREENS: Partial<Record<Me['role'], () => React.JSX.Element>> =
  { staff: Cleaner, supervisor: Supervisor, manager: Manager, front_desk: FrontDesk, maintenance: Maintenance, admin: Admin }

/** Hello + the role's screen. */
export default function RoleHome({ me, onLogout }: { me: Me; onLogout: () => void }) {
  const { t } = useTranslation()
  useMemo(() => setZone(me.time_zone), [me]) // before the screens below draw their dates
  const [error, setError] = useState('')
  const Screen = SCREENS[me.role]
  const h1 = useRef<HTMLHeadingElement>(null)
  useEffect(() => h1.current?.focus(), [])
  // From the main address, the phone link or /signup: go to the start page.
  // Another role's address stays and says so. The server checks every request anyway.
  const [at] = usePath()
  const mine = ROLE_PATH[me.role]
  const notMine = at !== mine && at in PAGES
  useEffect(() => {
    // location, not only `at`: React may run this twice, and by then the address is already right
    if (at === mine || notMine || location.pathname.split('/')[1] === mine) return
    history.replaceState(null, '', `/${mine}`)
  }, [at, mine, notMine])

  async function logout() {
    try {
      await api('/auth/logout', {})
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) {
        setError(errorKey(e))
        return
      }
    }
    saveTabToken(null)
    onLogout()
  }

  return (
    <section className="space-y-5" data-role={me.role}>
      <Stage scene="hotel" tint="from-brand-950 to-indigo-900" className="hello" sceneClass="hidden lg:block">
        <div className="flex flex-wrap items-center gap-3 p-4 sm:p-6">
          <span className="grid size-12 shrink-0 animate-pop place-items-center rounded-full bg-white text-lg font-bold text-brand-800" aria-hidden>
            {me.display_name.slice(0, 1).toUpperCase()}
          </span>
          <div className="min-w-0 flex-1 basis-48">
            <h1 ref={h1} tabIndex={-1} className="title text-2xl text-white sm:text-4xl">{t('home.hello', { name: me.display_name })}</h1>
            <p className="text-sm text-white">{t('home.hotel', { hotel: me.hotel_name })} · {t('home.role', { role: t(`roles.${me.role}`) })}</p>
            {me.role === 'manager' && <p className="intro text-white">{t('dash.intro')}</p>}
          </div>
          <div className="flex shrink-0 flex-col items-end gap-2">
            {['manager', 'supervisor', 'front_desk'].includes(me.role) && <span className="hidden text-sm font-semibold text-white lg:block">{date(new Date())}</span>}
            {/* management logs out in Profile; cleaners and maintenance have no Profile page */}
            {['staff', 'maintenance'].includes(me.role) && <button className="btn btn-ghost btn-sm" onClick={logout}><Icon name="change" className="size-5" /> {t('home.logout')}</button>}
          </div>
        </div>
      </Stage>
      {notMine ? (
        <div className="card max-w-xl space-y-3">
          <h2 className="heading text-2xl font-extrabold">{t('home.notMine')}</h2>
          <p>{t('home.notMineText', { role: t(`roles.${me.role}`) })}</p>
          <button className="btn btn-primary" onClick={() => history.pushState(null, '', `/${mine}`)}>{t('home.toMine')}</button>
          <button className="btn btn-ghost" onClick={() => history.pushState(null, '', `/login?next=${encodeURIComponent(location.pathname)}`)}>{t('home.otherLogin')}</button>
        </div>
      ) : Screen ? <Logout value={logout}><Screen /></Logout> : <p className="card">{t('home.empty')}</p>}
      {error && (
        <p role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800">
          ⚠ {t(error)}
        </p>
      )}
    </section>
  )
}
