import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, errorKey, type Me } from './api'
import Admin from './Admin'
import Cleaner from './Cleaner'
import FrontDesk from './FrontDesk'
import Manager from './Manager'
import Supervisor from './Supervisor'

const SCREENS: Partial<Record<Me['role'], () => React.JSX.Element>> =
  { staff: Cleaner, supervisor: Supervisor, manager: Manager, front_desk: FrontDesk, admin: Admin }

/** Hello + the role's screen. Maintenance still gets the empty screen (docs/UI_SPEC.md). */
export default function RoleHome({ me, onLogout }: { me: Me; onLogout: () => void }) {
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
      <div className="flex items-center gap-3 border-b border-stone-200 pb-4">
        <span className="grid size-11 shrink-0 animate-pop place-items-center rounded-full bg-brand-100 text-lg font-bold text-brand-800" aria-hidden>
          {me.display_name.slice(0, 1).toUpperCase()}
        </span>
        <div className="min-w-0 flex-1">
          <h1 ref={h1} tabIndex={-1} className="heading truncate text-xl font-extrabold sm:text-2xl">{t('home.hello', { name: me.display_name })}</h1>
          <p className="text-sm text-stone-600">{t('home.hotel', { hotel: me.hotel_name })} · {t('home.role', { role: t(`roles.${me.role}`) })}</p>
        </div>
        <button className="btn btn-ghost btn-sm shrink-0" onClick={logout}><span aria-hidden>⎋</span> {t('home.logout')}</button>
      </div>
      {Screen ? <Screen /> : <p className="card">{t('home.empty')}</p>}
      {!['staff', 'maintenance'].includes(me.role) && (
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
