'use client'
import { useEffect, useRef, useState } from 'react'
import { clock, date } from './dates'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import HotelShell, { Backdrop, CancelRule, ContactLines, EmailField, focus, money, PerNight, Photo, RequestForm, rich, savedStay, Title, usePrices } from './HotelShell'
import { useAction } from './ui'
import s from './Hotel.module.css'

// The inner pages of the guest website. Same rule as the home page: buttons send a request to the front desk.
const ROOMS = ['standard', 'regular', 'deluxe'] as const

/** Every wrong address, for guests and for staff. */
export function NotFoundPage() {
  const { t } = useTranslation()
  return (
    <HotelShell photo="terrace" title={[t('hotel.lost.t1'), t('hotel.lost.t2')]} text={t('hotel.lost.text')}
      action={<div className={s.ways}><a className={s.gold} href="/hotel/">{t('hotel.lost.home')}</a><a href="/login">{t('hotel.lost.staff')}</a></div>}>
      {() => null}
    </HotelShell>
  )
}

export function RoomsPage() {
  const { t } = useTranslation()
  const prices = usePrices()
  return (
    <HotelShell here="rooms" photo="deluxe" title={[t('hotel.roomsPage.t1'), t('hotel.roomsPage.t2')]} text={t('hotel.roomsPage.text')}>
      {(ask) => (
        <>
          {ROOMS.map((k, i) => (
            <section key={k} className={s.stay}>
              <Photo name={k} kind={i % 2 ? 'fall' : 'wipe'} alt={t(`hotel.${k}Alt`)} />
              <div className={s.words} data-r={i % 2 ? 'left' : 'right'}>
                <Title>{t(`hotel.${k}`)}</Title>
                <p>{rich(t(`hotel.${k}Text`))}</p>
                <PerNight room={k} prices={prices} />
                <ul className={s.ticks}>
                  {['a', 'b', 'c'].map((f) => <li key={f}>{t(`hotel.roomsPage.${k}.${f}`)}</li>)}
                </ul>
                <button type="button" className={s.gold} aria-label={t('hotel.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', room_type: k, ...savedStay(prices?.today) })}>{t('hotel.bookNow')}</button>
              </div>
            </section>
          ))}
          <section className={s.glance}>
            <Title>{t('hotel.roomsPage.glance')}</Title>
            <div className={s.scroll} role="region" tabIndex={0} aria-label={t('hotel.roomsPage.glance')}>
            <table data-r="up">
              <thead>
                <tr><th scope="col">{t('hotel.roomsPage.extra')}</th>{ROOMS.map((k) => <th key={k} scope="col">{t(`hotel.${k}`)}</th>)}</tr>
              </thead>
              <tbody>
                {prices && (
                  <tr>
                    <th scope="row">{t('hotel.price.row')}</th>
                    {ROOMS.map((room) => <td key={room}>{money(prices[room], prices.currency)}</td>)}
                  </tr>
                )}
                {([['wifi', 0], ['breakfast', 0], ['desk', 1], ['sofa', 2], ['late', 2]] as const).map(([k, from]) => (
                  <tr key={k}>
                    <th scope="row">{t(`hotel.roomsPage.${k}`)}</th>
                    {ROOMS.map((room, i) => <td key={room}>{t(i >= from ? 'hotel.roomsPage.yes' : 'hotel.roomsPage.no')}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
            <p>{t('hotel.roomsPage.sample')} {prices?.sample && t('hotel.price.sample')}</p>
          </section>
        </>
      )}
    </HotelShell>
  )
}

export function AmenitiesPage() {
  const { t } = useTranslation()
  return (
    <HotelShell here="amenities" photo="pool-sun" title={[t('hotel.amenitiesPage.t1'), t('hotel.amenitiesPage.t2')]} text={t('hotel.amenitiesPage.text')}>
      {(ask) => (
        <>
          <section className={s.places}>
            <Title>{t('hotel.amenitiesPage.places')}</Title>
            <ul>
              {['pool', 'terrace', 'garden', 'reception'].map((k) => (
                <li key={k} data-r="card">
                  <img src={`/hotel/${k}.jpg`} alt={t(`hotel.photo.${k}`)} loading="lazy" />
                  <div><h3>{t(`hotel.amenitiesPage.${k}`)}</h3><p>{t(`hotel.amenitiesPage.${k}Text`)}</p></div>
                </li>
              ))}
            </ul>
          </section>
          <section className={`${s.dark} ${s.spa}`}>
            <Backdrop name="spa-back" />
            <div className={s.pair}>
              <Photo name="spa-2" kind="rise" alt={t('hotel.spa2Alt')} />
              <Photo name="spa-1" kind="fall" alt={t('hotel.spa1Alt')} />
            </div>
            <div className={s.words} data-r="right">
              <Title>{t('hotel.spaTitle')}</Title>
              <p>{rich(t('hotel.spaText'))}</p>
              <button type="button" className={s.gold} onClick={() => ask({ kind: 'message', message: '', topic: 'spa' })}>{t('hotel.bookSpa')}</button>
            </div>
          </section>
          <section className={s.day}>
            <Title>{t('hotel.amenitiesPage.day')}</Title>
            <ol data-r="line">
              {['07:30', '10:00', '13:00', '16:00', '20:00'].map((time, i) => (
                <li key={time} data-r={i % 2 ? 'right' : 'left'}>
                  <time dateTime={time}>{clock(time)}</time><h3>{t(`hotel.amenitiesPage.d${i + 1}`)}</h3><p>{t(`hotel.amenitiesPage.d${i + 1}Text`)}</p>
                </li>
              ))}
            </ol>
          </section>
        </>
      )}
    </HotelShell>
  )
}

export function RestaurantPage() {
  const { t } = useTranslation()
  return (
    <HotelShell here="restaurant" photo="restaurant" title={[t('hotel.restaurantPage.t1'), t('hotel.restaurantPage.t2')]} text={t('hotel.foodText')}>
      {(ask) => (
        <>
          <section className={s.menu}>
            <Title>{t('hotel.restaurantPage.menu')}</Title>
            <p>{t('hotel.restaurantPage.sample')}</p>
            <div>
              {['starters', 'mains'].map((part, i) => (
                <div key={part} data-r={i ? 'right' : 'left'}>
                  <h3>{t(`hotel.restaurantPage.${part}`)}</h3>
                  <dl>
                    {[1, 2, 3, 4].map((n) => (
                      <div key={n}><dt>{t(`hotel.restaurantPage.${part}${n}`)}</dt><dd>{t(`hotel.restaurantPage.${part}${n}Text`)}</dd></div>
                    ))}
                  </dl>
                </div>
              ))}
            </div>
          </section>
          <section className={`${s.dark} ${s.sweets}`}>
            <Backdrop name="food-back" />
            <div>
              <Title>{t('hotel.restaurantPage.sweets')}</Title>
              <ul>
                {['tart', 'dessert', 'cake'].map((k) => (
                  <li key={k} data-r="card">
                    <div><img src={`/hotel/${k}.jpg`} alt={t(`hotel.photo.${k}`)} loading="lazy" /></div>
                    <h3>{t(`hotel.restaurantPage.${k}`)}</h3><p>{t(`hotel.restaurantPage.${k}Text`)}</p>
                  </li>
                ))}
              </ul>
              <button type="button" className={s.gold} onClick={() => ask({ kind: 'message', message: '', topic: 'table' })}>{t('hotel.bookTable')}</button>
            </div>
          </section>
        </>
      )}
    </HotelShell>
  )
}

const PHOTOS = [
  ['terrace', 'photo.terrace'], ['pool', 'photo.pool'], ['deluxe', 'deluxeAlt'], ['spa-1', 'spa1Alt'], ['restaurant', 'foodAlt'], ['tart', 'photo.tart'],
  ['garden', 'photo.garden'], ['reception', 'photo.reception'], ['regular', 'regularAlt'], ['dessert', 'photo.dessert'], ['pool-sun', 'photo.pool-sun'], ['cake', 'photo.cake'],
] as const

export function GalleryPage() {
  const { t } = useTranslation()
  const viewer = useRef<HTMLDialogElement>(null)
  const [at, setAt] = useState(0)
  const move = (by: number) => setAt((i) => (i + by + PHOTOS.length) % PHOTOS.length)
  const [name, alt] = PHOTOS[at]
  return (
    <HotelShell here="gallery" photo="terrace" title={[t('hotel.galleryPage.t1'), t('hotel.galleryPage.t2')]} text={t('hotel.galleryPage.text')}>
      {() => (
        <section className={s.gallery}>
          <Title>{t('hotel.galleryPage.look')}</Title>
          <ul>
            {PHOTOS.map(([n, a], i) => (
              <li key={n} data-r="card">
                <button type="button" aria-label={t('hotel.galleryPage.open', { photo: t(`hotel.${a}`) })} onClick={() => { setAt(i); viewer.current!.showModal() }}>
                  <img src={`/hotel/${n}.jpg`} alt="" loading="lazy" />
                </button>
              </li>
            ))}
          </ul>
          <dialog ref={viewer} className={s.viewer} aria-label={t('hotel.galleryPage.viewer')}
            onKeyDown={(e) => { if (e.key === 'ArrowRight') move(1); if (e.key === 'ArrowLeft') move(-1) }}>
            <img key={name} src={`/hotel/${name}.jpg`} alt="" />
            <p aria-live="polite">{t('hotel.galleryPage.count', { n: at + 1, all: PHOTOS.length, photo: t(`hotel.${alt}`) })}</p>
            <form method="dialog">
              <button type="button" className={s.gold} onClick={() => move(-1)}>{t('hotel.galleryPage.back')}</button>
              <button type="button" className={s.gold} onClick={() => move(1)}>{t('hotel.galleryPage.next')}</button>
              <button className={s.gold}>{t('hotel.close')}</button>
            </form>
          </dialog>
        </section>
      )}
    </HotelShell>
  )
}

export function ContactPage() {
  const { t } = useTranslation()
  const prices = usePrices()
  return (
    <HotelShell here="contact" photo="garden" title={[t('hotel.contactPage.t1'), t('hotel.contactPage.t2')]} text={t('hotel.contactPage.text')}>
      {() => (
        <section className={s.contact}>
          <div data-r="left">
            <Title>{t('hotel.contactPage.write')}</Title>
            <RequestForm ask={{ kind: 'message', message: '' }} label={t('hotel.contactPage.write')} />
            <ContactLines />
          </div>
          <div data-r="right">
            <Title>{t('hotel.contactPage.faq')}</Title>
            {[1, 2, 3, 4].map((n) => (
              <details key={n} name="faq" open={n === 1}>
                <summary>{t(`hotel.contactPage.q${n}`)}</summary><p>{t(`hotel.contactPage.a${n}`)}</p>
              </details>
            ))}
            {prices && (
              <details name="faq">
                <summary>{t('hotel.contactPage.q5')}</summary><p>{t('hotel.contactPage.a5', { count: prices.free_cancel_days })} {prices.sample && t('hotel.price.sampleRule')}</p>
              </details>
            )}
          </div>
        </section>
      )}
    </HotelShell>
  )
}

type Booking = {
  status: 'booked' | 'waiting' | 'answered' | 'cancelled'; name: string; room_type: string | null; arrive: string; leave: string; rooms: number; adults: number; children: number
  room_numbers: string[] | null; extras: string[]; total: number | null; currency: string | null; cancel_until: string | null; can_cancel: boolean; booking_number: string | null
}

/** For a guest who lost the link. The answer is the same whether or not there is a booking, so it tells a stranger nothing. */
function FindBooking() {
  const { t } = useTranslation()
  const [email, setEmail] = useState('')
  const act = useAction()
  if (act.msg) return (
    <>
      <h2>{t('hotel.find.sentTitle')}</h2>
      <p role="status" tabIndex={-1} ref={focus}>{act.msg}</p>
      <p className={s.notice}>{t('hotel.find.wait')}</p>
    </>
  )
  return (
    <form aria-labelledby="find" onSubmit={(e) => {
      e.preventDefault()
      act.run(async () => { await api('/website/booking/find', { email }); return t('hotel.find.sent') })
    }}>
      <h2 id="find">{t('hotel.find.title')}</h2>
      <p>{t('hotel.find.text')}</p>
      <EmailField value={email} onChange={(e) => setEmail(e.target.value)} />
      {act.err && <p role="alert">{t(act.err)}</p>}
      <button className={s.gold} aria-disabled={act.busy}>{t('hotel.find.send')}</button>
    </form>
  )
}

/** The menu's My Booking page: without a code it finds one by email. Behind the private link in the email. The code is after the # (never sent in a URL), like the room QR page. */
export function BookingPage() {
  const { t } = useTranslation()
  const [b, setB] = useState<Booking | null>(null)
  const [err, setErr] = useState('')
  const [find, setFind] = useState(false)
  const [step, setStep] = useState<'' | 'sure' | 'kept'>('')
  const act = useAction()
  const code = () => location.hash.slice(1)

  const load = () => {
    const token = code()
    setB(null)
    setStep('')
    setErr('')
    setFind(!token)
    // An answer for a link that is no longer the open one is dropped.
    if (token) api<Booking>('/website/booking', { token }).then(
      (x) => { if (code() === token) setB(x) },
      (e) => {
        if (code() !== token) return
        const wrong = ['NOT_FOUND', 'BAD_INPUT'].includes(e.code)
        setErr(wrong ? 'hotel.mine.noLink' : errorKey(e))
        setFind(wrong)
      })
  }
  useEffect(() => {
    load()
    addEventListener('hashchange', load)
    return () => removeEventListener('hashchange', load)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const cancel = () => act.run(async () => {
    try {
      setB(await api<Booking>('/website/booking/cancel', { token: code() }))
    } catch (e) {
      if (errorKey(e) === 'errors.TOO_LATE') load() // the page said it was still possible: show what is true now
      throw e
    }
    setStep('')
    return t('hotel.mine.cancelDone')
  })

  const rows = b && ([
    ['code', b.booking_number],
    ['room', b.room_type ? t(`hotel.${b.room_type}`) : t('hotel.ask.any')],
    ['number', b.status === 'booked' && b.room_numbers?.join(', ')],
    ['dates', t('hotel.mine.stay', { arrive: date(b.arrive), leave: date(b.leave) })],
    ['guests', t('websiteRequests.counts', b)],
    ['extras', b.extras.map((k) => t(`hotel.extras.${k}`)).join(', ')],
    ['total', b.total !== null && money(b.total, b.currency!)],
  ] as const).filter(([, v]) => v)

  return (
    <HotelShell here="booking" photo="hero" title={[t('hotel.mine.t1'), t('hotel.mine.t2')]} text={t('hotel.mine.text')}>
      {() => (
        <div className={s.desk}>
        <section className={s.booking}>
          {/* always in the page, so a screen reader hears the answer when it comes */}
          <p role="status" className={b || err || find ? 'sr-only' : ''}>{b ? t(`hotel.mine.${b.status}`, { name: b.name }) : err || find ? '' : t('app.loading')}</p>
          {err && <p role="alert">{t(err)}</p>}
          {err && !find && <button type="button" className={s.gold} onClick={load}>{t('hotel.mine.again')}</button>}
          {find && <FindBooking />}
          {b && (
            <>
              <h2>{t(`hotel.mine.${b.status}`, { name: b.name })}</h2>
              <dl>{rows!.map(([k, v]) => <div key={k}><dt>{t(`hotel.mine.${k}`)}</dt><dd>{v}</dd></div>)}</dl>
              {b.extras.length > 0 && b.status !== 'cancelled' && <p>{t('hotel.extras.note')}</p>}
              {(b.status === 'waiting' || b.status === 'answered') && <p>{t(`hotel.mine.${b.status}Text`)}</p>}
              {b.status === 'booked' && <p className={s.notice}><CancelRule until={b.can_cancel ? b.cancel_until : null} /></p>}
              {act.err && <p role="alert">{t(act.err)}</p>}
              {b.can_cancel && (step === 'sure' ? (
                <div role="group" aria-labelledby="sure" className={s.sure}>
                  <p id="sure" tabIndex={-1} ref={focus}><b>{t('hotel.mine.sure')}</b></p>
                  <button type="button" className={s.gold} aria-disabled={act.busy} onClick={cancel}>{t('hotel.mine.yes')}</button>
                  <button type="button" className={s.close} onClick={() => setStep('kept')}>{t('hotel.mine.keep')}</button>
                </div>
              ) : <button type="button" className={s.gold} ref={step === 'kept' ? focus : undefined} onClick={() => setStep('sure')}>{t('hotel.mine.cancel')}</button>)}
              {act.msg && b.status === 'cancelled' && <p role="status" tabIndex={-1} ref={focus} className={s.sent}>{act.msg}</p>}
            </>
          )}
        </section>
        <section className={b ? s.help : `${s.help} ${s.wide}`}>
          <h2>{t(b ? 'hotel.mine.goodTitle' : 'hotel.find.howTitle')}</h2>
          <ol>
            {[1, 2, 3].map((n) => (
              <li key={n}>
                <h3>{t(`hotel.${b ? 'mine.good' : 'find.how'}${n}`)}</h3>
                <p>{t(`hotel.${b ? 'mine.good' : 'find.how'}${n}Text`)}</p>
              </li>
            ))}
          </ol>
          <p>{t('hotel.mine.stuck')} <a className={s.mine} href="/hotel/contact/">{t('hotel.mine.contact')}</a></p>
        </section>
        </div>
      )}
    </HotelShell>
  )
}
