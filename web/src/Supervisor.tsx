import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { SLOTS } from './Cleaner'
import { AssignBoard, RoomMap } from './Board'
import DailyReport from './DailyReport'
import Linen from './Linen'
import LostFound from './LostFound'
import Profile from './Profile'
import { GuestRequests, OpenRepairs } from './GuestRequests'
import { Alert, big, Done, FlagOff, Flags, OutNote, Photo, RoomBoard, RushOff, Sections, Skeleton, StatusChip, TONE, useLoad, usePending, type Out, type RoomFlags } from './ui'

/** Agent #3's output: checked (6 checks), missing_photo, or ai_error (verdict null). */
type Ai = { outcome: 'checked' | 'missing_photo' | 'ai_error'; verdict: 'PASS' | 'FAIL' | 'UNVERIFIABLE' | null; missing?: string[]
  checks?: { checklist_item: string; result: string; explanation?: string; corrective_action?: string }[] }
type Waiting = RoomFlags & { id: string; number: string; floor: number; cleaner: string; priority_reason: string | null; passed: boolean
  photos?: Record<string, string> | null; ai?: Ai | null }
// A passed room can come back (still Not ready, ISS-046): a new card, so the old "pending" mark must not hide it.
const key = (r: Waiting) => `${r.id}:${r.passed}`

/** P3-T09 + P3-T18: rooms waiting for inspection (refreshes every 10 s), and Pass / Fail. A person decides; the photo check only advises. */
export default function Supervisor() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Waiting[]>('/inspections')
  const { data: rule } = useLoad<{ needed: boolean }>('/inspections/needed')
  const { data: requests } = useLoad<unknown[]>('/guest-requests')
  const { data: repairs } = useLoad<unknown[]>('/repairs')
  const { data: fixed } = useLoad<unknown[]>('/repairs/fixed')
  const { pending, add } = usePending(data?.map(key))
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [reason, setReason] = useState<Record<string, string>>({})

  async function decide(r: Waiting, passed: boolean) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      await api(`/tasks/${r.id}/${passed ? 'pass' : 'fail'}`, passed && reason[r.id]?.trim() ? { reason: reason[r.id].trim() } : {})
      add(key(r))
      setMsg(t(passed ? 'inspect.passed' : 'inspect.failed', { number: r.number, cleaner: r.cleaner }))
      setTimeout(load, 2000) // the worker needs about a second to move the room
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const rows = data?.filter((r) => !pending.includes(key(r)))
  const inspections = (
    <section className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 className="heading text-2xl font-extrabold">{t('inspect.title')}</h2>
        <p className="text-sm text-stone-600">{t('inspect.refresh')}</p>
      </div>
      <Done text={msg} />
      <Alert text={error || err} />
      {rule?.needed === false && <p className="rounded-xl border-l-4 border-amber-600 bg-amber-50 p-3 font-semibold text-amber-950">⚠ {t('inspect.off')}</p>}
      {!data && !error && <Skeleton n={2} />}
      {rows?.length === 0 && <p className="card text-center text-stone-700">✨ {t('inspect.none')}</p>}
      <ul className="stagger grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {rows?.map((r) => (
          <li key={key(r)} className={`card space-y-2 ${r.passed ? 'border-l-4 border-l-amber-500' : 'border-l-4 border-l-violet-500'}`}>
            <p className="text-xl font-extrabold">{t('room', { number: r.number })}</p>
            <p className="text-stone-700">{t('inspect.cleanedBy', { name: r.cleaner })}</p>
            <Flags room={r} />
            {r.photos && Object.keys(r.photos).length > 0 && <PhotoRow r={r} />}
            {r.ai && <Advice ai={r.ai} />}
            {!r.ai && r.photos && Object.keys(r.photos).length > 0 && <p aria-live="polite" className="rounded-lg bg-stone-100 px-2 py-1 font-semibold text-stone-700">⏳ {t('ai.running')}</p>}
            {!r.passed && r.ai?.verdict === 'FAIL' && (
              <label className="block text-sm font-semibold text-stone-700">
                {t('ai.reason')}
                <input className="field" maxLength={200} placeholder={t('ph.reason')} value={reason[r.id] ?? ''} aria-label={t('ai.reasonRoom', { number: r.number })}
                       onChange={(e) => setReason({ ...reason, [r.id]: e.target.value })} />
              </label>
            )}
            {r.passed && <p id={`note-${r.id}`} className="rounded-lg bg-amber-50 px-2 py-1 font-semibold text-amber-900">{t('inspect.notReady')}</p>}
            <div className="grid grid-cols-2 gap-3">
              {!r.passed && <button className={`${big} btn-go`} aria-disabled={busy} onClick={() => decide(r, true)}
                      aria-label={t('inspect.passRoom', { number: r.number })}>✓ {t('inspect.pass')}</button>}
              <button className={`${big} btn-stop col-start-2`} aria-disabled={busy} onClick={() => decide(r, false)}
                      aria-describedby={r.passed ? `note-${r.id}` : undefined}
                      aria-label={t('inspect.failRoom', { number: r.number })}>✗ {t('inspect.fail')}</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
  return <Sections light list={[
    { key: 'board', title: t('board.title'), body: (go) => <RoomMap onAssign={() => go('assign')} /> },
    { key: 'assign', title: t('assign.title'), body: <AssignBoard /> },
    { key: 'inspect', title: t('inspect.title'), count: rows?.length, body: inspections },
    { key: 'change', title: t('change.title'), body: <RoomChanges /> },
    { key: 'requests', title: t('guestRequests.title'), count: requests?.length, body: <GuestRequests page /> },
    { key: 'repairs', title: t('repairs.title'), count: repairs ? repairs.length + (fixed?.length ?? 0) : undefined, body: <OpenRepairs /> },
    { key: 'linen', title: t('linen.title'), body: <Linen /> },
    { key: 'lost', title: t('lost.title'), body: <LostFound role="supervisor" /> },
    { key: 'report', title: t('report.title'), body: <DailyReport /> },
    { key: 'profile', title: t('profile.title'), body: <Profile /> },
  ]} />
}

/** The cleaner's photos of this round, small; a tap opens one full size in a new tab. */
function PhotoRow({ r }: { r: Waiting }) {
  const { t } = useTranslation()
  return (
    <ul className="grid grid-cols-5 gap-1">
      {SLOTS.filter((s) => r.photos?.[s]).map((s) => {
        const slot = t(`photos.slots.${s}`)
        return (
          <li key={s}>
            <Photo path={`/photos/${r.photos![s]}`} label={t('photos.open', { slot, number: r.number })} alt={t('photos.photoOf', { slot, number: r.number })}
                   className="aspect-square w-full rounded-lg object-cover ring-1 ring-stone-300" />
          </li>
        )
      })}
    </ul>
  )
}

const VERDICT: Record<string, string> = { PASS: 'bg-emerald-50 text-emerald-900 ring-emerald-400', FAIL: 'bg-red-50 text-red-900 ring-red-400' }
/** Agent #3's summary in words (never colour alone). Advice only: it never blocks Pass or Fail. */
function Advice({ ai }: { ai: Ai }) {
  const { t } = useTranslation()
  const v = ai.verdict ?? 'UNVERIFIABLE'
  const bad = ai.checks?.filter((c) => c.result !== 'PASS') ?? []
  return (
    <div className={`rounded-lg px-2 py-1 ring-1 ${VERDICT[v] ?? 'bg-amber-50 text-amber-900 ring-amber-400'}`}>
      <p className="text-sm">{t('ai.title')}</p>
      <p className="font-bold">{v === 'PASS' ? '✓' : '⚠'} {ai.outcome === 'ai_error' ? t('ai.error') : t(`ai.${v}`)}</p>
      {ai.missing?.length ? <p className="text-sm">{t('ai.missing', { list: ai.missing.map((s) => t(`photos.slots.${s}`, s)).join(', ') })}</p> : null}
      {bad.length ? (
        <ul className="list-disc pl-5 text-sm">
          {bad.map((c) => (
            <li key={c.checklist_item}>
              {t(`ai.items.${c.checklist_item}`, c.checklist_item)} ({t(`ai.${c.result}`, c.result)}){c.explanation ? `: ${c.explanation}` : ''}
              {c.corrective_action ? ` ${c.corrective_action}` : ''}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}

type Row = RoomFlags & Out & { occupancy: string; id: string; number: string; floor: number; task_status: string | null; rushed: boolean }
const BLOCKED = ['out_of_order', 'out_of_service']
/** What staff may change. Never Clean, Inspected or Ready: the server refuses those too (only agent #4 sets Ready). */
function actions(r: Row) {
  const now = r.cleaning ?? r.condition // closed by a repair: Repair done opens it again, not this list
  if (BLOCKED.includes(now)) return ['back_in_service', ...BLOCKED.filter((b) => b !== now)]
  const done = ['clean', 'inspected'].includes(now) && (!r.task_status || r.task_status === 'ready')
  return [...(done ? ['needs_cleaning'] : []), ...BLOCKED]
}

/** Step 3: change one room (Out of order, Out of service, Back in service, Needs cleaning). The worker applies it. */
function RoomChanges() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<{ rooms: Row[] }>('/rooms')
  const [pick, setPick] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function change(r: Row, action: string) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      await api(`/rooms/${r.id}/change`, { action })
      setMsg(t('change.done', { number: r.number, action: t(`change.${action}`) }))
      setTimeout(load, 2000) // the worker needs about a second to change the room
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-4">
      <h2 className="heading text-2xl font-extrabold">{t('change.title')}</h2>
      <Done text={msg} />
      <Alert text={error || err} />
      {!data && !error && <Skeleton />}
      {data && <RoomBoard rooms={data.rooms} card={(r) => {
        const can = actions(r)
        const action = can.includes(pick[r.id]) ? pick[r.id] : can[0]
        return (
          <li key={r.id} className={`card space-y-2 p-3 ${TONE[r.condition] ?? ''}`}>
            <div className="flex items-center justify-between gap-2">
              <p className="text-lg font-extrabold">{t('room', { number: r.number })}</p>
              <StatusChip room={r} />
            </div>
            <OutNote room={r} />
            <div className="flex gap-2">
              <select className="field mt-0 min-w-0 flex-1 px-2 text-sm" value={action}
                      aria-label={t('change.pick', { number: r.number })}
                      onChange={(e) => setPick({ ...pick, [r.id]: e.target.value })}>
                {can.map((a) => <option key={a} value={a}>{t(`change.${a}`)}</option>)}
              </select>
              <button className="btn btn-dark btn-sm shrink-0" aria-disabled={busy} onClick={() => change(r, action)}
                      aria-label={t('change.room', { number: r.number })}>{t('change.go')}</button>
            </div>
            <Flags room={r} />
            <FlagOff room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />
            <RushOff room={r} done={(m, e) => { setMsg(m); setErr(e); if (m) setTimeout(load, 2000) }} />
          </li>
        )
      }} />}
    </section>
  )
}
