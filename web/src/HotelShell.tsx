'use client'
import { Gilda_Display, Sacramento } from 'next/font/google'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import './i18n'
import { useAction } from './ui'
import s from './Hotel.module.css'

// What every page of the guest website shares: menu, top photo, footer and the box that sends a request to the front desk.
const serif = Gilda_Display({ subsets: ['latin'], weight: '400', variable: '--serif' })
const script = Sacramento({ subsets: ['latin'], weight: '400', variable: '--script' })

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

export const STAY = { arrive: '', leave: '', rooms: '1', adults: '2', children: '0' }
export type Ask = ({ kind: 'room'; room_type: string } & typeof STAY) | { kind: 'message'; message: string }

// Books a free room, or sends a message to the front desk. If no room is free it says so: the front desk answers the guest.
export function RequestForm({ ask, label }: { ask: Ask; label?: string }) {
  const { t } = useTranslation()
  const act = useAction()
  const [f, setF] = useState<Record<string, string>>({ name: '', email: '', ...ask })
  const field = (k: string) => ({
    value: f[k], onChange: (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value }),
  })
  const send = () => act.run(async () => {
    const r = await api<{ rooms: string[]; mail: boolean }>('/website/requests', ask.kind === 'message' ? f : {
      ...f, room_type: f.room_type || null, rooms: +f.rooms, adults: +f.adults, children: +f.children,
    })
    if (ask.kind === 'message') return t('hotel.ask.sent')
    if (!r.rooms.length) return t('hotel.ask.noRoom')
    return t('hotel.ask.booked', { count: r.rooms.length, rooms: r.rooms.join(', ') }) + (r.mail ? ` ${t('hotel.ask.mail')}` : '')
  })

  if (act.msg) return <p role="status" tabIndex={-1} className={s.sent} ref={(el) => el?.focus()}>{act.msg}</p>
  // No name="" on the inputs: even without JavaScript nothing typed here can end up in the address bar.
  return (
    <form aria-label={label ?? t(`hotel.ask.${ask.kind}Title`)} onSubmit={(e) => { e.preventDefault(); send() }}>
      <label>{t('hotel.contactPage.name')}<input required maxLength={80} pattern=".*\S.*" title={t('hotel.ask.nameHint')} autoComplete="name" {...field('name')} /></label>
      <label>{t('hotel.contactPage.email')}<input type="email" required maxLength={120} pattern="[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+" title={t('hotel.ask.emailHint')} autoComplete="email" {...field('email')} /></label>
      {ask.kind === 'message' ? (
        <label>{t('hotel.contactPage.message')}<textarea required rows={5} maxLength={1000} {...field('message')}
          onInput={({ currentTarget: b }) => b.setCustomValidity(b.value && !b.value.trim() ? t('hotel.ask.messageHint') : '')} /></label>
      ) : (
        <>
          <label>{t('hotel.ask.roomType')}
            <select {...field('room_type')}>
              <option value="">{t('hotel.ask.any')}</option>
              {['standard', 'regular', 'deluxe'].map((k) => <option key={k} value={k}>{t(`hotel.${k}`)}</option>)}
            </select>
          </label>
          <label>{t('hotel.checkIn')}<input type="date" required min={day(undefined, 0)} max={day(undefined, 365)} {...field('arrive')} /></label>
          <label>{t('hotel.checkOut')}<input type="date" required min={day(f.arrive || undefined, 1)} max={day(f.arrive || undefined, 30)} {...field('leave')} /></label>
          <div className={s.counts}>
            {([['rooms', 1], ['adults', 1], ['children', 0]] as const).map(([k, min]) => (
              <label key={k}>{t(`hotel.${k}`)}<input type="number" required min={min} max={9} {...field(k)} /></label>
            ))}
          </div>
        </>
      )}
      {act.err && <p role="alert">{t(act.err === 'errors.TOO_MANY' ? 'hotel.ask.tooMany' : act.err)}</p>}
      <button className={s.gold} aria-disabled={act.busy}>{t(ask.kind === 'room' ? 'hotel.ask.sendRoom' : 'hotel.contactPage.send')}</button>
    </form>
  )
}

const PAGES = { home: '/hotel/', rooms: '/hotel/rooms/', amenities: '/hotel/amenities/', restaurant: '/hotel/restaurant/', gallery: '/hotel/gallery/', contact: '/hotel/contact/' }

export default function HotelShell({ here, photo, title, text, action, children }: {
  here: keyof typeof PAGES; photo: string; title: [string, string]; text: string
  action?: ReactNode; children: (ask: (a: Ask) => void) => ReactNode
}) {
  const { t } = useTranslation()
  const page = useRef<HTMLDivElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const [ask, setAsk] = useState<Ask | null>(null)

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
      <header className={here === 'home' ? s.hero : `${s.hero} ${s.short}`}>
        <div className={s.heroPhoto}><img src={`/hotel/${photo}.jpg`} alt="" fetchPriority="high" /></div>
        <div className={s.bar}>
          <p className={s.logo}>{t('hotel.name')}</p>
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

      <main>{children(setAsk)}</main>

      <footer className={s.foot}>{t('hotel.foot')}</footer>

      <dialog ref={dialog} className={s.dialog} aria-labelledby="ask-title" onClose={() => setAsk(null)}>
        {ask && (
          <>
            <h2 id="ask-title">{t(`hotel.ask.${ask.kind}Title`)}</h2>
            <p>{t(`hotel.ask.${ask.kind}Text`)}</p>
            <RequestForm ask={ask} />
            <form method="dialog"><button className={s.close}>{t('hotel.close')}</button></form>
          </>
        )}
      </dialog>
    </div>
  )
}
