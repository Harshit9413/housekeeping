import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, isReady, useLoad, usePending, type RoomFlags } from './ui'

type Row = RoomFlags & {
  id: string
  number: string
  floor: number
  occupancy: string
  condition: string
  task_status: string | null
  cleaner: string | null
}
const CONDITIONS = ['dirty', 'pickup', 'clean', 'inspected', 'out_of_order', 'out_of_service']
// Colour of the card's left edge. Never the only signal: the card also says the condition in words.
const EDGE: Record<string, string> = {
  dirty: 'border-l-red-700', pickup: 'border-l-orange-600', clean: 'border-l-blue-700',
  inspected: 'border-l-green-700', out_of_order: 'border-l-slate-400', out_of_service: 'border-l-slate-400',
}

/** P3-T19 (M-01): every room, counts by state, and the "Guest checked out" demo button (stands in for the PMS). */
export default function Manager() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<{ rooms: Row[]; counts: Record<string, number> }>('/rooms')
  const sent = usePending(data?.rooms.filter((r) => r.occupancy !== 'vacant').map((r) => r.id))
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function checkout(r: Row) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      await api(`/rooms/${r.id}/checkout`, {})
      sent.add(r.id)
      setMsg(t('rooms.sent', { number: r.number }))
      setTimeout(load, 2000) // the worker needs about a second to make and give out the task
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const arrivals = data?.rooms.filter((r) => r.occupancy === 'arrival_today') ?? []
  const floors = [...new Set(data?.rooms.map((r) => r.floor))] // rooms come sorted by floor
  return (
    <section className="space-y-4">
      <h2 className="text-xl font-bold">{t('rooms.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')}</p>
      <Alert text={error || err} />
      {data && (
        <p className="text-2xl font-bold">
          {t('rooms.arrivalsReady', { ready: arrivals.filter(isReady).length, total: arrivals.length })}
        </p>
      )}
      {data && (
        <dl className="grid grid-cols-3 gap-2 sm:grid-cols-6">
          {CONDITIONS.map((c) => (
            <div key={c} className="rounded-lg border border-slate-400 p-2 text-center">
              <dt className="text-sm">{t(`condition.${c}`)}</dt>
              <dd className="text-2xl font-bold">{data.counts[c] ?? 0}</dd>
            </div>
          ))}
        </dl>
      )}
      <Done text={msg} />
      {floors.map((f) => (
        <section key={f} className="space-y-2">
          <h3 className="text-lg font-bold">{t('rooms.floor', { floor: f })}</h3>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data?.rooms.filter((r) => r.floor === f).map((r) => (
              <li key={r.id} className={`space-y-1 rounded-lg border-2 border-l-8 border-slate-500 p-3 ${EDGE[r.condition] ?? ''}`}>
                <p className="text-xl font-bold">{t('room', { number: r.number })}</p>
                <p>{t(`occupancy.${r.occupancy}`)} · {t(`condition.${r.condition}`)}</p>
                {r.task_status && <p>{t(`task.${r.task_status}`)}{r.cleaner && ` · ${r.cleaner}`}</p>}
                <Flags room={r} />
                {r.occupancy !== 'vacant' && (sent.pending.includes(r.id)
                  ? <p className="font-semibold">{t('rooms.sending')}</p>
                  : <button className={`${big} mt-1 w-full border-2 border-blue-800 bg-blue-700 text-white`} aria-disabled={busy}
                            aria-label={t('rooms.checkoutRoom', { number: r.number })} onClick={() => checkout(r)}>{t('rooms.checkout')}</button>)}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </section>
  )
}
