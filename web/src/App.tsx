import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Me } from './api'
import Login from './Login'
import PinLogin, { phoneHotel } from './PinLogin'
import RoleHome from './RoleHome'
import UpdateBar from './UpdateBar'

export default function App() {
  const { t } = useTranslation()
  // undefined = still asking the server; null = not logged in.
  const [me, setMe] = useState<Me | null | undefined>(undefined)
  const [email, setEmail] = useState(false) // a manager can still use email on a set-up phone
  const [hotel] = useState(phoneHotel) // read the setup link once, not on every render

  useEffect(() => {
    // The login cookie is httponly, so only the server can say who we are (a refresh keeps the login).
    api<Me>('/auth/me').then(setMe, () => setMe(null))
  }, [])

  let screen
  if (me === undefined) screen = <p className="p-6" role="status">{t('app.loading')}</p>
  else if (me) screen = <RoleHome me={me} onLogout={() => { setMe(null); setEmail(false) }} />
  else if (hotel && !email) screen = <PinLogin hotel={hotel} onLogin={setMe} onEmail={() => setEmail(true)} />
  else screen = <Login onLogin={setMe} onBack={hotel ? () => setEmail(false) : undefined} />

  return (
    <>
      <UpdateBar />
      <main className="mx-auto max-w-md p-4">{screen}</main>
    </>
  )
}
