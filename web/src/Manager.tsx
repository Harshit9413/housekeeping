import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import DailyReport from './DailyReport'
import Linen from './Linen'
import LostFound from './LostFound'
import Overview from './Overview'
import Profile from './Profile'
import { GuestRequests, OpenRepairs } from './GuestRequests'
import { Alert, Done, FlagOff, Flags, isReady, OutNote, Popup, RoomBoard, RushOff, Sections, Skeleton, StatusChip, Toast, TONE, useAction, useLoad, usePending, type Out, type RoomFlags } from './ui'

type Row = RoomFlags & Out & {
  id: string
  number: string
  floor: number
  occupancy: string
  task_status: string | null
  cleaner: string | null
  rushed: boolean
}

const UNDO_FOR = 30_000 // the server takes it a few seconds longer (UNDO in api/tasks.py)
const hasGuest = (r: Row) => r.occupancy === 'occupied' || r.occupancy === 'due_out' // someone who can check out

/** P3-T19 (M-01): every room, counts by state, and the "Guest checked out" demo button (stands in for the PMS). */
export default function Manager() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<{ rooms: Row[]; counts: Record<string, number> }>('/rooms')
  const { data: requests } = useLoad<unknown[]>('/guest-requests')
  const { data: repairs } = useLoad<unknown[]>('/repairs')
  const { data: fixed } = useLoad<unknown[]>('/repairs/fixed')
  const sent = usePending(data?.rooms.filter(hasGuest).map((r) => r.id))
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [ask, setAsk] = useState<Row | null>(null) // "Check out the guest in Room 201?"
  const [undo, setUndo] = useState<Row | null>(null) // the room checked out last, for UNDO_FOR; a new checkout takes its place
  const act = useAction()

  useEffect(() => {
    if (!undo) return
    const id = setTimeout(() => { setUndo(null); act.clear() }, UNDO_FOR)
    return () => clearTimeout(id)
  }, [undo]) // eslint-disable-line react-hooks/exhaustive-deps

  const checkout = (r: Row) => act.run(async () => {
    setUndo(null)
    await api(`/rooms/${r.id}/checkout`, {})
    sent.add(r.id)
    setAsk(null)
    setUndo(r)
    setTimeout(load, 2000) // the worker needs about a second to make and give out the task
    return t('rooms.checkedOut', { number: r.number })
  })
  const takeBack = (r: Row) => act.run(async () => {
    setUndo(null)
    try {
      await api(`/rooms/${r.id}/checkout/undo`, {})
    } finally {
      setTimeout(load, 2000)
    }
    return t('rooms.undone', { number: r.number })
  })

  const arrivals = data?.rooms.filter((r) => r.occupancy === 'arrival_today') ?? []
  const ready = arrivals.filter(isReady).length
  const rooms = (
    <section className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="heading text-2xl font-extrabold">{t('rooms.title')}</h2>
        <p className="text-sm text-stone-600">{t('inspect.refresh')}</p>
      </div>
      <Alert text={error || err} />
      {data && (
        <div className="card flex animate-pop items-center gap-4 border-brand-200 bg-brand-50">
          <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-white text-2xl" aria-hidden>🛎</span>
          <div className="min-w-0 flex-1 space-y-2">
            <p className="text-lg font-bold text-brand-950">{t('rooms.arrivalsReady', { ready, count: arrivals.length })}</p>
            <progress className="block h-2.5 w-full" value={ready} max={arrivals.length || 1} aria-hidden />
          </div>
        </div>
      )}
      <Done text={msg} />
      {!data && !error && <Skeleton n={6} />}
      {data && <RoomBoard rooms={data.rooms} card={(r) => (
        <li key={r.id} className={`card flex flex-col gap-1.5 p-3 ${TONE[r.condition] ?? ''}`}>
          <p className="text-lg font-extrabold">{t('room', { number: r.number })}</p>
          <p className="text-sm text-stone-700">{t(`occupancy.${r.occupancy}`)} · <StatusChip room={r} /></p>
          <OutNote room={r} />
          {r.task_status && <p className="text-sm text-stone-700">{t(`task.${r.task_status}`)}{r.cleaner && ` · ${r.cleaner}`}</p>}
          <Flags room={r} />
          <FlagOff room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />
          <RushOff room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />
          {hasGuest(r) && (sent.pending.includes(r.id)
            ? <p className="mt-auto flex min-h-12 items-center gap-2 font-semibold text-brand-800"><span className="size-4 animate-spin rounded-full border-2 border-brand-200 border-t-brand-700" aria-hidden />{t('rooms.sending')}</p>
            : <button className="btn btn-ghost btn-sm mt-auto w-full" aria-disabled={act.busy}
                      aria-label={t('rooms.checkoutRoom', { number: r.number })} onClick={() => { act.clear(); setUndo(null); setAsk(r) }}><span aria-hidden>🧳</span> {t('rooms.checkout')}</button>)}
        </li>
      )} />}
      {ask && (
        <Popup alert title={t('rooms.checkoutAsk', { number: ask.number })} text={t('rooms.checkoutText')} onClose={() => setAsk(null)}>
          <Alert text={act.err} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-ghost" onClick={() => setAsk(null)}>{t('admin.cancel')}</button>
            <button className="btn btn-primary" aria-disabled={act.busy} onClick={() => checkout(ask)}>{t('rooms.checkoutYes')}</button>
          </div>
        </Popup>
      )}
      <Toast msg={act.msg} err={ask ? '' : act.err} onClose={() => { act.clear(); setUndo(null) }}
             action={undo && <button autoFocus className="btn btn-ghost btn-sm" aria-label={t('rooms.undoRoom', { number: undo.number })} onClick={() => takeBack(undo)}>{t('rooms.undo')}</button>} />
    </section>
  )
  return <Sections list={[
    { key: 'home', title: t('dash.title'), body: (go) => <Overview data={data} error={error} go={go} /> },
    { key: 'rooms', title: t('rooms.title'), body: rooms },
    { key: 'requests', title: t('guestRequests.title'), count: requests?.length, body: <GuestRequests page /> },
    { key: 'repairs', title: t('repairs.title'), count: repairs ? repairs.length + (fixed?.length ?? 0) : undefined, body: <OpenRepairs manage onChange={load} /> },
    { key: 'linen', title: t('linen.title'), body: <Linen /> },
    { key: 'lost', title: t('lost.title'), body: <LostFound role="manager" /> },
    { key: 'report', title: t('report.title'), body: <DailyReport /> },
    { key: 'profile', title: t('profile.title'), body: <Profile /> },
  ]} />
}
