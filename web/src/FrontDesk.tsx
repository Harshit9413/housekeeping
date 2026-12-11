import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, isReady, useLoad, type RoomFlags } from './ui'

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
    <li key={r.id} className={`space-y-1 rounded-lg border-2 p-3 ${isReady(r) ? 'border-green-700' : 'border-slate-500'}`}>
      <p className="text-xl font-bold">{t('room', { number: r.number })}</p>
      <p className="font-semibold">{isReady(r) ? '✓ ' : ''}{status(r)}</p>
      {r.ready_in_minutes != null && <p>{t('desk.readyIn', { minutes: r.ready_in_minutes })}</p>}
      {r.rushed && <p className="inline-block rounded border border-red-700 bg-red-50 px-2 font-semibold text-red-800">{t('desk.rushedBadge')}</p>}
      <Flags room={r} />
      {!isReady(r) && r.task_status && OPEN.includes(r.task_status) && !r.rushed && (
        <button className={`${big} mt-1 w-full border-2 border-red-800 bg-red-700 text-white`} aria-disabled={busy}
                aria-label={t('desk.rushRoom', { number: r.number })} onClick={() => rush(r)}>{t('desk.rush')}</button>
      )}
    </li>
  )

  const arrivals = data?.rooms.filter((r) => r.occupancy === 'arrival_today' && !isReady(r))
  return (
    <section className="space-y-4">
      <Done text={msg} />
      <Alert text={error || err} />
      <label className="block max-w-sm">
        <span className="font-semibold">{t('desk.reason')}</span>
        <select className="mt-1 block min-h-12 w-full rounded-lg border border-slate-500 px-2 text-lg" value={reason}
                onChange={(e) => setReason(e.target.value)}>
          {REASONS.map((x) => <option key={x} value={x}>{t(`desk.reasons.${x}`)}</option>)}
        </select>
      </label>
      <h2 className="text-xl font-bold">{t('desk.arrivals')}</h2>
      {arrivals?.length === 0 && <p className="rounded-lg bg-slate-100 p-3">{t('desk.noArrivals')}</p>}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{arrivals?.map(card)}</ul>
      <h2 className="text-xl font-bold">{t('rooms.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')} {t('desk.guess')}</p>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{data?.rooms.map(card)}</ul>
    </section>
  )
}
