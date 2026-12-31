import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, type Me } from './api'
import { slug } from './pages'
import { Alert, tel } from './ui'

/** qty: towels and the like. status and details: a repair ("Something is broken"). */
type Open = { item: string; qty?: number; status?: 'new' | 'assigned' | 'fixing'; details?: string | null }
type View = { room_number: string; accepting: boolean; open: Open[]; stayover: boolean; green_today: boolean; phone: string | null }
const ITEMS = ['towels', 'pillows', 'blanket', 'toiletries'] as const
const ICON: Record<string, string> = { towels: '🧺', pillows: '🛏', blanket: '🧣', toiletries: '🧴', something_broken: '🔧' }
// The guest's own words (staff `errors.*` talk about lists and screens). 400 and 404 both mean "this code is not valid".
const SAYS: Record<string, string> = { NOT_FOUND: 'invalid', BAD_INPUT: 'invalid', NO_GUEST: 'noGuest', ALREADY_ASKED: 'already', ALREADY_REPORTED: 'alreadyBroken', TOO_MANY: 'tooMany', NETWORK: 'network',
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
  const running = useRef(false) // `busy` changes only on the next redraw; two taps in the same moment would both pass it
  const [broken, setBroken] = useState(false) // the "What is broken?" form is open
  const [brokenErr, setBrokenErr] = useState('')
  const [admin, setAdmin] = useState(false) // opened from Room QR codes by a logged-in admin
  const brokenButton = useRef<HTMLButtonElement>(null)
  const sentBox = useRef<HTMLDivElement>(null)

  useEffect(() => { api<View>('/guest/room', { token }).then(setView, (e) => setErr(say(e))) }, [token])
  useEffect(() => { if (msg) sentBox.current?.focus() }, [msg])
  // The address only says "ask": the server says who is looking. A guest is not logged in, so typing ?from=qr shows nothing.
  useEffect(() => { if (new URLSearchParams(location.search).get('from') === 'qr') api<Me>('/auth/me').then((me) => setAdmin(me.role === 'admin'), () => {}) }, [])
  useEffect(() => { document.title = view ? `${t('room', { number: view.room_number })} · ${t('guest.title')}` : t('guest.title') }, [view, t])

  async function send(path: string, body: object, ok: string, fail: (e: unknown) => void = (e) => setErr(say(e))) {
    if (running.current) return
    running.current = true
    setBusy(true)
    setErr('')
    setBrokenErr('')
    setMsg('')
    try {
      setView(await api<View>(path, { token, ...body }))
      setMsg(t(ok))
      return true
    } catch (e) {
      fail(e)
    } finally {
      running.current = false
      setBusy(false)
    }
  }
  const ask = (item: string) => send('/guest/requests', { item, qty }, 'guest.sent')
  async function sendBroken(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const details = (new FormData(e.currentTarget).get('details') as string).trim()
    if (!details) {
      e.currentTarget.querySelector('textarea')!.focus()
      return setBrokenErr('guest.errors.details')
    }
    // The form, with the guest's words, closes only when they are saved.
    if (await send('/guest/requests', { item: 'something_broken', qty: 1, details }, 'guest.sentBroken',
      (x) => setBrokenErr(x instanceof ApiError && x.code === 'BAD_INPUT' ? 'guest.errors.details' : say(x)))) setBroken(false)
  }
  function closeBroken() {
    setBroken(false)
    setBrokenErr('')
    brokenButton.current?.focus()
  }
  const green = (on: boolean) => send('/guest/green', { on }, on ? 'guest.green.sentOn' : 'guest.green.sentOff')

  const status = busy ? t('guest.sending') : !view && !err ? t('app.loading') : ''
  return (
    <main className="mx-auto max-w-md space-y-4 p-4">
      <h1 className="heading text-3xl font-extrabold">{view ? t('room', { number: view.room_number }) : t('guest.title')}</h1>
      {/* The guest's own answer stays on the page: it is not the staff message that goes away. */}
      <div ref={sentBox} role="status" tabIndex={-1}>
        {msg && <p key={msg} className="animate-pop rounded-xl border-l-4 border-emerald-600 bg-emerald-50 p-3 font-semibold text-emerald-900 shadow-sm">✓ {msg}</p>}
      </div>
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
            <button ref={brokenButton} className="btn btn-dark col-span-2 min-h-16 text-lg" aria-expanded={broken} aria-disabled={busy}
                    onClick={() => { if (broken) closeBroken(); else { setMsg(''); setErr(''); setBroken(true) } }}>
              <span aria-hidden>{ICON.something_broken}</span> {t('guest.items.something_broken')}
            </button>
          </div>
          {broken && (
            <form className="card space-y-3" noValidate onSubmit={sendBroken} onKeyDown={(e) => { if (e.key === 'Escape' && !busy) closeBroken() }}>
              <label className="block font-bold" htmlFor="broken-details">{t('guest.broken.label')}</label>
              <textarea id="broken-details" name="details" className="field py-2" rows={3} maxLength={300} placeholder={t('ph.problem')} required autoFocus readOnly={busy}
                        aria-describedby="broken-hint" aria-invalid={!!brokenErr} />
              <p id="broken-hint" className="text-stone-700">{t('guest.broken.hint')}</p>
              <Alert text={brokenErr} />
              <div className="grid grid-cols-2 gap-3">
                <button className="btn btn-primary min-h-12" aria-disabled={busy}>{t('guest.broken.send')}</button>
                <button type="button" className="btn btn-ghost min-h-12" aria-disabled={busy} onClick={() => { if (!busy) closeBroken() }}>{t('guest.broken.cancel')}</button>
              </div>
            </form>
          )}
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
                {view.open.map((o) => <li key={`${o.item} ${o.details ?? ''}`} className="break-words">{t(`guest.items.${o.item}`)}{o.qty !== undefined && ` × ${o.qty}`}
                  {o.status && <span className="block">{t(o.status === 'fixing' ? 'guest.repair.fixing' : 'guest.repair.told')}</span>}
                  {o.details && <span className="block whitespace-pre-line text-stone-700">{t('guest.repair.details', { details: o.details })}</span>}
                </li>)}
              </ul>
            </section>
          )}
        </>
      )}
      {view?.phone && <a href={tel(view.phone)} className="btn btn-ghost min-h-12 w-full"><span aria-hidden>📞</span> {t('guest.call', { phone: view.phone })}</a>}
      {admin && <a href={`/admin/${slug('qr')}`} className="btn btn-ghost min-h-12 w-full">← {t('guest.backToQr')}</a>}
    </main>
  )
}
