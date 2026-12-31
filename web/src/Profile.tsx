import { createContext, useContext } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Done, Icon, useAction } from './ui'

/** RoleHome's log out, for the button on this page. */
export const Logout = createContext(() => {})

/** The last page in every management menu: your own password, and log out. */
export default function Profile() {
  const logout = useContext(Logout)
  const { t } = useTranslation()
  const a = useAction()
  return (
    <section className="space-y-4">
      <h2 className="heading text-2xl font-extrabold">{t('profile.title')}</h2>
      <form className="card max-w-xl space-y-3" onSubmit={async (e) => {
        e.preventDefault()
        const form = e.currentTarget
        if (await a.run(async () => { await api('/auth/password', Object.fromEntries(new FormData(form))); return t('password.done') })) form.reset()
      }}>
        <h3 className="text-lg font-bold">{t('password.title')}</h3>
        <label className="block">{t('password.current')}
          <input className="field" name="current" type="password" autoComplete="current-password" placeholder={t('ph.currentPassword')} required /></label>
        <label className="block">{t('password.new')}
          <input className="field" name="new" type="password" autoComplete="new-password" minLength={10} placeholder={t('ph.newPassword')} required /></label>
        <Done text={a.msg} />
        <Alert text={a.err} />
        <button className="btn btn-primary" aria-disabled={a.busy}>{t('password.submit')}</button>
      </form>
      <button className="btn btn-ghost" onClick={logout}><Icon name="change" className="size-5" /> {t('home.logout')}</button>
    </section>
  )
}
