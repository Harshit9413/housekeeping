import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, errorKey, type Me } from './api'
import Admin from './Admin'
import Cleaner from './Cleaner'
import FrontDesk from './FrontDesk'
import Maintenance from './Maintenance'
import Manager from './Manager'
import Supervisor from './Supervisor'
import { Icon, Stage } from './ui'

const SCREENS: Partial<Record<Me['role'], (p: { open: boolean }) => React.JSX.Element>> =
  { staff: Cleaner, supervisor: Supervisor, manager: Manager, front_desk: FrontDesk, maintenance: Maintenance, admin: Admin }

/** Hello + the role's screen. `open` = logins are off, so nothing about PINs or passwords is shown. */
export default function RoleHome({ me, open, onLogout }: { me: Me; open: boolean; onLogout: () => void }) {
  const { t } = useTranslation()
  const [error, setError] = useState('')
  const Screen = SCREENS[me.role]
  const h1 = useRef<HTMLHeadingElement>(null)
  useEffect(() => h1.current?.focus(), [])

  async function logout() {
    try {
      await api('/auth/logout', {})
    } catch (e) {
      // 401 = the login had already ended. Anything else: the cookie may still be on this shared phone, so stay and say so.
      if (!(e instanceof ApiError && e.status === 401)) {
        setError(errorKey(e))
        return
      }
    }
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
            {['manager', 'supervisor', 'front_desk'].includes(me.role) && <span className="hidden text-sm font-semibold text-white lg:block">{new Intl.DateTimeFormat(undefined, { dateStyle: 'full' }).format(new Date())}</span>}
            <button className="btn btn-ghost btn-sm" onClick={logout}><Icon name="change" className="size-5" /> {t(open ? 'home.switch' : 'home.logout')}</button>
          </div>
        </div>
      </Stage>
      {Screen ? <Screen open={open} /> : <p className="card">{t('home.empty')}</p>}
      {!open && !['staff', 'maintenance'].includes(me.role) && (
        // Turns this browser into a staff phone: after log out, cleaners and maintenance pick their name and type a PIN.
        <button className="btn btn-ghost btn-sm" onClick={() => {
          try { localStorage.setItem('hk_hotel', me.hotel_id) } catch { /* saved data blocked: email login still works */ }
          logout()
        }}><span aria-hidden>📱</span> {t('home.staffLogin')}</button>
      )}
      {error && (
        <p role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800">
          ⚠ {t(error)}
        </p>
      )}
    </section>
  )
}
