import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey, type Me } from './api'

const input = 'mt-1 block min-h-12 w-full rounded-lg border border-slate-500 px-3 text-lg'

export default function Login({ onLogin, onBack }: { onLogin: (me: Me) => void; onBack?: () => void }) {
  const { t } = useTranslation()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const h1 = useRef<HTMLHeadingElement>(null)
  useEffect(() => h1.current?.focus(), [])

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return // aria-disabled, not disabled: a disabled button would drop keyboard focus
    const form = new FormData(e.currentTarget)
    setBusy(true)
    setError('')
    try {
      onLogin(await api<Me>('/auth/login', { email: form.get('email'), password: form.get('password') }))
    } catch (err) {
      setError(errorKey(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <h1 ref={h1} tabIndex={-1} className="text-2xl font-bold">{t('login.title')}</h1>
      {error && (
        <p role="alert" className="rounded-lg border-2 border-red-700 bg-red-50 p-3 font-semibold text-red-800">
          ⚠ {t(error)}
        </p>
      )}
      <label className="block">
        {t('login.email')}
        <input className={input} name="email" type="email" autoComplete="username" required />
      </label>
      <label className="block">
        {t('login.password')}
        <input className={input} name="password" type="password" autoComplete="current-password" required />
      </label>
      <button className="min-h-12 w-full rounded-lg bg-blue-700 text-lg font-semibold text-white aria-disabled:opacity-50"
              aria-disabled={busy}>{t('login.submit')}</button>
      {onBack
        ? <button type="button" className="min-h-12 min-w-12 px-4 underline" onClick={onBack}>{t('login.backToNames')}</button>
        : <p className="text-sm text-slate-700">{t('login.phoneLink')}</p>}
    </form>
  )
}
