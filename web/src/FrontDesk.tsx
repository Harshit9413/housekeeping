import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import LostFound from './LostFound'
import { GuestRequests, Minibar } from './GuestRequests'
import { Alert, Arrival, Done, Flags, isReady, RoomBoard, Skeleton, TONE, topBar, useLoad, type RoomFlags } from './ui'

type Row = RoomFlags & {
  id: string
  number: string
  floor: number
  occupancy: string
  condition: string
  task_status: string | null
  ready_in_minutes: number | null
  rushed: boolean
  arrival_at: string | null
  late: boolean
}
const REASONS = ['guest_waiting', 'early_arrival', 'vip_arrival'] as const
const OPEN = ['pending', 'assigned', 'cleaning', 'inspecting', 'not_ready']

/** F-01 room board + F-02 "Rush this room". Read-only states: the front desk never changes a room or sees who cleans. */
export default function FrontDesk() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<{ rooms: Row[] }>('/rooms')
  const [reason, setReason] = useState<string>(REASONS[0])
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function rush(r: Row) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      await api(`/rooms/${r.id}/rush`, { reason })
      setMsg(t('desk.rushed', { number: r.number }))
      setTimeout(load, 2000) // the worker needs about a second to move the room up
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const status = (r: Row) =>
    isReady(r) ? t('task.ready')
      : r.task_status ? t(`task.${r.task_status}`) : `${t(`occupancy.${r.occupancy}`)} · ${t(`condition.${r.condition}`)}`
  const card = (r: Row) => (
    <li key={r.id} className={`card flex flex-col gap-1.5 p-3 ${isReady(r) ? 'border-l-4 border-l-emerald-500 bg-emerald-50/60' : TONE[r.condition] ?? ''}`}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-lg font-extrabold">{t('room', { number: r.number })}</p>
        {r.rushed && <span className="animate-pop rounded-full bg-red-100 px-2.5 text-sm font-semibold text-red-800 ring-1 ring-red-400">⚡ {t('desk.rushedBadge')}</span>}
      </div>
      <p className={`font-semibold ${isReady(r) ? 'text-emerald-800' : 'text-stone-700'}`}>{isReady(r) ? '✓ ' : ''}{status(r)}</p>
      {r.ready_in_minutes != null && <p className="text-sm text-brand-800">⏱ {t('desk.readyIn', { minutes: r.ready_in_minutes })}</p>}
      <Flags room={r} />
      <Arrival room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />
      {!isReady(r) && r.task_status && OPEN.includes(r.task_status) && !r.rushed && (
        <button className="btn btn-stop btn-sm mt-auto w-full" aria-disabled={busy}
                aria-label={t('desk.rushRoom', { number: r.number })} onClick={() => rush(r)}><span aria-hidden>⚡</span> {t('desk.rush')}</button>
      )}
    </li>
  )

  const arrivals = data?.rooms.filter((r) => (r.occupancy === 'arrival_today' || r.arrival_at) && !isReady(r))
  return (
    <>
    <div className={topBar}><LostFound role="front_desk" /></div>
    <div className="mb-10"><GuestRequests /></div>
    <div className="mb-10 empty:hidden"><Minibar /></div>
    <section className="space-y-4">
      <Done text={msg} />
      <Alert text={error || err} />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="heading text-2xl font-extrabold">{t('desk.arrivals')}</h2>
        <label className="flex flex-wrap items-center gap-2 text-sm font-semibold text-stone-700">
          {t('desk.reason')}
          <select className="field mt-0 w-auto" value={reason} onChange={(e) => setReason(e.target.value)}>
            {REASONS.map((x) => <option key={x} value={x}>{t(`desk.reasons.${x}`)}</option>)}
          </select>
        </label>
      </div>
      {!data && !error && <Skeleton />}
      {arrivals?.length === 0 && <p className="card text-center text-stone-700">✨ {t('desk.noArrivals')}</p>}
      {!!arrivals?.length && <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{arrivals.map(card)}</ul>}
      <div className="flex flex-wrap items-end justify-between gap-2 pt-2">
        <h2 className="heading text-2xl font-extrabold">{t('rooms.title')}</h2>
        <p className="text-sm text-stone-600">{t('inspect.refresh')} {t('desk.guess')}</p>
      </div>
      {data && <RoomBoard rooms={data.rooms} card={card} />}
    </section>
    </>
  )
}
