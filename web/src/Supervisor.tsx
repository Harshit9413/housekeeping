import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, useLoad, usePending, type RoomFlags } from './ui'

type Waiting = RoomFlags & { id: string; number: string; floor: number; cleaner: string; priority_reason: string | null }

/** P3-T09 + P3-T18: rooms waiting for inspection (refreshes every 10 s), and Pass / Fail. A person decides, no AI. */
export default function Supervisor() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Waiting[]>('/inspections')
  const { pending, add } = usePending(data?.map((r) => r.id))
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
      add(r.id)
      setMsg(t(passed ? 'inspect.passed' : 'inspect.failed', { number: r.number, cleaner: r.cleaner }))
      setTimeout(load, 2000) // the worker needs about a second to move the room
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const rows = data?.filter((r) => !pending.includes(r.id))
  return (
    <section className="space-y-3">
      <h2 className="text-xl font-bold">{t('inspect.title')}</h2>
      <p className="text-slate-700">{t('inspect.refresh')}</p>
      <Done text={msg} />
      <Alert text={error || err} />
      {rows?.length === 0 && <p className="rounded-lg bg-slate-100 p-3">{t('inspect.none')}</p>}
      <ul className="grid gap-3 md:grid-cols-2">
        {rows?.map((r) => (
          <li key={r.id} className="space-y-2 rounded-lg border-2 border-slate-500 p-3">
            <p className="text-2xl font-bold">{t('room', { number: r.number })}</p>
            <p>{t('inspect.cleanedBy', { name: r.cleaner })}</p>
            <Flags room={r} />
            <div className="grid grid-cols-2 gap-3">
              <button className={`${big} bg-green-800 text-white`} aria-disabled={busy} onClick={() => decide(r, true)}
                      aria-label={t('inspect.passRoom', { number: r.number })}>✓ {t('inspect.pass')}</button>
              <button className={`${big} bg-red-700 text-white`} aria-disabled={busy} onClick={() => decide(r, false)}
                      aria-label={t('inspect.failRoom', { number: r.number })}>✗ {t('inspect.fail')}</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}
