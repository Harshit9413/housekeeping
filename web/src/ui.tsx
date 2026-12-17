import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'

export const FLAGS = ['vip', 'early_arrival', 'late_checkout', 'dnd', 'refused_service', 'make_up_room', 'green'] as const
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

/** Supervisor and manager: switch a guest's Do not disturb / Refused service / green option off. The worker applies it in a few seconds. */
export function FlagOff({ room, done }: { room: RoomFlags & { id: string; number: string }; done: (msg: string, err: string) => void }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState<string[]>([])  // stays off until the worker clears the flag: a second tap would be TRY_AGAIN
  async function off(flag: string) {
    if (busy || sent.includes(flag)) return
    setBusy(true)
    try {
      await api(`/rooms/${room.id}/flags`, { flag, on: false })
      setSent((s) => [...s, flag])
      done(t('flagOff.sent', { number: room.number, flag: t(`flags.${flag}`) }), '')
    } catch (e) {
      done('', errorKey(e))
    } finally {
      setBusy(false)
    }
  }
  return (['dnd', 'refused_service', 'green'] as const).filter((f) => room[f]).map((f) => (
    <button key={f} className="btn btn-ghost btn-sm w-full" aria-disabled={busy || sent.includes(f)} onClick={() => off(f)}
            aria-label={t('flagOff.room', { flag: t(`flags.${f}`), number: room.number })}>
      <span aria-hidden>✓</span> {t('flagOff.go', { flag: t(`flags.${f}`) })}
    </button>
  ))
}

// ponytail: shows the browser's clock; same as hotel time while staff use the hotel's own computers.
const hm = (iso: string) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

/** Front desk: the time the guest arrives today. The server says "late"; the worker saves the time in a few seconds. */
export function Arrival({ room, done }: { room: { id: string; number: string; arrival_at?: string | null; late?: boolean }; done: (msg: string, err: string) => void }) {
  const { t } = useTranslation()
  const [at, setAt] = useState('')
  const [busy, setBusy] = useState(false)
  async function save(v: string | null) {
    if (busy || v === '') return
    setBusy(true)
    try {
      await api(`/rooms/${room.id}/arrival`, { at: v })
      done(t(v ? 'arrival.sent' : 'arrival.cleared', { number: room.number, time: v }), '')
      setAt('')
    } catch (e) {
      done('', errorKey(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="space-y-1.5">
      {room.arrival_at && (
        <p className="flex flex-wrap items-center gap-1.5 text-sm font-semibold text-stone-800">
          <span aria-hidden>🛎</span> {t('arrival.at', { time: hm(room.arrival_at) })}
          {room.late && <span className="animate-pop rounded-full bg-red-100 px-2.5 font-bold text-red-800 ring-1 ring-red-400">⚠ {t('arrival.late')}</span>}
        </p>
      )}
      {/* folded by default: 50 open time boxes made the phone board far too long */}
      <details>
        <summary className="btn btn-ghost btn-sm w-fit list-none [&::-webkit-details-marker]:hidden"><span aria-hidden>🛎</span> {t('arrival.open')}</summary>
        <div className="mt-2 flex flex-wrap items-end gap-2">
        <label className="min-w-32 flex-1 text-sm font-semibold text-stone-700">
          {t('arrival.label')}
          <input type="time" className="field" value={at} onChange={(e) => setAt(e.target.value)}
                 aria-label={t('arrival.room', { number: room.number })} />
        </label>
        <button className="btn btn-ghost btn-sm" aria-disabled={busy || !at} onClick={() => save(at)}
                aria-label={t('arrival.setRoom', { number: room.number })}>{t('arrival.set')}</button>
        {room.arrival_at && (
          <button className="btn btn-ghost btn-sm" aria-disabled={busy} onClick={() => save(null)}
                  aria-label={t('arrival.clearRoom', { number: room.number })}>{t('arrival.clear')}</button>
        )}
        </div>
      </details>
    </div>
  )
}

const FLAG_TONE: Record<(typeof FLAGS)[number], string> = {
  vip: 'bg-amber-100 text-amber-900 ring-amber-400',
  early_arrival: 'bg-sky-100 text-sky-900 ring-sky-400',
  late_checkout: 'bg-violet-100 text-violet-900 ring-violet-400',
  dnd: 'bg-rose-100 text-rose-900 ring-rose-400',
  refused_service: 'bg-orange-100 text-orange-900 ring-orange-400',
  make_up_room: 'bg-teal-100 text-teal-900 ring-teal-400',
  green: 'bg-green-100 text-green-900 ring-green-500',
}

/** Card tint + left edge per room condition. Never the only signal: the card says the condition in words too. */
export const TONE: Record<string, string> = {
  dirty: 'border-l-4 border-l-rose-500 bg-rose-50/60',
  pickup: 'border-l-4 border-l-orange-500 bg-orange-50/60',
  clean: 'border-l-4 border-l-sky-500 bg-sky-50/60',
  inspected: 'border-l-4 border-l-emerald-500 bg-emerald-50/60',
  out_of_order: 'border-l-4 border-l-stone-400 bg-stone-100/60',
  out_of_service: 'border-l-4 border-l-stone-400 bg-stone-100/60',
}
/** Small coloured pill for a condition word. */
export const CHIP: Record<string, string> = {
  dirty: 'bg-rose-100 text-rose-900', pickup: 'bg-orange-100 text-orange-900', clean: 'bg-sky-100 text-sky-900',
  inspected: 'bg-emerald-100 text-emerald-900', out_of_order: 'bg-stone-200 text-stone-800', out_of_service: 'bg-stone-200 text-stone-800',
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
          <div className="sticky top-13 z-[5] -mx-2 flex items-baseline gap-2 rounded-lg bg-stone-50/90 px-2 py-1.5 backdrop-blur">
            <h3 className="text-sm font-bold uppercase tracking-wider text-stone-700">{t('rooms.floor', { floor: f })}</h3>
            <span className="text-sm tabular-nums text-stone-600">{t('rooms.floorCount', { count: shown.filter((r) => r.floor === f).length })}</span>
          </div>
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

/** Load now and every 10 seconds (D-025: a plain refresh, no live stream in the POC). `load` refreshes at once.
 *  A new path shows nothing until its own answer comes; a late answer for an old path is dropped. */
export function useLoad<T>(path: string, every = 10_000) {
  const [got, setGot] = useState<{ path: string; data: T | null; error: string }>({ path, data: null, error: '' })
  const now = useRef(path)
  const load = useCallback(() => api<T>(path).then(
    (data) => { if (now.current === path) setGot({ path, data, error: '' }) },
    (e) => { if (now.current === path) setGot((g) => ({ path, data: g.path === path ? g.data : null, error: errorKey(e) })) },
  ), [path])
  useEffect(() => {
    now.current = path
    load()
    const id = setInterval(load, every)
    return () => clearInterval(id)
  }, [path, load, every])
  const fresh = got.path === path
  return { data: fresh ? got.data : null, error: fresh ? got.error : '', load }
}

/** Ids acted on but not yet changed by the worker (about 1 second). They stay hidden until the server stops listing them. */
export function usePending(listed: string[] | undefined) {
  const [pending, setPending] = useState<string[]>([])
  const key = listed?.join() ?? ''
  useEffect(() => setPending((p) => p.filter((id) => listed?.includes(id))), [key]) // eslint-disable-line react-hooks/exhaustive-deps
  return { pending, add: (id: string) => setPending((p) => [...p, id]) }
}

/** Runs one action: clears old messages, shows the success text or the error. */
export function useAction() {
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  async function run(fn: () => Promise<string>) {
    if (busy) return
    setBusy(true)
    setErr('')
    setMsg('')
    try {
      setMsg(await fn())
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }
  return { msg, err, busy, run }
}

export const big = 'btn'
/** The closed headings at the top of a page (Daily report, Lost and found) sit side by side; an opened one takes the full width. */
export const topBar = 'mb-10 flex flex-wrap items-start gap-x-8 border-b border-stone-200 pb-6'
