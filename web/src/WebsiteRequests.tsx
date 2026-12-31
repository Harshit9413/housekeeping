'use client'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { date, dateTime } from './dates'
import { EXTRAS, money } from './HotelShell'
import { Alert, Done, Empty, Hero, Skeleton, useAction, useLoad } from './ui'

type Request = { id: string; name: string; email: string; mail: 'sent' | 'failed' | 'guest_only' | 'hotel_only' | null } & (
  | { kind: 'message'; message: string; topic: 'table' | 'spa' | null }
  | { kind: 'room'; room_type: string | null; arrive: string; leave: string; rooms: number; adults: number; children: number
      room_numbers: string[] | null; booking_number: string | null
      extras: (typeof EXTRAS)[number][] | null; total: number | null; currency: string | null; cancelled_at: string | null
      checked_in_at: string | null; checked_out_at: string | null; due_in: boolean; not_ready: string[] | null }
)

// What the guest booked, the same before and after Done. Only what was saved then: an old booking has no total or extras.
function Stay({ r }: { r: Extract<Request, { kind: 'room' }> }) {
  const { t } = useTranslation()
  const old = t('websiteRequests.notRecorded')
  return (
    <>
      {r.booking_number && <p>{t('websiteRequests.number', { number: r.booking_number })}</p>}
      <p className="font-bold">{t('websiteRequests.room', { room: r.room_type ? t(`hotel.${r.room_type}`) : t('websiteRequests.any') })}</p>
      <p>{t('websiteRequests.dates', { arrive: date(r.arrive), leave: date(r.leave) })}</p>
      <p>{t('websiteRequests.counts', r)}</p>
      {(r.total !== null || r.room_numbers) && <p>{t('websiteRequests.total', { price: r.total === null ? old : money(r.total, r.currency!) })}</p>}
      {!r.extras && r.room_numbers && <p>{t('websiteRequests.extrasOld', { extras: old })}</p>}
      {!!r.extras?.length && !r.cancelled_at && <p className="font-bold">{t('websiteRequests.extras', { extras: r.extras.map((k) => t(`hotel.extras.${k}`)).join(', ') })}</p>}
      {r.cancelled_at ? <p className="font-bold text-red-800">{t(r.room_numbers ? 'websiteRequests.cancelled' : 'websiteRequests.takenBack', { rooms: r.room_numbers?.join(', ') })}</p> : (
      <p className="font-bold">{r.room_numbers ? t('websiteRequests.assigned', { rooms: r.room_numbers.join(', ') }) : t('websiteRequests.noRoom')}</p>)}
      <p>{t(`websiteRequests.mail_${r.mail ?? 'none'}`)}</p>
    </>
  )
}

// Room requests and messages guests sent from the hotel website, oldest first.
export function WebsiteRequests() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Request[]>('/website/requests')
  const stays = useLoad<Request[]>('/website/requests?booked=true')
  const past = useLoad<Request[]>('/website/requests?past=true')
  const [sure, setSure] = useState('')
  const act = useAction()

  const change = (r: Request, path: string, body: object, msg: string) => act.run(async () => {
    try {
      await api(`/website/requests/${r.id}/${path}`, body)
    } finally { // also after an error: the card on the screen was old
      load()
      stays.load()
      setSure('')
    }
    return t(msg, { name: r.name })
  })
  // cancelled: what this card shows. The server refuses Done when the guest cancelled since.
  const done = (r: Request) => change(r, 'done', { cancelled: r.kind === 'room' && !!r.cancelled_at }, 'websiteRequests.doneMsg')
  const cancel = (r: Request) => change(r, 'cancel', {}, 'websiteRequests.cancelMsg')

  // From the first day of the stay until the guest is here.
  const checkIn = (r: Request) => r.kind === 'room' && (r.checked_out_at ? <p className="font-bold">{t('websiteRequests.checkedOut', { when: dateTime(r.checked_out_at) })}</p>
    : r.checked_in_at ? <p className="font-bold text-emerald-800">{t('websiteRequests.checkedIn')}</p>
    : r.due_in && (sure === `in ${r.id}` ? (
      <div className="flex flex-wrap gap-2" role="group" aria-label={t('websiteRequests.checkInFor', { name: r.name })}>
        <p className="w-full font-bold">{t('websiteRequests.sureIn', { name: r.name, rooms: r.room_numbers?.join(', ') })}</p>
        {!!r.not_ready?.length && <p className="w-full font-bold text-red-800">{t('websiteRequests.notReady', { rooms: r.not_ready.join(', ') })}</p>}
        <button type="button" className="btn btn-primary btn-sm" aria-disabled={act.busy} onClick={() => change(r, 'checkin', {}, 'websiteRequests.checkedInMsg')}>{t('websiteRequests.checkIn')}</button>
        <button type="button" autoFocus className="btn btn-ghost btn-sm" onClick={() => setSure('')}>{t('websiteRequests.notNow')}</button>
      </div>
    ) : <button type="button" className="btn btn-primary btn-sm" aria-label={t('websiteRequests.checkInFor', { name: r.name })} onClick={() => setSure(`in ${r.id}`)}>{t('websiteRequests.checkIn')}</button>))

  return (
    <section className="space-y-3" aria-labelledby="website-requests">
      <Hero id="website-requests" title={t('websiteRequests.title')} text={t('websiteRequests.hint')} scene="hotel" tint="from-brand-950 to-indigo-900" />
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={2} />}
      {data?.length === 0 && <Empty scene="hotel" title={t('websiteRequests.none')} text={t('websiteRequests.noneText')} />}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((r) => (
          <li key={r.id} className="card min-w-0 space-y-2 wrap-anywhere">
            <h3 className="font-extrabold">{r.name}</h3>
            {r.kind === 'message' ? (
              <>
                <p className="font-bold">{t(`websiteRequests.${r.topic ?? 'message'}`)}</p>
                <p className="whitespace-pre-wrap">{r.message}</p>
                <p>{t(`websiteRequests.message_${r.mail ?? 'none'}`)}</p>
              </>
            ) : <Stay r={r} />}
            <a href={`mailto:${r.email}`} className="flex min-h-12 items-center break-all underline">{r.email}</a>
            {checkIn(r)}
            <button type="button" className="btn btn-go btn-sm" aria-disabled={act.busy}
              aria-label={t('websiteRequests.doneFor', { name: r.name })} onClick={() => done(r)}>{t('websiteRequests.done')}</button>
          </li>
        ))}
      </ul>
      {([['stays', stays.data], ['past', past.data]] as const).map(([key, list]) => !!list?.length && (
        <div key={key} className="space-y-3">
          <h3 className="heading text-xl font-extrabold">{t(`websiteRequests.${key}`)}</h3>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {list.map((r) => r.kind === 'room' && (
              <li key={r.id} className="card min-w-0 space-y-2 wrap-anywhere">
                <h4 className="font-extrabold">{r.name}</h4>
                <Stay r={r} />
                <a href={`mailto:${r.email}`} className="flex min-h-12 items-center break-all underline">{r.email}</a>
                {checkIn(r)}
                {!r.checked_in_at && (sure === r.id ? (
                  <div className="flex flex-wrap gap-2" role="group" aria-label={t('websiteRequests.sure', { name: r.name })}>
                    <p className="w-full font-bold">{t('websiteRequests.sure', { name: r.name })}</p>
                    <button type="button" className="btn btn-primary btn-sm" aria-disabled={act.busy} onClick={() => cancel(r)}>{t('hotel.mine.yes')}</button>
                    <button type="button" autoFocus className="btn btn-ghost btn-sm" onClick={() => setSure('')}>{t('hotel.mine.keep')}</button>
                  </div>
                ) : <button type="button" className="btn btn-ghost btn-sm" aria-label={t('websiteRequests.cancelFor', { name: r.name })} onClick={() => setSure(r.id)}>{t('websiteRequests.cancel')}</button>)}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  )
}
