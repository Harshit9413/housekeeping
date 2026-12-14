import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, CHIP, Done, Flags, isReady, Skeleton, TONE, useLoad, usePending, type RoomFlags } from './ui'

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
const ICON: Record<string, string> = { dirty: '🧹', pickup: '🧺', clean: '✨', inspected: '✅', out_of_order: '🔧', out_of_service: '⛔' }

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
      <h2 className="heading text-2xl font-extrabold">{t('rooms.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')}</p>
      <Alert text={error || err} />
      {data && (
        <p className="card animate-pop bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 text-2xl font-bold text-white">
          {t('rooms.arrivalsReady', { ready: arrivals.filter(isReady).length, total: arrivals.length })}
        </p>
      )}
      {data && (
        <dl className="stagger grid grid-cols-3 gap-3 sm:grid-cols-6">
          {CONDITIONS.map((c) => (
            <div key={c} className={`card p-3 text-center ${CHIP[c]}`}>
              <dt className="text-sm font-semibold"><span aria-hidden>{ICON[c]} </span>{t(`condition.${c}`)}</dt>
              <dd className="text-3xl font-extrabold">{data.counts[c] ?? 0}</dd>
            </div>
          ))}
        </dl>
      )}
      <Done text={msg} />
      {!data && !error && <Skeleton n={6} />}
      {floors.map((f) => (
        <section key={f} className="space-y-2">
          <h3 className="text-lg font-bold text-slate-700">{t('rooms.floor', { floor: f })}</h3>
          <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {data?.rooms.filter((r) => r.floor === f).map((r) => (
              <li key={r.id} className={`card space-y-1 ${TONE[r.condition] ?? ''}`}>
                <p className="text-xl font-extrabold">{t('room', { number: r.number })}</p>
                <p>{t(`occupancy.${r.occupancy}`)} · <span className={`rounded-full px-2 text-sm font-semibold ${CHIP[r.condition] ?? ''}`}>{t(`condition.${r.condition}`)}</span></p>
                {r.task_status && <p>{t(`task.${r.task_status}`)}{r.cleaner && ` · ${r.cleaner}`}</p>}
                <Flags room={r} />
                {r.occupancy !== 'vacant' && (sent.pending.includes(r.id)
                  ? <p className="flex items-center gap-2 font-semibold text-indigo-800"><span className="size-4 animate-spin rounded-full border-2 border-indigo-200 border-t-indigo-700" aria-hidden />{t('rooms.sending')}</p>
                  : <button className={`${big} btn-primary mt-1 w-full`} aria-disabled={busy}
                            aria-label={t('rooms.checkoutRoom', { number: r.number })} onClick={() => checkout(r)}>{t('rooms.checkout')}</button>)}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </section>
  )
}
