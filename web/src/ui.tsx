import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { usePage, useShow } from './usePage'
import { clock } from './dates'
import { useTranslation } from 'react-i18next'
import { api, ApiError, errorKey } from './api'
import Scene, { Skyline, type SceneName } from './Scene'

export const FLAGS = ['vip', 'early_arrival', 'late_checkout', 'dnd', 'refused_service', 'make_up_room', 'green'] as const
export type RoomFlags = Partial<Record<(typeof FLAGS)[number], boolean>>
/** Ready only as the server said it: agent #4's Ready task, or an Inspected room with no task (demo data). */
export const isReady = (r: { task_status: string | null; condition: string }) =>
  !r.condition.startsWith('out_of') && (r.task_status === 'ready' || (!r.task_status && r.condition === 'inspected'))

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

/** Take a rush off a room (front desk, supervisor, manager). Shown only while the room is rushed; the worker applies it in a few seconds. */
export function RushOff({ room, done }: { room: { id: string; number: string; rushed: boolean }; done: (msg: string, err: string) => void }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false) // stays on after it worked, until the room is no longer rushed
  useEffect(() => { if (!room.rushed) setBusy(false) }, [room.rushed])
  if (!room.rushed) return null
  async function off() {
    if (busy) return
    setBusy(true)
    try {
      await api(`/rooms/${room.id}/rush`, undefined, 'DELETE')
      done(t('desk.unrushed', { number: room.number }), '')
    } catch (e) {
      setBusy(false)
      done('', errorKey(e))
    }
  }
  return (
    <button className="btn btn-ghost btn-sm w-full" aria-disabled={busy} onClick={off}
            aria-label={t('desk.unrushRoom', { number: room.number })}><span aria-hidden>✕</span> {t('desk.unrush')}</button>
  )
}

/** A phone number as a link that calls. */
export const tel = (phone: string) => `tel:${phone.replace(/[^+\d]/g, '')}`

/** Which day the server says it is, in hotel time: the ending of the words that name it. */
const DAY: Record<number, string> = { [-1]: 'yesterday', 1: 'tomorrow' }

/** Front desk: the time the guest arrives. The server knows the hotel's clock: it says "late", and refuses a time that has passed
 *  today until the person says "tomorrow". The worker saves the time in a few seconds. */
export function Arrival({ room, done, small = false }: { small?: boolean; room: { id: string; number: string; arrival_time: string | null; arrival_day: number | null; late: boolean }; done: (msg: string, err: string) => void }) {
  const { t } = useTranslation()
  const [at, setAt] = useState('')
  const [passed, setPassed] = useState(false) // the warning is open
  const box = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  async function save(v: string | null, tomorrow = false) {
    if (busy || v === '') return
    setBusy(true)
    try {
      await api(`/rooms/${room.id}/arrival`, { at: v, tomorrow })
      done(t(v ? 'arrival.sent' : 'arrival.cleared', { number: room.number, time: v && clock(v), context: tomorrow ? 'tomorrow' : undefined }), '')
      setAt('')
      setPassed(false)
    } catch (e) {
      if (e instanceof ApiError && e.code === 'TIME_PASSED') return setPassed(true)
      done('', errorKey(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="space-y-1.5">
      {room.arrival_time && (
        <p className="flex flex-wrap items-center gap-1.5 text-sm font-semibold text-stone-800">
          <span aria-hidden>🛎</span> {t('arrival.at', { time: clock(room.arrival_time), context: DAY[room.arrival_day ?? 0] })}
          {room.late && <span className="animate-pop rounded-full bg-red-100 px-2.5 font-bold text-red-800 ring-1 ring-red-400">⚠ {t('arrival.late')}</span>}
        </p>
      )}
      {/* folded by default: 50 open time boxes made the phone board far too long */}
      <details>
        <summary className={`btn btn-ghost btn-sm list-none [&::-webkit-details-marker]:hidden ${small ? 'absolute top-2 right-2 w-12' : 'w-full'}`} title={small ? t('arrival.open') : undefined}>
          <Icon name="requests" className="size-5" />{small ? <span className="sr-only">{t('arrival.open')}</span> : t('arrival.open')}</summary>
        <div className="mt-2 flex flex-wrap items-end gap-2">
        <label className="min-w-32 flex-1 text-sm font-semibold text-stone-700">
          {t('arrival.label')}
          <input ref={box} type="time" className="field" value={at} onChange={(e) => { setAt(e.target.value); setPassed(false) }}
                 aria-label={t('arrival.room', { number: room.number })} />
        </label>
        <button className="btn btn-ghost btn-sm" aria-disabled={busy || !at} onClick={() => save(at)}
                aria-label={t('arrival.setRoom', { number: room.number })}>{t('arrival.set')}</button>
        {room.arrival_time && (
          <button className="btn btn-ghost btn-sm" aria-disabled={busy} onClick={() => save(null)}
                  aria-label={t('arrival.clearRoom', { number: room.number })}>{t('arrival.clear')}</button>
        )}
        </div>
        {passed && (
          <div role="alert" className="mt-2 space-y-2 rounded-xl border-l-4 border-amber-600 bg-amber-50 p-3 font-semibold text-amber-950">
            <p>{t('arrival.passed')}</p>
            <div className="flex flex-wrap gap-2">
              <button className="btn btn-ghost btn-sm" onClick={() => { setPassed(false); box.current?.focus() }}>{t('arrival.change')}</button>
              <button className="btn btn-primary btn-sm" aria-disabled={busy} onClick={() => save(at, true)}>{t('arrival.tomorrow')}</button>
            </div>
          </div>
        )}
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

export const ICON: Record<string, string> = { dirty: '🧹', pickup: '🧺', clean: '✨', inspected: '✅', out_of_order: '🔧', out_of_service: '⛔' }

/** Guests staying on, leaving and coming today: a room's occupancy -> the name of its Dashboard card. */
const STAYS: Record<string, string> = { occupied: 'stay', due_out: 'departures', arrival_today: 'arrivals' }
/** The one rule for the number on a Dashboard card and for the rooms its link shows. */
export const inStay = (stay: string) => (r: { occupancy: string }) => r.occupancy === stay

type Staged = Parameters<typeof stage>[0]
/** Filter buttons for All rooms, counted by `stage`, the same rule as the Dashboard and the Room board. Every room is in exactly one. */
export function StageChips({ rooms, pick, onPick, children }: { rooms: Staged[]; pick: string; onPick: (s: Stage | '') => void; children?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <div role="group" aria-label={t('rooms.filter')} className="flex flex-wrap gap-2">
      <button className="chip" aria-pressed={!pick} onClick={() => onPick('')}>{t('rooms.all')} <span className="tabular-nums">{rooms.length}</span></button>
      {children}
      {STAGES.map((s) => (
        <button key={s} className="chip" aria-pressed={pick === s} onClick={() => onPick(s)}>
          <span aria-hidden>{STAGE_ICON[s]}</span>{t(`stage.${s}`)} <span className="tabular-nums">{rooms.filter((r) => stage(r) === s).length}</span>
        </button>
      ))}
    </div>
  )
}

/** The one status word of a room, for every role and screen: its `stage`; a closed room says which way (Out of order, Out of service). */
export const statusKey = (r: Staged) => stage(r) === 'out' ? `condition.${r.condition}` : `stage.${stage(r)}`
const STAGE_CHIP: Record<Stage, string> = { dirty: CHIP.dirty, progress: 'bg-amber-100 text-amber-900', check: 'bg-violet-100 text-violet-900', clean: CHIP.clean, ready: CHIP.inspected, out: CHIP.out_of_service }
/** The room's status in a coloured pill. */
export function StatusChip({ room }: { room: Staged }) {
  const { t } = useTranslation()
  return <span className={`rounded-full px-2 text-sm font-semibold ${STAGE_CHIP[stage(room)]}`}>{t(statusKey(room))}</span>
}

/** Rooms by floor, with filter chips (StageChips). `card` draws one <li>. */
export function RoomBoard<R extends Staged & { id: string; floor: number; occupancy: string }>({ rooms, card }: { rooms: R[]; card: (r: R) => ReactNode }) {
  const { t } = useTranslation()
  const [show, setPick] = useShow()
  const stays = STAYS[show] // opened from a Dashboard card
  const pick = stays || STAGES.some((s) => s === show) ? show : '' // any other word in the address = all rooms
  const shown = !pick ? rooms : rooms.filter(stays ? inStay(pick) : (r) => stage(r) === pick)
  return (
    <>
      <StageChips rooms={rooms} pick={pick} onPick={setPick}>
        {stays && <button className="chip" aria-pressed>{t(`dash.${stays}`)} <span className="tabular-nums">({shown.length})</span></button>}
      </StageChips>
      {pick && !shown.length && <p className="card">{t(stays ? `rooms.no_${stays}` : 'board.none')}</p>}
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

let hideOld = () => {} // the success message now on the screen, if any: a new one, or a new action, takes it away
/** The result of an action, top right, over the page: also seen far down a long page, for every staff page.
 *  Success goes away after 5 seconds, not while the mouse or the keyboard focus is on it. An error stays until it is closed or the next action.
 *  The boxes are always there, so screen readers read a new text.
 *  action: a button beside the success text, like Undo. The page says when it goes away (msg = ''). */
export function Toast({ msg, err = '', onClose, action }: { msg: string; err?: string; onClose?: () => void; action?: ReactNode }) {
  const { t } = useTranslation()
  const [shown, setShown] = useState('')
  const [mouse, setMouse] = useState(false)
  const [focus, setFocus] = useState(false)
  useEffect(() => {
    setShown(msg)
    setMouse(false)
    setFocus(false)
    if (!msg) return
    hideOld()
    const hide = hideOld = () => setShown('')
    return () => { if (hideOld === hide) hideOld = () => {} }
  }, [msg])
  useEffect(() => {
    if (!shown || mouse || focus || action) return
    const id = setTimeout(() => setShown(''), 5000)
    return () => clearTimeout(id)
  }, [shown, mouse, focus, !action]) // eslint-disable-line react-hooks/exhaustive-deps
  // ISS-045: when the pressed button (or this box's X) is gone, the keyboard goes on from the page's title, not from the top.
  useEffect(() => {
    if (!msg || document.activeElement !== document.body) return
    const title = document.querySelector<HTMLElement>('main h2, main h1')
    if (title) { title.tabIndex = -1; title.focus({ preventScroll: true }) }
  }, [msg, shown])
  const line = (text: string, cls: string, close: () => void, more?: ReactNode) => text && (
    <p key={text} className={`pointer-events-auto flex animate-pop items-center gap-3 rounded-xl border-l-4 py-1 pr-1 pl-4 font-semibold shadow-xl ${cls}`}>
      <span className="wrap-anywhere">{text}</span>
      {more}
      <button className="grid size-11 shrink-0 cursor-pointer place-items-center rounded-lg text-2xl before:content-['×'] hover:bg-black/5" aria-label={t('close')} onClick={close} />
    </p>
  )
  // into <body>: main is animated, and "fixed" does not work inside it
  return createPortal(
    <div className="pointer-events-none fixed top-14 right-0 z-30 flex max-w-md flex-col items-end gap-2 p-3 print:hidden"
         onMouseEnter={() => setMouse(true)} onMouseLeave={() => setMouse(false)} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)}>
      <div role="status">{line(shown && `✓ ${shown}`, 'border-emerald-600 bg-emerald-50 text-emerald-900', () => { setShown(''); if (action) onClose?.() }, action)}</div>
      <div role="alert">{line(err && `⚠ ${t(err)}`, 'border-red-600 bg-red-50 text-red-800', () => onClose?.())}</div>
    </div>, document.body)
}
/** Only the success message; the page shows its errors itself (Alert). */
export const Done = ({ text }: { text: string }) => <Toast msg={text} />

/** The website's own popup. It opens with the focus on its first control; Escape closes it. `alert`: a question before something that cannot be undone. */
export function Popup({ title, text, alert = false, onClose, children }: { title: string; text?: string; alert?: boolean; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useLayoutEffect(() => {
    const d = ref.current!
    d.showModal()
    return () => d.close() // gives the focus back to the button that opened it
  }, [])
  return (
    <dialog ref={ref} role={alert ? 'alertdialog' : undefined} aria-labelledby={id} aria-describedby={text ? `${id}-text` : undefined}
            className="m-auto w-[min(28rem,calc(100%-2rem))] space-y-4 rounded-2xl bg-white p-5 text-stone-900 shadow-2xl backdrop:bg-stone-900/60 sm:p-6"
            onCancel={(e) => { e.preventDefault(); onClose() }}>
      <h2 id={id} className="heading text-xl font-bold wrap-anywhere">{title}</h2>
      {text && <p id={`${id}-text`}>{text}</p>}
      {children}
    </dialog>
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

/** A private photo and its full-size link. Loaded with this tab's own login: a plain <img src> sends only the cookie all tabs share. */
export function Photo({ path, label, alt, className, children }: { path: string; label: string; alt?: string; className?: string; children?: ReactNode }) {
  const [src, setSrc] = useState<string>()
  useEffect(() => {
    let url = '', gone = false, again: ReturnType<typeof setTimeout>
    const load = () => api<Blob>(path).then((b) => { if (!gone) setSrc(url = URL.createObjectURL(b)) }, (e) => {
      if (gone) return
      setSrc('')
      if (!(e instanceof ApiError && e.status >= 400 && e.status < 500)) again = setTimeout(load, 5_000) // no signal or a server fault: try again
    })
    load()
    return () => { gone = true; clearTimeout(again); if (url) URL.revokeObjectURL(url) }
  }, [path])
  return (
    <a href={src || undefined} target="_blank" rel="noopener" aria-label={label}
       className={children ? className : 'block rounded-lg focus-visible:ring-4 focus-visible:ring-brand-300'}>
      {children ?? (src === undefined ? <span className={`skeleton block ${className}`} /> : <img src={src || undefined} alt={alt} className={className} />)}
    </a>
  )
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
  const running = useRef(false) // `busy` changes only on the next redraw; two sends in the same moment would both pass it
  /** true = it worked. */
  async function run(fn: () => Promise<string>) {
    if (running.current) return false
    running.current = true
    setBusy(true)
    setErr('')
    setMsg('')
    hideOld()
    try {
      setMsg(await fn())
      return true
    } catch (e) {
      setErr(errorKey(e))
      return false
    } finally {
      running.current = false
      setBusy(false)
    }
  }
  return { msg, err, busy, run, clear: () => { setErr(''); setMsg('') } }
}

export const big = 'btn'

/** Line icons for the side menu and the dashboards. */
const LINES: Record<string, string> = {
  home: 'M4 4h7v7H4z M13 4h7v4h-7z M13 11h7v9h-7z M4 14h7v6H4z',
  board: 'M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z',
  assign: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M2.5 20a6.5 6.5 0 0 1 13 0 M19 8v6 M16 11h6',
  inspect: 'M9 4h6v3H9z M9 5H5v16h14V5h-4 M8.5 14l2.5 2.5 4.5-5',
  rooms: 'M3 19v-8 M3 16h18v3 M21 16v-2a4 4 0 0 0-4-4h-7v6 M6.5 13a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z',
  change: 'M4 9h13l-3-3 M20 15H7l3 3',
  requests: 'M6 16V11a6 6 0 0 1 12 0v5l2 2H4z M10 21h4',
  repairs: 'M14.5 6.5a4 4 0 0 1 5-1.5l-2.5 2.5 1.5 2L21 7a4 4 0 0 1-5.5 5L8 19.5a2 2 0 0 1-3-3L12.5 9a4 4 0 0 1 2-2.5z',
  linen: 'M4 9h16l-1.5 11h-13z M8 9l3-6 M16 9l-3-6 M9 13v4 M12 13v4 M15 13v4',
  lost: 'M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13z M15.5 15.5L21 21',
  profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0',
  report: 'M4 20h16 M7 20v-7 M12 20V5 M17 20V10',
  in: 'M11 4h8v16h-8 M3 12h11 M10 8l4 4-4 4',
  out: 'M13 4H5v16h8 M10 12h11 M17 8l4 4-4 4',
  website: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c3 3 3 15 0 18 M12 3c-3 3-3 15 0 18',
  minibar: 'M10 3h4v5l2 3v10H8V11l2-3z M8 14h8',
  clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2',
  alert: 'M12 4L2.5 20h19z M12 10v4 M12 17v.5',
}
export function Icon({ name, className = 'size-6' }: { name: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={`${className} shrink-0`} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={LINES[name]} />
    </svg>
  )
}

/** Same list as DAMAGE_ITEMS in db/models.py: what a cleaner or a manager can report as broken. */
export const DAMAGE_ITEMS = ['leak', 'light', 'smashed', 'broken_furniture', 'electrical', 'bathroom_fixture', 'window_or_door', 'appliance', 'stain_or_tear', 'other'] as const

/** Colour banner on top of a page: title, one line of help and a small moving hotel drawing. */
export function Stage({ scene, tint, className = '', sceneClass = '', children }: { scene: SceneName; tint: string; className?: string; sceneClass?: string; children: ReactNode }) {
  return (
    <div className={`stage bg-linear-to-br ${tint} ${className}`}>
      <span className="moon" aria-hidden />
      <Skyline />
      <Scene name={scene} className={`stage-scene ${sceneClass}`} />
      {children}
    </div>
  )
}

export function Hero({ id, title, text, scene, tint }: { id: string; title: string; text: string; scene: SceneName; tint: string }) {
  return (
    <Stage scene={scene} tint={tint} className="stage-hero">
      <div className="max-w-2xl p-5 sm:p-8">
        <h2 id={id} className="title text-3xl text-white sm:text-5xl">{title}</h2>
        <p className="mt-2 max-w-xl text-balance text-white sm:text-lg">{text}</p>
      </div>
    </Stage>
  )
}

/** A row of big numbers. n is undefined while loading. */
export function Stats({ cards }: { cards: { key: string; icon: string; label: string; n?: number; tint: string }[] }) {
  return (
    <div className="stagger grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      {cards.map((c) => (
        <div key={c.key} data-stat={c.key} className="card flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:gap-4 sm:p-5">
          <span className={`grid size-12 shrink-0 place-items-center rounded-xl ${c.tint}`}><Icon name={c.icon} /></span>
          <div className="min-w-0">
            <p className="text-xs font-bold tracking-wide text-slate-600 uppercase">{c.label}</p>
            <p className="font-display overflow-hidden text-3xl font-extrabold text-slate-900"><span key={c.n} className="roll">{c.n ?? '–'}</span></p>
          </div>
        </div>
      ))}
    </div>
  )
}
export const TINT = { good: 'bg-emerald-100 text-emerald-800', warn: 'bg-orange-100 text-orange-800', info: 'bg-sky-100 text-sky-800', bad: 'bg-rose-100 text-rose-800' }

/** Nothing to show: a drawing, one clear sentence and what will appear here. */
export function Empty({ scene, title, text }: { scene: SceneName; title: string; text: string }) {
  return (
    <div className="card flex flex-col items-center gap-2 p-6 text-center">
      <Scene name={scene} className="w-full max-w-sm rounded-xl bg-linear-to-b from-slate-950 to-indigo-900" />
      <p className="mt-2 text-lg font-bold text-slate-900">{title}</p>
      <p className="max-w-lg text-slate-700">{text}</p>
    </div>
  )
}

/** Under the main status: the cleaning status an Out of service room keeps, and a warning when guests have booked it. */
export type Out = { condition: string; cleaning: string | null; booked: number; to_inspect: boolean }
export function OutNote({ room }: { room: Out }) {
  const { t } = useTranslation()
  if (!room.condition.startsWith('out_of')) return null
  return (
    <>
      {room.cleaning && <p className="text-sm">{t('out.cleaning', { status: t(`condition.${room.cleaning}`) })}</p>}
      {room.booked > 0 && <p className="rounded-lg bg-red-50 px-2 py-1 text-sm font-bold text-red-800">⚠ {t('out.booked', { count: room.booked })}</p>}
    </>
  )
}
/** The same main status where only the task is known: the cleaner's phone and the inspections. */
export function OutChip({ out }: { out: boolean }) {
  const { t } = useTranslation()
  return out ? <p className={`w-fit rounded-full px-2.5 text-sm font-semibold ${CHIP.out_of_service}`}><span aria-hidden>{ICON.out_of_service}</span> {t('condition.out_of_service')}</p> : null
}

/** One simple step per room for the dashboards. "ready" (isReady) and "check" (the rooms in Rooms to inspect) only when the server says so. */
export const STAGES = ['dirty', 'progress', 'check', 'clean', 'ready', 'out'] as const
export type Stage = (typeof STAGES)[number]
export const stage = (r: { task_status: string | null; condition: string; to_inspect: boolean }): Stage =>
  r.condition.startsWith('out_of') ? 'out'
    : isReady(r) ? 'ready'
      : r.task_status === 'cleaning' ? 'progress'
        : r.to_inspect ? 'check'
        : ['clean', 'inspected'].includes(r.condition) ? 'clean' : 'dirty'
export const STAGE_BG: Record<Stage, string> = { dirty: 'bg-rose-700', progress: 'bg-amber-700', check: 'bg-violet-700', clean: 'bg-sky-700', ready: 'bg-emerald-700', out: 'bg-stone-600' }
export const STAGE_ICON: Record<Stage, string> = { dirty: '🧹', progress: '🫧', check: '🔍', clean: '✨', ready: '✅', out: '🔧' }

// "Asha Rao" -> AR; a numbered name ("Cleaner A1") -> A1, so two people never look the same.
export const initials = (name: string) => {
  const words = name.trim().split(/\s+/)
  const last = words[words.length - 1]
  return (/\d/.test(last) ? last.slice(0, 3) : words.map((w) => w[0]).join('').slice(0, 2)).toUpperCase()
}

type Go = (key: string) => void
/** A page split into sections: the side menu (on a phone: a grid on top), and one open section at a time (the first one at the start).
 *  `count`: open things waiting in a section that is not on screen, so nothing is missed.
 *  The menu is drawn into App's #side box, outside <main>: main is animated, and "fixed" does not work inside it. */
export function Sections({ list, light = false }: { list: { key: string; title: string; count?: number; body: ReactNode | ((go: Go) => ReactNode) }[]; light?: boolean }) {
  const { t } = useTranslation()
  const [open, go] = usePage(list.map((s) => s.key))
  const body = list.find((s) => s.key === open)?.body
  const side = document.getElementById('side')
  return (
    <>
      {side && createPortal(
        <nav aria-label={t('sections')} className={`side ${light ? 'side-light' : ''}`}>
          {list.map((s) => (
            <button key={s.key} aria-pressed={open === s.key} onClick={() => go(s.key)}>
              <Icon name={s.key} /><span>{s.title}</span>
              {!!s.count && <b>{s.count}</b>}
            </button>
          ))}
        </nav>, side)}
      {typeof body === 'function' ? body(go) : body}
    </>
  )
}
