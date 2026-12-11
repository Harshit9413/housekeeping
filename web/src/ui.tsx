import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'

export const FLAGS = ['vip', 'early_arrival', 'late_checkout', 'dnd', 'refused_service', 'make_up_room'] as const
export type RoomFlags = Partial<Record<(typeof FLAGS)[number], boolean>>
/** Ready only as the server said it: agent #4's Ready task, or an Inspected room with no task (demo data). */
export const isReady = (r: { task_status: string | null; condition: string }) =>
  r.task_status === 'ready' || (!r.task_status && r.condition === 'inspected')

/** The room's flags as words (never colour alone). Spans, so they can sit inside a button. */
export function Flags({ room }: { room: RoomFlags }) {
  const { t } = useTranslation()
  return (
    <span className="flex flex-wrap gap-1">
      {FLAGS.filter((f) => room[f]).map((f) => (
        <span key={f} className="rounded border border-amber-700 bg-amber-50 px-2 text-sm font-semibold text-amber-900">{t(`flags.${f}`)}</span>
      ))}
    </span>
  )
}

export function Alert({ text }: { text: string }) {
  const { t } = useTranslation()
  if (!text) return null
  return <p role="alert" className="rounded-lg border-2 border-red-700 bg-red-50 p-3 font-semibold text-red-800">⚠ {t(text)}</p>
}

/** Success box. ISS-045: always on the page, so screen readers read new text; takes focus when the pressed button goes away. */
export function Done({ text }: { text: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => { if (text) ref.current?.focus() }, [text])
  return (
    <div ref={ref} role="status" tabIndex={-1}>
      {text && <p className="rounded-lg border-2 border-green-700 bg-green-50 p-3 font-semibold text-green-900">✓ {text}</p>}
    </div>
  )
}

/** Load now and every 10 seconds (D-025: a plain refresh, no live stream in the POC). `load` refreshes at once. */
export function useLoad<T>(path: string, every = 10_000) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => api<T>(path).then((d) => { setData(d); setError('') }, (e) => setError(errorKey(e))), [path])
  useEffect(() => {
    load()
    const id = setInterval(load, every)
    return () => clearInterval(id)
  }, [load, every])
  return { data, error, load }
}

/** Ids acted on but not yet changed by the worker (about 1 second). They stay hidden until the server stops listing them. */
export function usePending(listed: string[] | undefined) {
  const [pending, setPending] = useState<string[]>([])
  const key = listed?.join() ?? ''
  useEffect(() => setPending((p) => p.filter((id) => listed?.includes(id))), [key]) // eslint-disable-line react-hooks/exhaustive-deps
  return { pending, add: (id: string) => setPending((p) => [...p, id]) }
}

export const big = 'min-h-12 rounded-lg px-4 text-lg font-semibold aria-disabled:opacity-50'
