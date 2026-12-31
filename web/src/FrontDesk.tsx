import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import LostFound from './LostFound'
import Profile from './Profile'
import { GuestRequests, Minibar } from './GuestRequests'
import { Alert, Arrival, CONDITIONS, Done, Flags, ICON, Icon, isReady, OutNote, Sections, Skeleton, stage, STAGE_BG, Stats, TINT, useLoad, type Out, type RoomFlags } from './ui'
import { WebsiteRequests } from './WebsiteRequests'

type Row = RoomFlags & Out & {
  id: string
  number: string
  floor: number
  occupancy: string
  task_status: string | null
  ready_in_minutes: number | null
  rushed: boolean
  arrival_at: string | null
  late: boolean
}
const REASONS = ['guest_waiting', 'early_arrival', 'vip_arrival'] as const
const OPEN = ['pending', 'assigned', 'cleaning', 'inspecting', 'not_ready']
const STEP: Record<string, number> = { assigned: 1, cleaning: 2, inspecting: 3, not_ready: 3 } // of 4; the last one is Ready
const CARDS = 'stagger grid gap-4 sm:grid-cols-2 xl:grid-cols-3'

/** F-01 room board + F-02 "Rush this room". Read-only states: the front desk never changes a room or sees who cleans. */
export default function FrontDesk() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<{ rooms: Row[] }>('/rooms')
  const { data: requests } = useLoad<unknown[]>('/guest-requests')
  const { data: website } = useLoad<unknown[]>('/website/requests')
  const { data: minibar } = useLoad<unknown[]>('/minibar')
  const [q, setQ] = useState('')
  const [pick, setPick] = useState('')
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

  const out = (r: Row) => stage(r) === 'out'
  const status = (r: Row) =>
    out(r) ? t(`condition.${r.condition}`)
      : isReady(r) ? t('task.ready')
      : r.task_status ? t(`task.${r.task_status}`) : `${t(`occupancy.${r.occupancy}`)} · ${t(`condition.${r.condition}`)}`
  const arrival = (r: Row, small = false) => <Arrival small={small} room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />

  // A room someone is waiting for or working on: how far it is, when it is ready, and what the desk can do.
  const card = (r: Row) => (
    <li key={r.id} className={`card flex flex-col gap-3 p-5 ${r.late ? 'border-red-400 ring-1 ring-red-400' : ''}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="font-display text-2xl leading-tight font-extrabold wrap-anywhere text-slate-900">{t('room', { number: r.number })}</p>
        {r.rushed && <span className="shrink-0 animate-pop rounded-full bg-red-100 px-2.5 py-0.5 text-sm font-semibold text-red-800 ring-1 ring-red-400"><span aria-hidden>⚡</span> {t('desk.rushedBadge')}</span>}
      </div>
      <div className="space-y-2">
        <p className="font-semibold text-slate-800">{status(r)}</p>
        <OutNote room={r} />
        <span className="grid grid-cols-4 gap-1" aria-hidden>
          {[1, 2, 3, 4].map((n) => <span key={n} className={`h-2 rounded-full ${n <= (STEP[r.task_status ?? ''] ?? 0) ? 'bg-brand-600' : 'bg-slate-200'}`} />)}
        </span>
        {r.ready_in_minutes != null && <p className="flex items-center gap-1.5 text-sm font-semibold text-brand-800"><Icon name="clock" className="size-4" />{t('desk.readyIn', { minutes: r.ready_in_minutes })}</p>}
      </div>
      <Flags room={r} />
      <div className="mt-auto space-y-2">
        {r.task_status && OPEN.includes(r.task_status) && !r.rushed && (
          <button className="btn btn-stop btn-sm w-full" aria-disabled={busy}
                  aria-label={t('desk.rushRoom', { number: r.number })} onClick={() => rush(r)}><span aria-hidden>⚡</span> {t('desk.rush')}</button>
        )}
        {arrival(r)}
      </div>
    </li>
  )
  // A quiet room: small, so the whole hotel fits on the page. Opening its bell gives the time box room to breathe.
  const tile = (r: Row) => (
    <li key={r.id} className="card relative flex flex-col gap-1 p-3 has-[details[open]]:col-span-2">
      <p className="pr-12 font-bold wrap-anywhere text-slate-900">{t('room', { number: r.number })}</p>
      <p className="flex items-center gap-1.5 pr-12 text-sm text-slate-700"><span className={`size-2.5 shrink-0 rounded-full ${STAGE_BG[stage(r)]}`} aria-hidden />{status(r)}</p>
      <OutNote room={r} />
      <Flags room={r} />
      {arrival(r, true)}
    </li>
  )

  const all = data?.rooms ?? []
  const count = (c: string) => all.filter((r) => r.condition === c).length
  const shown = all.filter((r) => (!pick || r.condition === pick) && r.number.toLowerCase().includes(q.trim().toLowerCase()))
  const coming = (r: Row) => (r.occupancy === 'arrival_today' || !!r.arrival_at) && !isReady(r)
  const working = (r: Row) => !coming(r) && !out(r) && !!r.task_status && OPEN.includes(r.task_status)
  const arrivals = shown.filter(coming)
  const preparing = shown.filter(working)
  const quiet = shown.filter((r) => !coming(r) && !working(r))
  const n = (f: (r: Row) => boolean) => data?.rooms.filter(f).length
  const head = (text: string, size: number) => (
    <h2 className="heading flex items-center gap-2 text-xl font-extrabold">{text} <span className="rounded-full bg-slate-200 px-2.5 text-sm text-slate-800" aria-hidden>{size}</span></h2>
  )
  const board = (
    <section className="space-y-6">
      <Stats cards={[
        { key: 'desk-arrivals', icon: 'in', label: t('desk.statArrivals'), n: n(coming), tint: TINT.info },
        { key: 'desk-late', icon: 'alert', label: t('desk.statLate'), n: n((r) => r.late), tint: TINT.bad },
        { key: 'desk-preparing', icon: 'clock', label: t('desk.statPreparing'), n: n((r) => !out(r) && !!r.task_status && OPEN.includes(r.task_status)), tint: TINT.warn },
        { key: 'desk-ready', icon: 'inspect', label: t('desk.statReady'), n: n(isReady), tint: TINT.good },
      ]} />
      <Done text={msg} />
      <Alert text={error || err} />
      <div className="card space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-semibold text-slate-700">{t('desk.search')}
            <input type="search" className="field" placeholder={t('ph.searchDesk')} value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          <label className="text-sm font-semibold text-slate-700">{t('desk.reason')}
            <select className="field" value={reason} onChange={(e) => setReason(e.target.value)}>
              {REASONS.map((x) => <option key={x} value={x}>{t(`desk.reasons.${x}`)}</option>)}
            </select>
          </label>
        </div>
        <div role="group" aria-label={t('rooms.filter')} className="flex flex-wrap gap-2">
          <button className="chip" aria-pressed={!pick} onClick={() => setPick('')}>{t('rooms.all')} <span className="tabular-nums">{all.length}</span></button>
          {CONDITIONS.filter((c) => count(c) || pick === c).map((c) => (
            <button key={c} className="chip" aria-pressed={pick === c} onClick={() => setPick(c)}><span aria-hidden>{ICON[c]}</span>{t(`condition.${c}`)} <span className="tabular-nums">{count(c)}</span></button>
          ))}
        </div>
      </div>
      {!data && !error && <Skeleton n={6} />}
      {data && !shown.length && <p className="card">{t('board.none')}</p>}
      {data && (arrivals.length > 0 || (!q && !pick)) && (
        <section className="space-y-3">
          {head(t('desk.arrivals'), arrivals.length)}
          {arrivals.length ? <ul className={CARDS}>{arrivals.map(card)}</ul> : <p className="text-slate-700">{t('desk.noArrivals')}</p>}
        </section>
      )}
      {preparing.length > 0 && (
        <section className="space-y-3">
          {head(t('desk.preparing'), preparing.length)}
          <p className="text-sm text-slate-700">{t('desk.guess')}</p>
          <ul className={CARDS}>{preparing.map(card)}</ul>
        </section>
      )}
      {quiet.length > 0 && (
        <section className="space-y-4">
          {head(t('desk.others'), quiet.length)}
          {[...new Set(quiet.map((r) => r.floor))].map((f) => (
            <section key={f} className="space-y-2">
              <h3 className="text-sm font-bold text-slate-700">{t('rooms.floor', { floor: f })}</h3>
              <ul className="grid grid-cols-2 gap-2 sm:grid-cols-[repeat(auto-fill,minmax(11.5rem,1fr))]">{quiet.filter((r) => r.floor === f).map(tile)}</ul>
            </section>
          ))}
        </section>
      )}
    </section>
  )
  return <Sections light list={[
    { key: 'rooms', title: t('rooms.title'), body: board },
    { key: 'requests', title: t('guestRequests.title'), count: requests?.length, body: <GuestRequests page /> },
    { key: 'website', title: t('websiteRequests.title'), count: website?.length, body: <WebsiteRequests /> },
    { key: 'minibar', title: t('minibar.title'), count: minibar?.length, body: <Minibar /> },
    { key: 'lost', title: t('lost.title'), body: <LostFound role="front_desk" /> },
    { key: 'profile', title: t('profile.title'), body: <Profile /> },
  ]} />
}
