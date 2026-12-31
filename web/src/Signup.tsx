import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, useAction } from './ui'

/** Management asks for an account; an admin approves it in Users. */
export default function Signup({ onBack }: { onBack: () => void }) {
  const { t } = useTranslation()
  const [sent, setSent] = useState(false)
  const a = useAction()
  const h1 = useRef<HTMLHeadingElement>(null)
  useEffect(() => h1.current?.focus(), [sent])

  return (
    <form className="space-y-4" onSubmit={(e) => {
      e.preventDefault()
      const form = Object.fromEntries(new FormData(e.currentTarget))
      a.run(async () => { await api('/auth/signup', form); setSent(true); return '' })
    }}>
      <h1 ref={h1} tabIndex={-1} className="heading text-3xl font-extrabold">{t(sent ? 'signup.sentTitle' : 'signup.title')}</h1>
      <p>{t(sent ? 'signup.sent' : 'signup.text')}</p>
      <Alert text={a.err} />
      {!sent && <>
        <label className="block font-semibold">{t('signup.name')}
          <input className="field" name="display_name" autoComplete="name" maxLength={80} placeholder={t('ph.name')} required /></label>
        <label className="block font-semibold">{t('login.email')}
          <input className="field" name="email" type="email" autoComplete="username" maxLength={254} placeholder={t('ph.email')} required /></label>
        <label className="block font-semibold">{t('signup.password')}
          <input className="field" name="password" type="password" autoComplete="new-password" minLength={10} placeholder={t('ph.createPassword')} required /></label>
        <button className="btn btn-primary w-full" aria-disabled={a.busy}>{t('signup.submit')}</button>
      </>}
      <button type="button" className="min-h-12 px-4 font-semibold text-brand-800 underline" onClick={onBack}>{t('signup.back')}</button>
    </form>
  )
}
