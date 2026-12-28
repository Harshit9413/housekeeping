'use client'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import HotelShell, { Backdrop, day, Photo, rich, STAY, Title } from './HotelShell'
import { useAction } from './ui'
import s from './Hotel.module.css'

const ROOMS = ['standard', 'regular', 'deluxe'] as const
const focus = (el: HTMLElement | null) => el?.focus() // outside the page, so it runs once and not on every redraw

// The guest website. Room buttons book a free room, the others write to the front desk; nothing is paid here.
export default function Hotel() {
  const { t } = useTranslation()
  const checkIn = useRef<HTMLInputElement>(null)
  const [stay, setStay] = useState(STAY)
  const [found, setFound] = useState<{ stay: typeof STAY; free: string[] }>()
  const act = useAction()
  const [today, setToday] = useState<string>() // set in the browser: the built page may be days old

  useEffect(() => setToday(day(undefined, 0)), [])

  const field = (k: keyof typeof STAY) => ({
    value: stay[k], onChange: (e: { target: { value: string } }) => setStay({ ...stay, [k]: e.target.value }),
  })
  const search = () => act.run(async () => {
    const { arrive, leave, rooms } = stay
    setFound({ stay, free: await api<string[]>(`/website/free?${new URLSearchParams({ arrive, leave, rooms })}`) })
    return ''
  })
  const free = found?.stay === stay ? found.free : null // other dates typed since: the old answer goes away
  const toDates = () => {
    checkIn.current!.focus({ preventScroll: true })
    checkIn.current!.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }

  return (
    <HotelShell here="home" photo="hero" title={[t('hotel.hero1'), t('hotel.hero2')]} text={t('hotel.heroText')}
      action={<button type="button" className={s.gold} onClick={toDates}>{t('hotel.bookRoom')}</button>}>
      {(ask) => (
        <>
          <form className={s.search} aria-label={t('hotel.searchForm')} onSubmit={(e) => { e.preventDefault(); search() }}>
            <label>{t('hotel.checkIn')}
              <input ref={checkIn} type="date" required min={today} max={today && day(today, 365)} {...field('arrive')} />
            </label>
            <label>{t('hotel.checkOut')}
              <input type="date" required min={today && day(stay.arrive || today, 1)} max={today && day(stay.arrive || today, 30)} {...field('leave')} />
            </label>
            <fieldset>
              <legend>{t('hotel.guests')}</legend>
              <div>
                {([['rooms', 1], ['adults', 1], ['children', 0]] as const).map(([k, min]) => (
                  <label key={k}><input type="number" required min={min} max={9} {...field(k)} /> {t(`hotel.${k}`)}</label>
                ))}
              </div>
            </fieldset>
            <button type="submit" aria-disabled={act.busy}>{t('hotel.search')}</button>
          </form>
          {act.err && <p role="alert" className={s.found}>{t(act.err)}</p>}
          {free && (
            <section className={s.found} aria-labelledby="found">
              <h2 id="found" tabIndex={-1} ref={focus}>{t(free.length ? 'hotel.found.title' : 'hotel.found.none')}</h2>
              <ul>
                {ROOMS.map((k) => (
                  <li key={k}>
                    <b>{t(`hotel.${k}`)}</b> <span>{t(free.includes(k) ? 'hotel.found.free' : 'hotel.found.full')}</span>
                    {free.includes(k) && <button type="button" className={s.gold} aria-label={t('hotel.found.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', ...stay, room_type: k })}>{t('hotel.bookNow')}</button>}
                  </li>
                ))}
              </ul>
              {!ROOMS.some((k) => free.includes(k)) && (
                <>
                  <p>{t(free.length ? 'hotel.found.mixText' : 'hotel.found.noneText')}</p>
                  <button type="button" className={s.gold} onClick={() => ask({ kind: 'room', ...stay, room_type: '' })}>{t(free.length ? 'hotel.found.mix' : 'hotel.found.askDesk')}</button>
                </>
              )}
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
                  <button type="button" aria-label={t('hotel.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', ...stay, room_type: k })}>{t('hotel.bookNow')}</button>
                </li>
              ))}
            </ul>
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
              <button type="button" data-r="up" className={s.gold} onClick={() => ask({ kind: 'message', message: t('hotel.ask.spa') })}>{t('hotel.bookSpa')}</button>
            </div>
          </section>

          <section className={`${s.dark} ${s.food}`}>
            <Backdrop name="food-back" />
            <div className={s.words}>
              <Title>{t('hotel.foodTitle')}</Title>
              <p data-r="left">{t('hotel.foodText')}</p>
              <button type="button" data-r="up" className={s.gold} onClick={() => ask({ kind: 'message', message: t('hotel.ask.table') })}>{t('hotel.bookTable')}</button>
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
