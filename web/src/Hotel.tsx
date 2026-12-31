'use client'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import HotelShell, { Backdrop, CancelRule, change, Counts, day, fixCounts, focus, getQuote, guestError, money, PerNight, Photo, rich, savedStay, saveStay, STAY, Title, useHotel, usePrices, type Quote } from './HotelShell'
import { useAction } from './ui'
import s from './Hotel.module.css'

const ROOMS = ['standard', 'regular', 'deluxe'] as const

// The guest website. Room buttons book a free room, the others write to the front desk; nothing is paid here.
export default function Hotel() {
  const { t } = useTranslation()
  const checkIn = useRef<HTMLInputElement>(null)
  const [askDates, setAskDates] = useState(false) // Book Your Room was pressed without dates
  const [stay, setStay] = useState(STAY)
  const picked = useRef(STAY.leave)
  const [found, setFound] = useState<{ stay: typeof STAY; quote: Quote; again: boolean }>()
  const prices = usePrices()
  const act = useAction()
  const [own, setOwn] = useState<string>() // set in the browser: the built page may be days old
  const today = prices?.today ?? own // the hotel's date; the guest's own until it is loaded
  const wrong = guestError(stay) // said at once, and gone as soon as it fits

  const field = (k: keyof typeof STAY) => ({
    value: stay[k], onChange: (e: { target: { value: string } }) => {
      const next = change(stay, k, e.target.value, picked)
      setStay(next)
      if (next.arrive && next.leave) setAskDates(false)
    },
  })
  const search = (stay: typeof STAY, again = false) => act.run(async () => {
    setAskDates(false)
    saveStay(stay)
    setFound(undefined) // a second search shows that it did something, and an error never stands above an old answer
    setFound({ stay, quote: await getQuote(stay), again })
    return ''
  })
  const started = useRef(false)
  useEffect(() => {
    if (started.current) return // React runs this twice while developing
    started.current = true
    setOwn(day(undefined, 0))
    // The search from before a refresh, Back or another page: the same values, asked again for today's rooms and prices.
    const old = savedStay()
    if (old === STAY) return
    setStay(old)
    picked.current = old.leave
    search(old, true)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const quote = found && found.stay === stay ? found.quote : null // other dates or guests typed since: the old answer goes away
  const free = quote && Object.keys(quote.totals)
  const cost = (k: string) => quote && t('hotel.price.for', { price: money(quote.totals[k], quote.currency), count: quote.nights })
  const toDates = () => {
    const form = checkIn.current!.form!
    setAskDates(!stay.arrive || !stay.leave)
    checkIn.current!.focus({ preventScroll: true })
    form.animate({ outline: ['5px solid var(--gold)', '5px solid var(--gold)'] }, 1500) // a still ring for a moment: nothing moves
    requestAnimationFrame(() => form.scrollIntoView({ // the message is in the form by now. A bar higher than the screen starts at its top
      block: form.offsetHeight > innerHeight ? 'start' : 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }))
  }

  return (
    <HotelShell here="home" photo="hero" title={[t('hotel.hero1'), t('hotel.hero2')]} text={t('hotel.heroText', { hotel: useHotel()?.name ?? t('hotel.ours') })}
      action={<button type="button" className={s.gold} onClick={toDates}>{t('hotel.bookRoom')}</button>}>
      {(ask) => (
        <>
          <form className={s.search} aria-label={t('hotel.searchForm')} onSubmit={(e) => { e.preventDefault(); if (!wrong) search(stay) }}>
            {/* always there, so a screen reader says the words when they come */}
            <p role="status" className={s.askDates}>{askDates && t('hotel.askDates')}</p>
            <label>{t('hotel.checkIn')}
              <input ref={checkIn} type="date" required min={today} max={today && day(today, 365)} {...field('arrive')} />
            </label>
            <label>{t('hotel.checkOut')}
              <input type="date" required min={today && day(stay.arrive || today, 1)} max={today && day(stay.arrive || today, 30)} {...field('leave')} />
            </label>
            <fieldset>
              <legend>{t('hotel.guests')}</legend>
              <Counts f={stay} set={(k, value) => field(k).onChange({ target: { value } })} />
            </fieldset>
            <button type="submit" aria-disabled={act.busy} onClick={() => setStay(fixCounts) /* also when Enter is pressed: before the browser checks the fields */}>{t('hotel.search')}</button>
          </form>
          {(wrong || act.err) && <p role="alert" className={s.found}>{t(wrong || act.err)}</p>}
          {free && (
            <section className={s.found} aria-labelledby="found">
              <h2 id="found" tabIndex={-1} ref={found!.again ? undefined : focus /* the page does not jump by itself after a refresh */}>{t(free.length ? 'hotel.found.title' : 'hotel.found.none')}</h2>
              <ul>
                {ROOMS.map((k) => (
                  <li key={k}>
                    <b>{t(`hotel.${k}`)}</b> <span>{t(free.includes(k) ? 'hotel.found.free' : 'hotel.found.full')}{free.includes(k) && <small>{cost(k)}</small>}</span>
                    {free.includes(k) && <button type="button" className={s.gold} aria-label={t('hotel.found.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', ...stay, room_type: k })}>{t('hotel.bookNow')}</button>}
                  </li>
                ))}
              </ul>
              {!ROOMS.some((k) => free.includes(k)) && (
                <>
                  <p>{t(free.length ? 'hotel.found.mixText' : 'hotel.found.noneText')} {free.length > 0 && cost('any')}</p>
                  <button type="button" className={s.gold} onClick={() => ask({ kind: 'room', ...stay, room_type: '' })}>{t(free.length ? 'hotel.found.mix' : 'hotel.found.askDesk')}</button>
                </>
              )}
              {free.length > 0 && <p><CancelRule until={quote!.cancel_until} /> {quote!.sample && t('hotel.price.sample')}</p>}
            </section>
          )}

          <section className={s.rooms}>
            <Title>{t('hotel.roomsTitle')}</Title>
            <p data-r="up">{t('hotel.roomsText')}</p>
            <ul>
              {ROOMS.map((k) => (
                <li key={k} data-r="card">
                  <div className={s.cardPhoto}><img src={`/hotel/${k}.jpg`} alt={t(`hotel.${k}Alt`)} loading="lazy" /></div>
                  <h3>{t(`hotel.${k}`)}</h3>
                  <p>{rich(t(`hotel.${k}Text`))}</p>
                  <PerNight room={k} prices={prices} />
                  <button type="button" aria-label={t('hotel.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', ...stay, room_type: k })}>{t('hotel.bookNow')}</button>
                </li>
              ))}
            </ul>
            {prices?.sample && <p className={s.note}>{t('hotel.price.sample')}</p>}
          </section>

          <section className={`${s.dark} ${s.spa}`}>
            <Backdrop name="spa-back" />
            <div className={s.pair}>
              <Photo name="spa-1" kind="rise" alt={t('hotel.spa1Alt')} />
              <Photo name="spa-2" kind="fall" alt={t('hotel.spa2Alt')} />
            </div>
            <div className={s.words}>
              <Title>{t('hotel.spaTitle')}</Title>
              <p data-r="right">{t('hotel.spaText')}</p>
              <button type="button" data-r="up" className={s.gold} onClick={() => ask({ kind: 'message', message: '', topic: 'spa' })}>{t('hotel.bookSpa')}</button>
            </div>
          </section>

          <section className={`${s.dark} ${s.food}`}>
            <Backdrop name="food-back" />
            <div className={s.words}>
              <Title>{t('hotel.foodTitle')}</Title>
              <p data-r="left">{t('hotel.foodText')}</p>
              <button type="button" data-r="up" className={s.gold} onClick={() => ask({ kind: 'message', message: '', topic: 'table' })}>{t('hotel.bookTable')}</button>
            </div>
            <Photo name="restaurant" kind="wipe" alt={t('hotel.foodAlt')} />
          </section>

          <section className={s.reviews}>
            <Photo name="reception" kind="wipe" alt={t('hotel.reviewAlt')} />
            <div>
              <Title>{t('hotel.reviewTitle')}</Title>
              <figure data-r="stars">
                <figcaption>{t('hotel.reviewName')}
                  <span role="img" aria-label={t('hotel.fiveStars')}>{[0, 1, 2, 3, 4].map((i) => <i key={i} aria-hidden="true">★</i>)}</span>
                </figcaption>
                <blockquote>{t('hotel.reviewText')}</blockquote>
              </figure>
            </div>
          </section>
        </>
      )}
    </HotelShell>
  )
}
