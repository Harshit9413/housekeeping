import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { Alert, big, Done, Flags, useLoad, type RoomFlags } from './ui'

type Task = RoomFlags & {
  id: string
  number: string
  floor: number
  status: 'assigned' | 'cleaning'
  priority_reason: string | null
  cleaning_type: string
}
type Detail = Task & { checklist: { id: string; must: boolean }[] }

/** E-01 My rooms and E-02 Room / checklist (UI_SPEC §6). Two pages, one shown at a time. */
export default function Cleaner() {
  const [open, setOpen] = useState<string | null>(null)
  const [msg, setMsg] = useState('')
  // ISS-045: the success box stays on the page across both pages, so screen readers read new text
  return (
    <div className="space-y-3">
      <Done text={msg} />
      {open ? <Room id={open} onBack={(m) => { setOpen(null); setMsg(m) }} />
            : <MyRooms onOpen={(id) => { setOpen(id); setMsg('') }} />}
    </div>
  )
}

function useFocus() {
  const ref = useRef<HTMLHeadingElement>(null)
  useEffect(() => ref.current?.focus(), [])
  return ref
}

function MyRooms({ onOpen }: { onOpen: (id: string) => void }) {
  const { t } = useTranslation()
  const h2 = useFocus()
  const { data, error } = useLoad<Task[]>('/tasks/mine')
  const done = useLoad<{ done: number }>('/tasks/mine/done').data?.done
  const card = (r: Task, next: boolean) => (
    <button className={`flex w-full flex-col items-start gap-1 rounded-lg bg-white p-3 text-left active:bg-slate-100 ${next ? 'border-4 border-blue-700' : 'border-2 border-slate-500'}`}
            onClick={() => onOpen(r.id)}>
      <span className="text-2xl font-bold">{t('room', { number: r.number })}</span>
      <span>{t(`types.${r.cleaning_type}`)}{r.status === 'cleaning' && <> · <b>{t('cleaner.inProgress')}</b></>}</span>
      <Flags room={r} />
      {r.priority_reason && <span className="text-slate-700">{t('cleaner.why', { reason: r.priority_reason })}</span>}
    </button>
  )
  return (
    <section className="space-y-3">
      <h2 ref={h2} tabIndex={-1} className="text-xl font-bold">{t('cleaner.myRooms')}</h2>
      <Alert text={error} />
      {data && done !== undefined && (
        <p className="text-lg font-semibold">
          {t('cleaner.progress', { done, total: done + data.length })}
          <progress className="mt-1 block h-3 w-full" value={done} max={done + data.length || 1} aria-hidden />
        </p>
      )}
      {data?.length === 0 && <p className="rounded-lg bg-slate-100 p-3">{t('cleaner.none')}</p>}
      {data?.[0] && (
        <div className="space-y-1">
          <h3 className="text-lg font-bold text-blue-800">{t('cleaner.next')}</h3>
          {card(data[0], true)}
        </div>
      )}
      {data && data.length > 1 && <h3 className="text-lg font-bold">{t('cleaner.later')}</h3>}
      <ol className="space-y-2">
        {data?.slice(1).map((r) => <li key={r.id}>{card(r, false)}</li>)}
      </ol>
    </section>
  )
}

function Room({ id, onBack }: { id: string; onBack: (msg: string) => void }) {
  const { t } = useTranslation()
  const h2 = useFocus()
  const { data, error, load } = useLoad<Detail>(`/tasks/${id}`)
  const [done, setDone] = useState<string[]>([])
  const [restocked, setRestocked] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const cleaning = data?.status === 'cleaning'

  async function act() {
    if (busy || !data) return // aria-disabled, not disabled: keeps keyboard focus on the button
    setBusy(true)
    setErr('')
    try {
      if (!cleaning) {
        await api(`/tasks/${id}/start`, {})
        await load()
      } else {
        await api(`/tasks/${id}/finish`, { done, restocked })
        onBack(t('cleaner.sent', { number: data.number }))
      }
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const tick = 'flex min-h-12 items-center gap-3 rounded-lg border border-slate-400 px-3 text-lg has-disabled:opacity-60'
  return (
    <section className="space-y-4">
      <button className="min-h-12 min-w-12 px-2 underline" onClick={() => onBack('')}>← {t('cleaner.back')}</button>
      <h2 ref={h2} tabIndex={-1} className="text-2xl font-bold">{data ? t('room', { number: data.number }) : t('app.loading')}</h2>
      <Alert text={error || err} />
      {data && (
        <>
          <p>{t(`types.${data.cleaning_type}`)}</p>
          <Flags room={data} />
          {data.priority_reason && <p className="text-slate-700">{t('cleaner.why', { reason: data.priority_reason })}</p>}
          <fieldset className="space-y-2">
            <legend className="mb-2 text-lg font-bold">{t('cleaner.checklist')}</legend>
            {!cleaning && <p className="text-slate-700">{t('cleaner.startFirst')}</p>}
            {data.checklist.map((c) => (
              <label key={c.id} className={tick}>
                <input type="checkbox" className="h-6 w-6" disabled={!cleaning} checked={done.includes(c.id)}
                       onChange={(e) => setDone(e.target.checked ? [...done, c.id] : done.filter((d) => d !== c.id))} />
                <span className="flex-1">{t(`checklist.${c.id}`)}</span>
                {c.must && <span className="rounded bg-red-100 px-2 text-sm font-bold text-red-900">{t('cleaner.must')}</span>}
              </label>
            ))}
          </fieldset>
          <fieldset>
            <legend className="mb-2 text-lg font-bold">{t('cleaner.restock')}</legend>
            <label className={tick}>
              <input type="checkbox" className="h-6 w-6" disabled={!cleaning} checked={restocked} onChange={(e) => setRestocked(e.target.checked)} />
              <span>{t('cleaner.restocked')}</span>
            </label>
          </fieldset>
          <button className={`${big} min-h-16 w-full text-2xl text-white ${cleaning ? 'bg-green-800 active:bg-green-900' : 'bg-blue-700 active:bg-blue-900'}`}
                  aria-disabled={busy} onClick={act}>
            {cleaning ? t('cleaner.finish') : t('cleaner.start')}
          </button>
        </>
      )}
    </section>
  )
}
