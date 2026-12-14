import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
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
        <span key={f} className={`animate-pop rounded-full px-2.5 py-0.5 text-sm font-semibold ring-1 ${FLAG_TONE[f]}`}>{t(`flags.${f}`)}</span>
      ))}
    </span>
  )
}

const FLAG_TONE: Record<(typeof FLAGS)[number], string> = {
  vip: 'bg-amber-100 text-amber-900 ring-amber-400',
  early_arrival: 'bg-sky-100 text-sky-900 ring-sky-400',
  late_checkout: 'bg-violet-100 text-violet-900 ring-violet-400',
  dnd: 'bg-rose-100 text-rose-900 ring-rose-400',
  refused_service: 'bg-orange-100 text-orange-900 ring-orange-400',
  make_up_room: 'bg-teal-100 text-teal-900 ring-teal-400',
}

/** Card tint + left edge per room condition. Never the only signal: the card says the condition in words too. */
export const TONE: Record<string, string> = {
  dirty: 'border-l-4 border-l-rose-500 bg-rose-50/60',
  pickup: 'border-l-4 border-l-orange-500 bg-orange-50/60',
  clean: 'border-l-4 border-l-sky-500 bg-sky-50/60',
  inspected: 'border-l-4 border-l-emerald-500 bg-emerald-50/60',
  out_of_order: 'border-l-4 border-l-slate-400 bg-slate-100/60',
  out_of_service: 'border-l-4 border-l-slate-400 bg-slate-100/60',
}
/** Small coloured pill for a condition word. */
export const CHIP: Record<string, string> = {
  dirty: 'bg-rose-100 text-rose-900', pickup: 'bg-orange-100 text-orange-900', clean: 'bg-sky-100 text-sky-900',
  inspected: 'bg-emerald-100 text-emerald-900', out_of_order: 'bg-slate-200 text-slate-800', out_of_service: 'bg-slate-200 text-slate-800',
}

export const CONDITIONS = ['dirty', 'pickup', 'clean', 'inspected', 'out_of_order', 'out_of_service']
export const ICON: Record<string, string> = { dirty: '🧹', pickup: '🧺', clean: '✨', inspected: '✅', out_of_order: '🔧', out_of_service: '⛔' }

/** Rooms by floor, with filter chips per condition (count in each chip). `card` draws one <li>. */
export function RoomBoard<R extends { id: string; floor: number; condition: string }>({ rooms, card }: { rooms: R[]; card: (r: R) => ReactNode }) {
  const { t } = useTranslation()
  const [pick, setPick] = useState('')
  const count = (c: string) => rooms.filter((r) => r.condition === c).length
  const shown = pick ? rooms.filter((r) => r.condition === pick) : rooms
  return (
    <>
      <div role="group" aria-label={t('rooms.filter')} className="flex flex-wrap gap-2">
        <button className="chip" aria-pressed={!pick} onClick={() => setPick('')}>{t('rooms.all')} <span className="tabular-nums opacity-75">{rooms.length}</span></button>
        {CONDITIONS.filter((c) => count(c) || pick === c).map((c) => (
          <button key={c} className="chip" aria-pressed={pick === c} onClick={() => setPick(c)}>
            <span aria-hidden>{ICON[c]}</span>{t(`condition.${c}`)} <span className="tabular-nums opacity-75">{count(c)}</span>
          </button>
        ))}
      </div>
      {[...new Set(shown.map((r) => r.floor))].map((f) => (
        <section key={f} className="space-y-2">
          <h3 className="text-sm font-bold uppercase tracking-wider text-slate-600">{t('rooms.floor', { floor: f })}</h3>
          <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{shown.filter((r) => r.floor === f).map(card)}</ul>
        </section>
      ))}
    </>
  )
}

/** Grey shimmering boxes while the first answer is on its way. */
export function Skeleton({ n = 3 }: { n?: number }) {
  return <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-hidden>{Array.from({ length: n }, (_, i) => <div key={i} className="skeleton" />)}</div>
}

export function Alert({ text }: { text: string }) {
  const { t } = useTranslation()
  if (!text) return null
  return <p role="alert" className="animate-shake rounded-xl border-l-4 border-red-600 bg-red-50 p-3 font-semibold text-red-800 shadow-sm">⚠ {t(text)}</p>
}

/** Success box. ISS-045: always on the page, so screen readers read new text; takes focus when the pressed button goes away. */
export function Done({ text }: { text: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => { if (text) ref.current?.focus() }, [text])
  return (
    <div ref={ref} role="status" tabIndex={-1}>
      {text && <p key={text} className="animate-pop rounded-xl border-l-4 border-emerald-600 bg-emerald-50 p-3 font-semibold text-emerald-900 shadow-sm">✓ {text}</p>}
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

export const big = 'btn'
