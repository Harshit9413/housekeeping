import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, isReady, Skeleton, TONE, useLoad, type RoomFlags } from './ui'

type Row = RoomFlags & {
  id: string
  number: string
  floor: number
  occupancy: string
  condition: string
  task_status: string | null
  ready_in_minutes: number | null
  rushed: boolean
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
    <li key={r.id} className={`card space-y-1 ${isReady(r) ? 'border-l-8 border-l-emerald-500 bg-gradient-to-br from-emerald-50 to-white' : TONE[r.condition] ?? ''}`}>
      <p className="text-xl font-extrabold">{t('room', { number: r.number })}</p>
      <p className={`font-semibold ${isReady(r) ? 'text-emerald-800' : 'text-slate-700'}`}>{isReady(r) ? '✓ ' : ''}{status(r)}</p>
      {r.ready_in_minutes != null && <p className="text-indigo-800">⏱ {t('desk.readyIn', { minutes: r.ready_in_minutes })}</p>}
      {r.rushed && <p className="inline-block animate-pop rounded-full bg-red-100 px-3 font-semibold text-red-800 ring-1 ring-red-400">⚡ {t('desk.rushedBadge')}</p>}
      <Flags room={r} />
      {!isReady(r) && r.task_status && OPEN.includes(r.task_status) && !r.rushed && (
        <button className={`${big} btn-stop mt-1 w-full`} aria-disabled={busy}
                aria-label={t('desk.rushRoom', { number: r.number })} onClick={() => rush(r)}>{t('desk.rush')}</button>
      )}
    </li>
  )

  const arrivals = data?.rooms.filter((r) => r.occupancy === 'arrival_today' && !isReady(r))
  return (
    <section className="space-y-4">
      <Done text={msg} />
      <Alert text={error || err} />
      <label className="card block max-w-sm">
        <span className="font-semibold">{t('desk.reason')}</span>
        <select className="field" value={reason}
                onChange={(e) => setReason(e.target.value)}>
          {REASONS.map((x) => <option key={x} value={x}>{t(`desk.reasons.${x}`)}</option>)}
        </select>
      </label>
      <h2 className="heading text-2xl font-extrabold">{t('desk.arrivals')}</h2>
      {!data && !error && <Skeleton />}
      {arrivals?.length === 0 && <p className="card text-center">✨ {t('desk.noArrivals')}</p>}
      <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{arrivals?.map(card)}</ul>
      <h2 className="heading text-2xl font-extrabold">{t('rooms.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')} {t('desk.guess')}</p>
      <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{data?.rooms.map(card)}</ul>
    </section>
  )
}
