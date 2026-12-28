import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError } from './api'
import { Alert, Done } from './ui'

type View = { room_number: string; accepting: boolean; open: { item: string; qty: number; cleaner?: string | null }[]; stayover: boolean; green_today: boolean; demo?: true }
const ITEMS = ['towels', 'pillows', 'blanket', 'toiletries'] as const
const ICON: Record<string, string> = { towels: '🧺', pillows: '🛏', blanket: '🧣', toiletries: '🧴', something_broken: '🔧' }
// The guest's own words (staff `errors.*` talk about lists and screens). 400 and 404 both mean "this code is not valid".
const SAYS: Record<string, string> = { NOT_FOUND: 'invalid', BAD_INPUT: 'invalid', NO_GUEST: 'noGuest', ALREADY_ASKED: 'already', TOO_MANY: 'tooMany', NETWORK: 'network',
  TRY_AGAIN: 'already', NOT_STAYOVER: 'notStayover', CLEANING_STARTED: 'cleaningStarted', CLEAN_DUE: 'cleanDue' }
const say = (e: unknown) => `guest.errors.${(e instanceof ApiError && SAYS[e.code]) || 'unknown'}`

/** The page behind the QR sticker in a room: no login, no guest data. The room's secret code is after the # (never sent in a URL). */
export default function Guest() {
  const { t } = useTranslation()
  const [token] = useState(() => location.hash.slice(1))
  const [view, setView] = useState<View | null>(null)
  const [qty, setQty] = useState(1)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => { api<View>('/guest/room', { token }).then(setView, (e) => setErr(say(e))) }, [token])
  useEffect(() => { document.title = view ? `${t('room', { number: view.room_number })} · ${t('guest.title')}` : t('guest.title') }, [view, t])

  async function send(path: string, body: object, ok: string) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      setView(await api<View>(path, { token, ...body }))
      setMsg(t(ok))
    } catch (e) {
      setErr(say(e))
    } finally {
      setBusy(false)
    }
  }
  const ask = (item: string) =>
    send('/guest/requests', { item, qty: item === 'something_broken' ? 1 : qty }, item === 'something_broken' ? 'guest.sentBroken' : 'guest.sent')
  const green = (on: boolean) => send('/guest/green', { on }, on ? 'guest.green.sentOn' : 'guest.green.sentOff')

  const status = busy ? t('guest.sending') : !view && !err ? t('app.loading') : ''
  return (
    <main className="mx-auto max-w-md space-y-4 p-4">
      <h1 className="heading text-3xl font-extrabold">{view ? t('room', { number: view.room_number }) : t('guest.title')}</h1>
      <Done text={msg} />
      <Alert text={err} />
      {/* always in the page, so a screen reader hears "Sending…" (a live region added later is often not read) */}
      <p role="status" className={status ? '' : 'sr-only'}>{status}</p>
      {view && !view.accepting && (
        <section className="card space-y-2">
          <h2 className="font-bold">{t('guest.off.title')}</h2>
          <p>{t('guest.off.why')}</p>
          <ul className="list-disc pl-5">{[...ITEMS, 'something_broken'].map((i) => <li key={i}>{t(`guest.items.${i}`)}</li>)}</ul>
          <p>{t('guest.off.help')}</p>
        </section>
      )}
      {view?.accepting && (
        <>
          <p className="text-lg">{t('guest.intro')}</p>
          <fieldset className="card space-y-2">
            <legend className="font-bold">{t('guest.howMany')}</legend>
            <div className="grid grid-cols-3 gap-2">
              {[1, 2, 3].map((n) => (
                <button key={n} className="chip min-h-12 justify-center text-lg" aria-pressed={qty === n} onClick={() => setQty(n)}>{n}</button>
              ))}
            </div>
          </fieldset>
          <div className="grid grid-cols-2 gap-3">
            {ITEMS.map((i) => (
              <button key={i} className="btn btn-primary min-h-20 flex-col gap-1 px-2 text-lg" aria-disabled={busy} onClick={() => ask(i)}>
                <span aria-hidden>{ICON[i]}</span> {t(`guest.items.${i}`)}
              </button>
            ))}
            <button className="btn btn-dark col-span-2 min-h-16 text-lg" aria-disabled={busy} onClick={() => ask('something_broken')}>
              <span aria-hidden>{ICON.something_broken}</span> {t('guest.items.something_broken')}
            </button>
          </div>
          {view.stayover && (
            <section className="card space-y-2">
              <h2 className="font-bold">{t(view.green_today ? 'guest.green.isOn' : 'guest.green.title')}</h2>
              {!view.green_today && <p>{t('guest.green.why')}</p>}
              <button className={`btn ${view.green_today ? 'btn-ghost' : 'btn-primary'} min-h-16 w-full text-lg`} aria-disabled={busy}
                      onClick={() => green(!view.green_today)}>
                {view.green_today ? t('guest.green.off') : <><span aria-hidden>🌿</span> {t('guest.green.on')}</>}
              </button>
            </section>
          )}
          {view.open.length > 0 && (
            <section className="card space-y-1">
              <h2 className="font-bold">{t('guest.open')}</h2>
              <ul className="list-disc pl-5">
                {view.open.map((o) => <li key={o.item}>{t(`guest.items.${o.item}`)} × {o.qty}
                  {/* sent only while logins are off (demo) */}
                  {o.cleaner !== undefined && <strong className="block">{o.cleaner ? t('guestRequests.who', { name: o.cleaner }) : t('guestRequests.nobody')}</strong>}
                </li>)}
              </ul>
            </section>
          )}
        </>
      )}
      {view?.demo && <a href="/" className="btn btn-ghost min-h-12 w-full">{t('guest.door.back')}</a>}
    </main>
  )
}
