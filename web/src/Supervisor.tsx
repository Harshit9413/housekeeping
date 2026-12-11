import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, useLoad, usePending, type RoomFlags } from './ui'

type Waiting = RoomFlags & { id: string; number: string; floor: number; cleaner: string; priority_reason: string | null; passed: boolean }
// A passed room can come back (still Not ready, ISS-046): a new card, so the old "pending" mark must not hide it.
const key = (r: Waiting) => `${r.id}:${r.passed}`

/** P3-T09 + P3-T18: rooms waiting for inspection (refreshes every 10 s), and Pass / Fail. A person decides, no AI. */
export default function Supervisor() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Waiting[]>('/inspections')
  const { pending, add } = usePending(data?.map(key))
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function decide(r: Waiting, passed: boolean) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      await api(`/tasks/${r.id}/${passed ? 'pass' : 'fail'}`, {})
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
  return (
    <>
    <section className="space-y-3">
      <h2 className="text-xl font-bold">{t('inspect.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')}</p>
      <Done text={msg} />
      <Alert text={error || err} />
      {rows?.length === 0 && <p className="rounded-lg bg-slate-100 p-3">{t('inspect.none')}</p>}
      <ul className="grid gap-3 md:grid-cols-2">
        {rows?.map((r) => (
          <li key={key(r)} className="space-y-2 rounded-lg border-2 border-slate-500 p-3">
            <p className="text-2xl font-bold">{t('room', { number: r.number })}</p>
            <p>{t('inspect.cleanedBy', { name: r.cleaner })}</p>
            <Flags room={r} />
            {r.passed && <p id={`note-${r.id}`} className="font-semibold">{t('inspect.notReady')}</p>}
            <div className="grid grid-cols-2 gap-3">
              {!r.passed && <button className={`${big} bg-green-800 text-white`} aria-disabled={busy} onClick={() => decide(r, true)}
                      aria-label={t('inspect.passRoom', { number: r.number })}>✓ {t('inspect.pass')}</button>}
              <button className={`${big} col-start-2 bg-red-700 text-white`} aria-disabled={busy} onClick={() => decide(r, false)}
                      aria-describedby={r.passed ? `note-${r.id}` : undefined}
                      aria-label={t('inspect.failRoom', { number: r.number })}>✗ {t('inspect.fail')}</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
    <RoomChanges />
    </>
  )
}

type Row = { id: string; number: string; floor: number; condition: string; task_status: string | null }
const BLOCKED = ['out_of_order', 'out_of_service']
/** What staff may change. Never Clean, Inspected or Ready: the server refuses those too (only agent #4 sets Ready). */
function actions(r: Row) {
  if (BLOCKED.includes(r.condition)) return ['back_in_service', ...BLOCKED.filter((b) => b !== r.condition)]
  const done = ['clean', 'inspected'].includes(r.condition) && (!r.task_status || r.task_status === 'ready')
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
    <section className="mt-8 space-y-3">
      <h2 className="text-xl font-bold">{t('change.title')}</h2>
      <Done text={msg} />
      <Alert text={error || err} />
      <ul className="grid gap-3 md:grid-cols-2">
        {data?.rooms.map((r) => {
          const can = actions(r)
          const action = can.includes(pick[r.id]) ? pick[r.id] : can[0]
          return (
            <li key={r.id} className="flex flex-wrap items-center gap-3 rounded-lg border-2 border-slate-500 p-3">
              <p className="min-w-32"><span className="text-xl font-bold">{t('room', { number: r.number })}</span>
                <br />{t(`condition.${r.condition}`)}</p>
              <select className="min-h-12 flex-1 rounded-lg border-2 border-slate-500 px-2" value={action}
                      aria-label={t('change.pick', { number: r.number })}
                      onChange={(e) => setPick({ ...pick, [r.id]: e.target.value })}>
                {can.map((a) => <option key={a} value={a}>{t(`change.${a}`)}</option>)}
              </select>
              <button className={`${big} bg-slate-800 text-white`} aria-disabled={busy} onClick={() => change(r, action)}
                      aria-label={t('change.room', { number: r.number })}>{t('change.go')}</button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
