import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey, type Me } from './api'
import { Stage } from './ui'

export type Person = { user_id: string; display_name: string; role: string }

/** Logins are off (HK_NO_LOGIN): tap a name and go straight in. */
export default function PickPerson({ people, onPick }: { people: Person[]; onPick: (me: Me) => void }) {
  const { t } = useTranslation()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [rooms, setRooms] = useState<{ number: string; token: string }[]>([])
  const h1 = useRef<HTMLHeadingElement>(null)
  useEffect(() => h1.current?.focus(), [])
  useEffect(() => { api<typeof rooms>('/guest/rooms').then(setRooms, (e) => setError(errorKey(e))) }, [])

  async function pick(user_id: string) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      onPick(await api<Me>('/auth/pick', { user_id }))
    } catch (e) {
      setError(errorKey(e))
      setBusy(false)
    }
  }

  return (
    <section className="grid items-start gap-5 lg:grid-cols-2">
      <Stage scene="hotel" tint="from-slate-950 via-indigo-950 to-rose-900" className="stage-tall">
        <div className="space-y-2 p-6 sm:p-10">
          <h1 ref={h1} tabIndex={-1} className="title text-4xl text-white sm:text-6xl">{t('pin.title')}</h1>
          <p className="sm:text-xl">{t('pin.pickName')}</p>
        </div>
      </Stage>
      <div className="space-y-4">
      {error && (
        <p role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800">⚠ {t(error)}</p>
      )}
      <ul className="stagger grid grid-cols-2 gap-3">
        {people.map((p) => (
          <li key={p.user_id}>
            <button aria-disabled={busy} onClick={() => pick(p.user_id)}
                    className="flex h-full min-h-12 w-full flex-col items-center gap-1 tilt rounded-2xl border-2 border-white bg-white/90 p-3 text-lg font-semibold shadow-sm transition duration-150 hover:border-brand-300 hover:bg-brand-50 active:scale-95">
              <span className="grid size-12 place-items-center rounded-full bg-brand-100 text-xl font-bold text-brand-800" aria-hidden>
                {p.display_name.slice(0, 1).toUpperCase()}
              </span>
              {p.display_name}
              <span className="text-sm font-normal text-stone-600">{t(`roles.${p.role}`)}</span>
            </button>
          </li>
        ))}
      </ul>
      {rooms.length > 0 && (
        <section className="card space-y-2">
          <h2 className="text-xl font-bold">{t('guest.door.title')}</h2>
          <label className="block space-y-1">
            <span>{t('guest.door.pick')}</span>
            <select className="field" value="" onChange={(e) => location.assign(`/guest/#${e.target.value}`)}>
              <option value="" disabled>{t('guest.door.choose')}</option>
              {rooms.map((r) => <option key={r.token} value={r.token}>{t('room', { number: r.number })}</option>)}
            </select>
          </label>
        </section>
      )}
      </div>
    </section>
  )
}
