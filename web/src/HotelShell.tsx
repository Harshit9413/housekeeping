'use client'
import { Gilda_Display, Sacramento } from 'next/font/google'
import { useEffect, useId, useLayoutEffect, useRef, useState, type KeyboardEvent, type MouseEvent, type ReactNode, type SyntheticEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import './i18n'
import { useAction, useLoad } from './ui'
import s from './Hotel.module.css'

// What every page of the guest website shares: menu, top photo, footer and the box that sends a request to the front desk.
const serif = Gilda_Display({ subsets: ['latin'], weight: '400', variable: '--serif' })
const script = Sacramento({ subsets: ['latin'], weight: '400', variable: '--script' })

export const focus = (el: HTMLElement | null) => el?.focus() // outside the pages, so it runs once and not on every redraw

// "*word*" in a text is shown bold (no HTML in the language file).
export const rich = (text: string) => text.split('*').map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part))

// data-r is switched on when it scrolls into view; Hotel.module.css says how each kind arrives.
// The outer box stays still and is the one watched: a cut-away or moved photo would never count as "in view".
export const Photo = ({ name, kind, alt }: { name: string; kind: string; alt: string }) => (
  <div data-r={kind} className={s.frame}>
    <div className={s.photo}><img src={`/hotel/${name}.jpg`} alt={alt} loading="lazy" /></div>
  </div>
)
export const Title = ({ children }: { children: ReactNode }) => <h2 data-r="title" className={s.title}><span>{children}</span></h2>
export const Backdrop = ({ name }: { name: string }) => <div className={s.backdrop}><img src={`/hotel/${name}.jpg`} alt="" loading="lazy" /></div>

export const day = (from: string | undefined, plus: number) => {
  const d = from ? new Date(`${from}T12:00`) : new Date()
  d.setDate(d.getDate() + plus)
  return d.toLocaleDateString('en-CA') // YYYY-MM-DD, what a date input wants
}

// One field of a stay changed. Check-out never stays on or before a new check-in: it moves to the next day.
// picked = the check-out the guest chose. A half-typed check-in can look like a later date, so the choice comes back when it fits again.
export const change = <T extends Record<string, string>>(f: T, k: string, v: string, picked: { current: string }): T => {
  if (k === 'leave') picked.current = v
  const out = picked.current
  return { ...f, [k]: v, ...(k === 'arrive' && out ? { leave: out <= v ? day(v, 1) : out } : {}) }
}

export const STAY = { arrive: '', leave: '', rooms: '1', adults: '2', children: '0' }
export const GUESTS_PER_ROOM = 2 // every type, children count too; the server checks it again (api/website.py)
/** How many more guests fit in the rooms; below 0 = too many. */
const placesLeft = ({ rooms, adults, children }: Record<string, string>) => +rooms * GUESTS_PER_ROOM - +adults - +children
/** What is wrong with the guest numbers (a text key), or ''. An empty box is still being typed. The server has the same rule. */
export const guestError = (f: Record<string, string>) => (+f.rooms > 0 && placesLeft(f) < 0 ? 'errors.TOO_MANY_GUESTS' : '')

// The last search of this tab, so a refresh, Back or another page keeps it. Only these five values: no name, no email, no prices.
const SEARCH = 'hk-hotel-search'
export function saveStay({ arrive, leave, rooms, adults, children }: typeof STAY) {
  try { sessionStorage.setItem(SEARCH, JSON.stringify({ arrive, leave, rooms, adults, children })) } catch { /* storage is off: nothing is kept */ }
}
/** The saved search, or STAY itself when there is none. One that cannot be booked (any more) is thrown away. Only call it in the browser, after the page has loaded. */
export function savedStay(today = day(undefined, 0)): typeof STAY {
  try {
    const raw = sessionStorage.getItem(SEARCH)
    if (!raw) return STAY
    try {
      const got = JSON.parse(raw)
      const f = { arrive: `${got.arrive}`, leave: `${got.leave}`, rooms: `${got.rooms}`, adults: `${got.adults}`, children: `${got.children}` }
      const real = (d: string) => /^\d{4}-\d\d-\d\d$/.test(d) && day(d, 0) === d // 31 February is not
      if (real(f.arrive) && real(f.leave) && f.arrive >= today && f.arrive <= day(today, 365) && f.leave > f.arrive && f.leave <= day(f.arrive, 30)
        && /^[1-9]$/.test(f.rooms) && /^[1-9]$/.test(f.adults) && /^\d$/.test(f.children) && !guestError(f)) return f
    } catch { /* damaged */ }
    sessionStorage.removeItem(SEARCH)
  } catch { /* storage is off */ }
  return STAY
}

// The guest numbers of the search and of the booking form, with the least and the most of each.
const COUNTS = [['rooms', 1], ['adults', 1], ['children', 0]] as const
const MOST = 9
/** A guest number as it must be: empty = the usual one, 2.7 = 2, too low or too high = the nearest limit. The server refuses what does not fit. */
const fixCount = (k: (typeof COUNTS)[number][0], min: number, v: string) => (v === '' || isNaN(+v) ? STAY[k] : String(Math.min(MOST, Math.max(min, Math.floor(+v)))))
/** All three, before anything is sent or handed on. The same object when nothing was wrong. A message has no numbers. */
export function fixCounts<T extends Record<string, string>>(f: T): T {
  const wrong = COUNTS.filter(([k, min]) => k in f && fixCount(k, min, f[k]) !== f[k])
  return wrong.length ? { ...f, ...Object.fromEntries(wrong.map(([k, min]) => [k, fixCount(k, min, f[k])])) } : f
}

/** Rooms, adults and children: a number box with - and + for each. Full rooms: no + for guests, and a hint that says what to do. */
export function Counts({ f, set }: { f: Record<string, string>; set: (k: (typeof COUNTS)[number][0], v: string) => void }) {
  const { t } = useTranslation()
  const now = fixCounts(f) // what + adds to: an empty box counts as the usual number
  const left = placesLeft(now)
  return (
    <div className={s.counts}>
      {COUNTS.map(([k, min]) => <Count key={k} k={k} min={min} full={k !== 'rooms' && left <= 0} value={f[k]} set={(v) => set(k, v)} />)}
      {/* always there, so a screen reader says the words when they come. No hint when no room can be added. */}
      <p role="status" className={s.hint}>{left === 0 && +now.rooms < MOST && !guestError(f) && t('hotel.addRoom')}</p>
    </div>
  )
}

function Count({ k, min, full, value, set }: { k: (typeof COUNTS)[number][0]; min: number; full: boolean; value: string; set: (v: string) => void }) {
  const { t } = useTranslation()
  const id = useId()
  const now = +fixCount(k, min, value)
  // aria-disabled, not disabled: at the limit the keyboard focus stays on the button
  const button = (by: 1 | -1, off: boolean) => (
    <button type="button" aria-disabled={off} aria-label={t(`hotel.${by > 0 ? 'more' : 'less'}.${k}`)} onClick={() => { if (!off) set(String(now + by)) }}>{by > 0 ? '+' : '−'}</button>
  )
  return (
    <div className={s.count}>
      <label htmlFor={id}>{t(`hotel.${k}`)}</label>
      {button(-1, now <= min)}
      <input id={id} type="number" inputMode="numeric" required min={min} max={MOST} value={value} onChange={(e) => set(e.target.value)}
        onBlur={() => { if (String(now) !== value) set(String(now)) }} />
      {button(1, full || now >= MOST)}
    </div>
  )
}

export type Ask = ({ kind: 'room'; room_type: string } & typeof STAY) | { kind: 'message'; message: string; topic?: 'table' | 'spa' }

export const EXTRAS = ['pickup', 'early_checkin'] as const
export type Prices = { currency: string; standard: number; regular: number; deluxe: number; pickup: number | null; early_checkin: number | null; free_cancel_days: number; sample: boolean; today: string }
/** nights, and the total of every room type that is free ("any" = a mix of types). cancel_until null = already too late. */
export type Quote = { currency: string; sample: boolean; extras: Partial<Record<(typeof EXTRAS)[number], number>>; nights: number; cancel_until: string | null; totals: Record<string, number> }
export const usePrices = () => useLoad<Prices>('/website/prices', 60_000).data
export const getQuote = (q: { arrive: string; leave: string; rooms: string }) =>
  api<Quote>(`/website/free?${new URLSearchParams({ arrive: q.arrive, leave: q.leave, rooms: q.rooms })}`)
export const money = (n: number, currency: string) => new Intl.NumberFormat('en', { style: 'currency', currency, maximumFractionDigits: 0 }).format(n)
export const longDay = (d: string) => new Date(`${d}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })

type HotelInfo = { name: string; phone: string | null; address: string | null; email: string | null; check_in: string | null; check_out: string | null }
/** The hotel's name and contact details, as the admin saved them; the emails use the same. */
export const useHotel = () => useLoad<HotelInfo>('/website/hotel', 600_000).data

/** Phone, email, address and times. What the hotel has not filled in is left out. */
export function ContactLines() {
  const { t } = useTranslation()
  const h = useHotel()
  const lines = h && ([
    ['address', h.address],
    ['phone', h.phone && <a href={`tel:${h.phone.replace(/[^+\d]/g, '')}`}>{h.phone}</a>],
    ['email', h.email && <a href={`mailto:${h.email}`}>{h.email}</a>],
    ['checkIn', h.check_in],
    ['checkOut', h.check_out],
  ] as const).filter(([, v]) => v)
  return lines?.length ? <dl className={s.lines}>{lines.map(([k, v]) => <div key={k}><dt>{t(`hotel.info.${k}`)}</dt><dd>{v}</dd></div>)}</dl> : null
}

export function PerNight({ room, prices }: { room: 'standard' | 'regular' | 'deluxe'; prices: Prices | null }) {
  const { t } = useTranslation()
  return prices && <p className={s.price}>{t('hotel.price.night', { price: money(prices[room], prices.currency) })}</p>
}

export function CancelRule({ until }: { until: string | null }) {
  const { t } = useTranslation()
  return <>{until ? t('hotel.price.cancelUntil', { date: longDay(until) }) : t('hotel.price.cancelLate')}</>
}

export function EmailField(p: { value: string; onChange: (e: { target: { value: string } }) => void }) {
  const { t } = useTranslation()
  return <label>{t('hotel.contactPage.email')}<input type="email" required maxLength={120} pattern="[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+" title={t('hotel.ask.emailHint')} autoComplete="email" placeholder={t('ph.email')} {...p} /></label>
}

type Sent = 'booked' | 'noRoom' | 'message'
/** What is wrong with a guest's name (a text key), or ''. 2 to 50 characters without the spaces at both ends: letters of any language,
 *  spaces and . ' ’ -, at least 2 letters. The server has the same rule (real_name in api/website.py); tests/names.json checks both. */
const nameError = (name: string) => {
  const n = name.trim(), length = [...n].length
  if (!length) return 'nameEmpty'
  if (length < 2) return 'nameShort'
  if (length > 50) return 'nameLong'
  // \u200c and \u200d are invisible joiners that some Hindi and Persian names need
  return /^[\p{L}\p{M}\u200c\u200d .'’-]+$/u.test(n) && /\p{L}.*\p{L}/u.test(n) ? '' : 'nameHint'
}

// The text key of what is missing in a message, or ''. The server has the same rule (api/website.py).
const missing = (message: string, topic = 'message') => ([...message.trim()].length < 10 || !/\p{L}/u.test(message) ? `${topic}More` : '')

// Books a free room, or sends a message to the front desk. If no room is free it says so: the front desk answers the guest.
/** onState: is anything different from how the form opened, and is it being sent? The box asks before it closes, or does not close. */
type State = { changed: boolean; busy: boolean }
export function RequestForm({ ask, label, onSent, onState }: { ask: Ask; label?: string; onSent?: (result: Sent) => void; onState?: (now: State) => void }) {
  const { t } = useTranslation()
  const act = useAction()
  const [f, setF] = useState<Record<string, string>>(() => fixCounts({ name: '', email: '', ...ask }))
  const [extras, setExtras] = useState<string[]>([])
  const [first] = useState(f) // what was filled in for the guest is no change
  const changed = extras.length > 0 || Object.keys(f).some((k) => f[k] !== first[k])
  // in the same moment, not a moment later: Escape right after a change must ask too
  useLayoutEffect(() => onState?.({ changed, busy: act.busy }), [changed, act.busy]) // eslint-disable-line react-hooks/exhaustive-deps
  const [got, setGot] = useState<{ key: string; quote: Quote } | null>(null)
  const [failed, setFailed] = useState('') // the key whose price could not be loaded
  const [again, setAgain] = useState(0)
  const [mine, setMine] = useState<{ token: string; can_cancel: boolean } | null>(null)
  const [vague, setVague] = useState('') // the text key of what is missing in the message
  const box = useRef<HTMLTextAreaElement>(null)
  const vagueId = useId()
  const [badName, setBadName] = useState('') // the text key of what is wrong with the name
  const nameBox = useRef<HTMLInputElement>(null)
  const nameId = useId()
  const today = usePrices()?.today ?? day(undefined, 0) // the hotel's date; the guest's own until it is loaded
  const { arrive, leave, rooms } = f
  const picked = useRef(leave ?? '')
  const sendButton = useRef<HTMLButtonElement>(null)
  const key = [arrive, leave, rooms, again].join()
  const quote = got?.key === key ? got.quote : null // never a price of other dates

  // The price for these dates, before the guest sends anything. Dates still being typed get no price.
  // The same limits as the fields below, so a stay without a price always has a field that says what is wrong with it.
  const priced = ask.kind === 'room' && !!arrive && !!leave && arrive >= today && arrive <= day(today, 365) && leave > arrive && leave <= day(arrive, 30)
    && Number.isInteger(+rooms) && +rooms >= 1 && +rooms <= 9
  useEffect(() => {
    if (!priced) return
    let old = false
    setFailed('')
    const fail = () => { if (!old) setFailed(key) }
    const slow = setTimeout(fail, 10_000) // never wait for ever; a later answer still counts
    getQuote({ arrive, leave, rooms: String(+rooms) }).then((quote) => { if (!old) setGot({ key, quote }) }, fail).finally(() => clearTimeout(slow))
    return () => { old = true; clearTimeout(slow) }
  }, [ask.kind, key, today]) // eslint-disable-line react-hooks/exhaustive-deps
  const offer = got?.quote // the extras stay on the screen while a new price loads
  const offered = EXTRAS.filter((k) => offer?.extras[k] != null)
  const chosen = offered.filter((k) => extras.includes(k))
  const stay = quote?.totals[f.room_type || 'any']
  const wrong = ask.kind === 'room' ? guestError(f) : '' // said at once, and no price for a stay that cannot be booked
  const unpriced = priced && !quote && !wrong // no total on the screen yet: Send waits for it
  const total = stay === undefined ? null : stay + chosen.reduce((sum, k) => sum + offer!.extras[k]!, 0)
  const field = (k: string) => ({
    value: f[k], onChange: (e: { target: { value: string } }) => { setF(change(f, k, e.target.value, picked)); act.clear(); setVague(''); setBadName('') },
  })
  const send = (another = false) => act.run(async () => {
    const r = await api<{ rooms: string[]; mail: boolean; total: number | null; currency: string | null; token: string | null; booking_number: string | null; can_cancel: boolean }>('/website/requests', ask.kind === 'message' ? f : {
      ...f, room_type: f.room_type || null, rooms: +f.rooms, adults: +f.adults, children: +f.children, extras: chosen, another,
      shown_total: total, shown_currency: total === null ? null : quote!.currency,
    }).catch((e) => {
      if (e.code === 'PRICE_CHANGED') setAgain(again + 1)
      throw e
    })
    setMine(r.token ? { token: r.token, can_cancel: r.can_cancel } : null)
    onSent?.(ask.kind === 'message' ? 'message' : r.rooms.length ? 'booked' : 'noRoom')
    if (ask.kind === 'message') return t('hotel.ask.sent')
    if (!r.rooms.length) return t('hotel.ask.noRoom') + (r.booking_number ? ` ${t('hotel.ask.requestNumber', { number: r.booking_number })}` : '')
    return t('hotel.ask.booked', { count: r.rooms.length, rooms: r.rooms.join(', ') }) + (r.booking_number ? ` ${t('hotel.ask.number', { number: r.booking_number })}` : '') + ` ${t('hotel.ask.total', { price: money(r.total!, r.currency!) })}` + (r.mail ? ` ${t('hotel.ask.mail')}` : '')
  })

  if (act.msg) return (
    <>
      <p role="status" tabIndex={-1} className={s.sent} ref={focus}>{act.msg}</p>
      {mine && <a className={s.mine} href={`/hotel/booking/#${mine.token}`}>{t(mine.can_cancel ? 'hotel.mine.open' : 'hotel.mine.see')}</a>}
    </>
  )
  const submit = () => {
    const what = ask.kind === 'message' ? missing(f.message, ask.topic) : ''
    setVague(what)
    if (what) box.current?.focus()
    else if (!wrong && (quote || ask.kind === 'message')) send()
  }
  // On the click (Enter makes one too), so our words come before the pop-ups of the browser for the other fields.
  const checkName = (e: MouseEvent) => {
    setF(fixCounts)
    const what = nameError(f.name)
    setBadName(what)
    if (!what) return
    e.preventDefault()
    nameBox.current!.focus()
  }
  // No name="" on the inputs: even without JavaScript nothing typed here can end up in the address bar.
  return (
    <form aria-label={label ?? t(`hotel.ask.${ask.kind}Title`)} onSubmit={(e) => { e.preventDefault(); submit() }}>
      <label>{t('hotel.contactPage.name')}<input ref={nameBox} required autoComplete="name" placeholder={t('ph.name')} {...field('name')}
        aria-invalid={!!badName} aria-describedby={badName ? nameId : undefined} /></label>
      {badName && <p id={nameId} role="alert">{t(`hotel.ask.${badName}`)}</p>}
      <EmailField {...field('email')} />
      {ask.kind === 'message' ? (
        <>
          <label>{t('hotel.contactPage.message')}<textarea ref={box} aria-required rows={5} maxLength={1000} placeholder={t(`ph.${ask.topic ?? 'message'}`)} {...field('message')}
            aria-invalid={!!vague} aria-describedby={vague ? vagueId : undefined} /></label>
          {vague && <p id={vagueId} role="alert">{t(`hotel.ask.${vague}`)}</p>}
        </>
      ) : (
        <>
          <label>{t('hotel.ask.roomType')}
            <select {...field('room_type')}>
              <option value="">{t('hotel.ask.any')}</option>
              {['standard', 'regular', 'deluxe'].map((k) => <option key={k} value={k}>{t(`hotel.${k}`)}</option>)}
            </select>
          </label>
          <label>{t('hotel.checkIn')}<input type="date" required min={today} max={day(today, 365)} {...field('arrive')} /></label>
          <label>{t('hotel.checkOut')}<input type="date" required min={day(f.arrive || today, 1)} max={day(f.arrive || today, 30)} {...field('leave')} /></label>
          <Counts f={f} set={(k, value) => field(k).onChange({ target: { value } })} />
          {offered.length > 0 && (
            <fieldset className={s.extras}>
              <legend>{t('hotel.extras.title')}</legend>
              {offered.map((k) => (
                <label key={k}>
                  <input type="checkbox" checked={extras.includes(k)} onChange={(e) => { setExtras(e.target.checked ? [...extras, k] : extras.filter((x) => x !== k)); act.clear() }} />
                  {t('hotel.extras.with', { extra: t(`hotel.extras.${k}`), price: money(offer!.extras[k]!, offer!.currency) })}
                </label>
              ))}
              <p>{t('hotel.extras.note')}</p>
            </fieldset>
          )}
          <div className={s.total}>
            <div role="status">
              {unpriced && failed !== key && <p>{t('hotel.price.checking')}</p>}
              {!wrong && quote && (total === null ? <p>{t('hotel.price.notFree')}</p> : (
                <>
                  <p><b>{t('hotel.price.total', { price: money(total, quote.currency), count: quote.nights })}</b></p>
                  <p><CancelRule until={quote.cancel_until} /></p>
                  {quote.sample && <p>{t('hotel.price.sample')}</p>}
                </>
              ))}
            </div>
            {unpriced && failed === key && (
              <>
                <p role="alert">{t('hotel.price.failed')}</p>
                {/* the button goes away when pressed, so the focus moves to the one that now waits */}
                <button type="button" className={s.retry} onClick={() => { setAgain(again + 1); sendButton.current?.focus() }}>{t('hotel.price.again')}</button>
              </>
            )}
          </div>
        </>
      )}
      {(wrong || act.err) && <p role="alert">{t(wrong || (act.err === 'errors.TOO_MANY' ? 'hotel.ask.tooMany' : act.err))}</p>}
      {!wrong && act.err === 'errors.ALREADY_BOOKED' && (
        <div className={s.answers}>
          {/* both go away when pressed, so the focus moves to Send. Any change in the form takes the question away. */}
          <button type="button" className={s.retry} onClick={() => { send(true); sendButton.current?.focus() }}>{t('hotel.ask.another')}</button>
          <button type="button" className={s.retry} onClick={() => { act.clear(); sendButton.current?.focus() }}>{t('hotel.ask.notAnother')}</button>
        </div>
      )}
      <button ref={sendButton} className={s.gold} aria-disabled={act.busy || unpriced} onClick={checkName}>{t(ask.kind === 'room' ? 'hotel.ask.sendRoom' : 'hotel.contactPage.send')}</button>
    </form>
  )
}

// Escape and a click outside a pop-up. Pressed inside and let go outside (while marking text) is no click outside.
let pressedOutside = false
const outside = (e: MouseEvent<HTMLDialogElement>) => {
  const b = e.currentTarget.getBoundingClientRect()
  return e.target === e.currentTarget && (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom)
}
const wayOut = (leave: () => void) => ({
  // The key itself is stopped: Chrome closes a dialog on the second Escape without asking the page.
  onKeyDown: (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); if (!e.repeat) leave() } },
  onCancel: (e: SyntheticEvent) => { e.preventDefault(); leave() }, // Back on Android
  onMouseDown: (e: MouseEvent<HTMLDialogElement>) => { pressedOutside = outside(e) },
  onClick: (e: MouseEvent<HTMLDialogElement>) => { if (pressedOutside && outside(e)) leave() },
})

const PAGES = { home: '/hotel/', rooms: '/hotel/rooms/', amenities: '/hotel/amenities/', restaurant: '/hotel/restaurant/', gallery: '/hotel/gallery/', contact: '/hotel/contact/', booking: '/hotel/booking/' }

export default function HotelShell({ here, photo, title, text, action, children }: {
  here?: keyof typeof PAGES; photo: string; title: [string, string]; text: string
  action?: ReactNode; children: (ask: (a: Ask) => void) => ReactNode
}) {
  const { t } = useTranslation()
  const hotel = useHotel()?.name
  // The page's own title comes from page.tsx; the hotel's name is known only now.
  useEffect(() => {
    if (!hotel) return
    const own = document.title
    document.title = here === 'home' ? hotel : `${own} | ${hotel}`
    return () => { document.title = own }
  }, [hotel, here])
  const page = useRef<HTMLDivElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const sure = useRef<HTMLDialogElement>(null)
  const opener = useRef<HTMLElement | null>(null) // Safari does not focus a button that is clicked, so the browser alone cannot go back to it
  const [ask, setAsk] = useState<Ask | null>(null)
  const [sent, setSent] = useState<Sent | null>(null)
  const [state, setState] = useState<State>({ changed: false, busy: false })
  const shut = () => { // all in one step, so the page is free at once
    sure.current!.close()
    dialog.current!.close()
    opener.current?.focus({ preventScroll: true })
  }
  // Every way out of the box comes here.
  const close = () => {
    if (state.busy) return
    if (state.changed && !sent) sure.current!.showModal()
    else shut()
  }
  const closed = () => {
    sure.current!.close() // Android can close the box by force
    setAsk(null)
    setSent(null)
    setState({ changed: false, busy: false })
  }

  useEffect(() => {
    const seen = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (!e.isIntersecting) return
      e.target.setAttribute('data-on', '')
      seen.unobserve(e.target)
    }), { rootMargin: '0px 0px -12% 0px' })
    page.current!.querySelectorAll('[data-r]').forEach((el) => seen.observe(el))
    return () => seen.disconnect()
  }, [])

  useEffect(() => { if (ask) dialog.current!.showModal() }, [ask])

  return (
    <div ref={page} className={`${serif.variable} ${script.variable} ${s.page}`}>
      <header className={here === 'home' ? s.hero : `${s.hero} ${here ? s.short : s.alone}`}>
        <div className={s.heroPhoto}><img src={`/hotel/${photo}.jpg`} alt="" fetchPriority="high" /></div>
        <div className={s.bar}>
          <a className={s.logo} href={PAGES.home}>{hotel ?? t('hotel.home')}</a>
          <nav aria-label={t('hotel.menu')}>
            {Object.entries(PAGES).map(([k, href]) => (
              <a key={k} href={href} aria-current={k === here ? 'page' : undefined}>{t(`hotel.${k}`)}</a>
            ))}
          </nav>
        </div>
        <div className={s.welcome}>
          <h1><span><span>{title[0]}</span></span> <span><span>{title[1]}</span></span></h1>
          <p>{rich(text)}</p>
          {action}
        </div>
      </header>

      <main onClickCapture={(e) => { opener.current = (e.target as Element).closest('button') }}>{children(setAsk)}</main>

      <footer className={s.foot}><ContactLines /><p>{hotel && `${hotel}. `}{t('hotel.foot')}</p></footer>

      <dialog ref={dialog} className={s.dialog} aria-labelledby="ask-title" onClose={closed} {...wayOut(close)}>
        {ask && (
          <>
            <h2 id="ask-title">{t(sent ? `hotel.ask.done.${sent}` : `hotel.ask.${ask.kind}Title`)}</h2>
            {!sent && <p>{t(`hotel.ask.${ask.kind}Text`)}</p>}
            <RequestForm ask={ask} onSent={setSent} onState={setState} />
            <button type="button" className={s.close} aria-disabled={state.busy} onClick={close}>{t('hotel.close')}</button>
            {/* last, so the box opens with the focus on the name */}
            <button type="button" className={s.x} aria-label={t('hotel.close')} aria-disabled={state.busy} onClick={close}><span aria-hidden="true">×</span></button>
          </>
        )}
      </dialog>

      <dialog ref={sure} role="alertdialog" className={s.dialog} aria-labelledby="sure-title" aria-describedby="sure-text" {...wayOut(() => sure.current!.close())}>
        <h2 id="sure-title">{t('hotel.ask.sure')}</h2>
        <p id="sure-text">{t('hotel.ask.sureText')}</p>
        <div className={s.answers}>
          <button type="button" className={s.gold} onClick={() => sure.current!.close()}>{t('hotel.ask.keep')}</button>
          <button type="button" className={s.retry} onClick={shut}>{t('hotel.ask.leave')}</button>
        </div>
      </dialog>
    </div>
  )
}
