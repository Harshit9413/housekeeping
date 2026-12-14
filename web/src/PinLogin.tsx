import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey, type Me } from './api'

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
// Shape only. Colours and text size are added per key, so two classes never fight over the same property.
const pad = 'h-full min-h-12 rounded-2xl border-2 font-semibold shadow-sm transition duration-150 active:scale-95'
const key = `${pad} border-white bg-white/90 hover:border-indigo-300 hover:bg-indigo-50 active:bg-indigo-100 disabled:opacity-50`

/** The hotel this phone belongs to. The setup link /?hotel=<id> saves it once (D-010: no password in the link). */
export function phoneHotel(): string | null {
  const fromLink = new URL(location.href).searchParams.get('hotel')
  try {
    if (fromLink && UUID.test(fromLink)) localStorage.setItem('hk_hotel', fromLink)
    return localStorage.getItem('hk_hotel')
  } catch {
    return null // the browser blocks saved site data: email login still works
  }
}

/** A random id per phone, kept in the browser, so the server can count wrong PINs per device. */
function deviceId(): string {
  let id = localStorage.getItem('hk_device')
  if (!id) {
    // getRandomValues works on plain http too (randomUUID needs https).
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')
    localStorage.setItem('hk_device', id)
  }
  return id
}

type PinUser = { user_id: string; display_name: string }

export default function PinLogin({ hotel, onLogin, onEmail }: {
  hotel: string
  onLogin: (me: Me) => void
  onEmail: () => void
}) {
  const { t } = useTranslation()
  const [users, setUsers] = useState<PinUser[] | null>(null)
  const [who, setWho] = useState<PinUser | null>(null)
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [tries, setTries] = useState(0) // bumped by "Try again" to load the names again
  const h1 = useRef<HTMLHeadingElement>(null)
  const pinBox = useRef<HTMLInputElement>(null)

  // Each screen change moves focus to the new heading, so keyboard and screen reader users are not left on a removed button.
  useEffect(() => h1.current?.focus(), [who])

  useEffect(() => {
    const q = new URLSearchParams({ hotel, device: deviceId() })
    api<PinUser[]>(`/auth/pin-users?${q}`).then(setUsers, (e) => setError(errorKey(e)))
  }, [hotel, tries])

  async function submit() {
    setBusy(true)
    setError('')
    try {
      const me = await api<Me>('/auth/pin-login', { user_id: who!.user_id, pin, device: deviceId() })
      setPin('') // ISS-018: clear the PIN on success; log out builds a new, empty PIN screen
      onLogin(me)
    } catch (e) {
      setError(errorKey(e))
      setPin('')
      pinBox.current?.focus() // the Log in button turns off when the PIN is cleared; the PIN field is ready for the next try
    } finally {
      setBusy(false)
    }
  }

  const alert = error && (
    <p id="pin-error" role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800">
      ⚠ {t(error)}
    </p>
  )

  if (!who) {
    return (
      <section key="names" className="space-y-4">
        <h1 ref={h1} tabIndex={-1} className="heading text-3xl font-extrabold">{t('pin.title')}</h1>
        {alert}
        {!users && error && (
          <button className={`${key} w-full text-lg`} onClick={() => { setError(''); setTries(tries + 1); h1.current?.focus() }}>
            {t('pin.retry')}
          </button>
        )}
        {users && users.length === 0 && <p>{t('pin.noNames')}</p>}
        {users && users.length > 0 && (
          <>
            <p>{t('pin.pickName')}</p>
            <ul className="stagger grid grid-cols-2 gap-3">
              {users.map((u) => (
                <li key={u.user_id}>
                  <button className={`${key} flex w-full flex-col items-center gap-1 p-3 text-lg`} onClick={() => { setWho(u); setError('') }}>
                    <span className="grid size-12 place-items-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-xl font-bold text-white before:content-[attr(data-initial)]"
                          data-initial={u.display_name.slice(0, 1).toUpperCase()} aria-hidden />
                    {u.display_name}
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        <button className="min-h-12 min-w-12 px-4 font-semibold text-indigo-800 underline" onClick={onEmail}>{t('pin.emailLogin')}</button>
      </section>
    )
  }

  return (
    <section key="pad" className="space-y-4">
      <h1 ref={h1} tabIndex={-1} className="heading animate-pop text-3xl font-extrabold">{who.display_name}</h1>
      {/* A real PIN field (ISS-016, WCAG 3.3.8): a keyboard can type, paste and press Enter.
          autoComplete="off" (ISS-018): a shared phone must not save one person's PIN and offer it to the next.
          inputMode="none" keeps the phone keyboard closed, so the big pad below stays the main way to type. */}
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (!busy && pin.length >= 4) submit() }}>
        <label htmlFor="pin" className="block">{t('pin.enterPin')}</label>
        <input id="pin" ref={pinBox} type="password" inputMode="none" autoComplete="off"
               readOnly={busy} value={pin} aria-invalid={!!error} aria-describedby={error ? 'pin-error' : undefined}
               onChange={(e) => setPin(e.target.value.replace(/[^0-9]/g, '').slice(0, 6))} // 0-9 only, so pasted spaces or other scripts are dropped
               className="h-14 w-full rounded-2xl border-2 border-indigo-300 bg-white text-center text-3xl tracking-[0.5em] shadow-inner focus:border-indigo-600 focus:ring-4 focus:ring-indigo-200 focus:outline-none" />
        <p aria-live="polite" className="sr-only">{t('pin.pinLabel', { count: pin.length })}</p>
        {alert}
        <div className="grid grid-cols-3 gap-3">
          {['1', '2', '3', '4', '5', '6', '7', '8', '9'].map((d) => (
            <button type="button" key={d} className={`${key} min-h-16 text-2xl`} disabled={busy || pin.length >= 6}
                    onClick={() => setPin(pin + d)}>{d}</button>
          ))}
          <button type="button" className={`${key} min-h-16 text-lg`} disabled={busy || !pin}
                  onClick={() => setPin(pin.slice(0, -1))}>{t('pin.delete')}</button>
          <button type="button" className={`${key} min-h-16 text-2xl`} disabled={busy || pin.length >= 6} onClick={() => setPin(pin + '0')}>0</button>
          <button type="submit" className={`${pad} min-h-16 border-transparent bg-gradient-to-br from-indigo-600 to-blue-700 text-lg text-white disabled:opacity-50`}
                  disabled={busy || pin.length < 4}>{t('pin.submit')}</button>
        </div>
      </form>
      <button className="min-h-12 min-w-12 px-4 font-semibold text-indigo-800 underline" disabled={busy} onClick={() => { setWho(null); setPin(''); setError('') }}>
        {t('pin.back')}
      </button>
    </section>
  )
}
