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
    <section className="space-y-3" data-role={me.role}>
      <h1 ref={h1} tabIndex={-1} className="text-2xl font-bold">{t('home.hello', { name: me.display_name })}</h1>
      <p>{t('home.hotel', { hotel: me.hotel_name })}</p>
      <p>{t('home.role', { role: t(`roles.${me.role}`) })}</p>
      {Screen ? <Screen /> : <p className="rounded-lg bg-slate-100 p-3">{t('home.empty')}</p>}
      {error && (
        <p role="alert" className="rounded-lg border-2 border-red-700 bg-red-50 p-3 font-semibold text-red-800">
          ⚠ {t(error)}
        </p>
      )}
      <button className="min-h-12 rounded-lg border border-slate-500 px-4 text-lg" onClick={logout}>
        {t('home.logout')}
      </button>
    </section>
  )
}
