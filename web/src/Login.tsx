import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey, type Me } from './api'

const input = 'field'

export default function Login({ who, onLogin, onSignup, onBack }: { who?: { display_name: string; role: string }; onLogin: (me: Me) => void; onSignup?: () => void; onBack?: () => void }) {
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
      <h1 ref={h1} tabIndex={-1} className="heading text-3xl font-extrabold">{t('login.title')}</h1>
      <p>{who ? t('login.for', { name: who.display_name, role: t(`roles.${who.role}`) }) : t('login.text')}</p>
      {error && (
        <p role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800">
          ⚠ {t(error)}
        </p>
      )}
      <label className="block font-semibold">
        {t('login.email')}
        <input className={input} name="email" type="email" autoComplete="username" placeholder={t('ph.email')} required />
      </label>
      <label className="block font-semibold">
        {t('login.password')}
        <input className={input} name="password" type="password" autoComplete="current-password" placeholder={t('ph.password')} required />
      </label>
      <button className="btn btn-primary w-full" aria-disabled={busy}>
        {busy && <span className="size-5 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden />}{t('login.submit')}</button>
      {onSignup && <button type="button" className="min-h-12 px-4 font-semibold text-brand-800 underline" onClick={onSignup}>{t('login.new')}</button>}
      {onBack
        ? <button type="button" className="min-h-12 min-w-12 px-4 font-semibold text-brand-800 underline" onClick={onBack}>{t('login.backToNames')}</button>
        : <p className="text-sm text-stone-700">{t('login.phoneLink')}</p>}
    </form>
  )
}
