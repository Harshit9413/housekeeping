'use client'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import HotelShell, { Backdrop, Photo, RequestForm, rich, STAY, Title } from './HotelShell'
import s from './Hotel.module.css'

// The inner pages of the guest website. Same rule as the home page: buttons send a request to the front desk.
const ROOMS = ['standard', 'regular', 'deluxe'] as const

export function RoomsPage() {
  const { t } = useTranslation()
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
                <ul className={s.ticks}>
                  {['a', 'b', 'c'].map((f) => <li key={f}>{t(`hotel.roomsPage.${k}.${f}`)}</li>)}
                </ul>
                <button type="button" className={s.gold} aria-label={t('hotel.bookThis', { room: t(`hotel.${k}`) })} onClick={() => ask({ kind: 'room', room_type: k, ...STAY })}>{t('hotel.bookNow')}</button>
              </div>
            </section>
          ))}
          <section className={s.glance}>
            <Title>{t('hotel.roomsPage.glance')}</Title>
            <table data-r="up">
              <thead>
                <tr><th scope="col">{t('hotel.roomsPage.extra')}</th>{ROOMS.map((k) => <th key={k} scope="col">{t(`hotel.${k}`)}</th>)}</tr>
              </thead>
              <tbody>
                {([['wifi', 0], ['breakfast', 0], ['desk', 1], ['sofa', 2], ['late', 2]] as const).map(([k, from]) => (
                  <tr key={k}>
                    <th scope="row">{t(`hotel.roomsPage.${k}`)}</th>
                    {ROOMS.map((room, i) => <td key={room}>{t(i >= from ? 'hotel.roomsPage.yes' : 'hotel.roomsPage.no')}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
            <p>{t('hotel.roomsPage.sample')}</p>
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
              <button type="button" className={s.gold} onClick={() => ask({ kind: 'message', message: t('hotel.ask.spa') })}>{t('hotel.bookSpa')}</button>
            </div>
          </section>
          <section className={s.day}>
            <Title>{t('hotel.amenitiesPage.day')}</Title>
            <ol data-r="line">
              {['07:30', '10:00', '13:00', '16:00', '20:00'].map((time, i) => (
                <li key={time} data-r={i % 2 ? 'right' : 'left'}>
                  <time>{time}</time><h3>{t(`hotel.amenitiesPage.d${i + 1}`)}</h3><p>{t(`hotel.amenitiesPage.d${i + 1}Text`)}</p>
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
              <button type="button" className={s.gold} onClick={() => ask({ kind: 'message', message: t('hotel.ask.table') })}>{t('hotel.bookTable')}</button>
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
  return (
    <HotelShell here="contact" photo="garden" title={[t('hotel.contactPage.t1'), t('hotel.contactPage.t2')]} text={t('hotel.contactPage.text')}>
      {() => (
        <section className={s.contact}>
          <div data-r="left">
            <Title>{t('hotel.contactPage.write')}</Title>
            <RequestForm ask={{ kind: 'message', message: '' }} label={t('hotel.contactPage.write')} />
          </div>
          <div data-r="right">
            <Title>{t('hotel.contactPage.faq')}</Title>
            {[1, 2, 3, 4].map((n) => (
              <details key={n} name="faq" open={n === 1}>
                <summary>{t(`hotel.contactPage.q${n}`)}</summary><p>{t(`hotel.contactPage.a${n}`)}</p>
              </details>
            ))}
          </div>
        </section>
      )}
    </HotelShell>
  )
}
