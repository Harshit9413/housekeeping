import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, errorKey } from './api'
import { GuestRequests } from './GuestRequests'
import { FoundItem } from './LostFound'
import { Alert, big, Done, Flags, Skeleton, useLoad, type RoomFlags } from './ui'

type Task = RoomFlags & {
  id: string
  number: string
  floor: number
  status: 'assigned' | 'cleaning'
  priority_reason: string | null
  cleaning_type: string
}
// photos / photos_needed: from the AI photo check backend; old servers leave them out (then photos show, never block).
type Detail = Task & { room_id: string; occupancy: string; checklist: { id: string; must: boolean }[]; photos?: Record<string, string>; photos_needed?: boolean }
export const SLOTS = ['bed', 'bathroom', 'mirror', 'floor', 'overview'] as const

/** E-01 My rooms and E-02 Room / checklist (UI_SPEC §6). Two pages, one shown at a time. */
export default function Cleaner() {
  const [open, setOpen] = useState<string | null>(null)
  const [msg, setMsg] = useState('')
  // ISS-045: the success box stays on the page across both pages, so screen readers read new text
  return (
    <div className="space-y-3">
      <Done text={msg} />
      {open ? <Room id={open} onBack={(m) => { setOpen(null); setMsg(m) }} />
            : <><GuestRequests mine /><MyRooms onOpen={(id) => { setOpen(id); setMsg('') }} /></>}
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
    <button className={`card flex w-full flex-col items-start gap-1 text-left active:scale-[0.98] ${next ? 'border-2 border-brand-500 bg-brand-50/60 ring-4 ring-brand-100' : ''}`}
            onClick={() => onOpen(r.id)}>
      <span className="text-2xl font-extrabold text-stone-900">{t('room', { number: r.number })}</span>
      <span>{t(`types.${r.cleaning_type}`)}{r.status === 'cleaning' && <> · <b className="rounded-full bg-amber-100 px-2 text-amber-900">{t('cleaner.inProgress')}</b></>}</span>
      <Flags room={r} />
      {r.priority_reason && <span className="text-stone-700">{t('cleaner.why', { reason: r.priority_reason })}</span>}
    </button>
  )
  return (
    <section className="space-y-3">
      <h2 ref={h2} tabIndex={-1} className="heading text-2xl font-extrabold">{t('cleaner.myRooms')}</h2>
      <Alert text={error} />
      {data && done !== undefined && (
        <p className="card text-lg font-semibold">
          {t('cleaner.progress', { done, total: done + data.length })}
          <progress className="mt-2 block h-4 w-full" value={done} max={done + data.length || 1} aria-hidden />
        </p>
      )}
      {!data && !error && <Skeleton n={2} />}
      {data?.length === 0 && <p className="card animate-pop text-center text-lg">🎉 {t('cleaner.none')}</p>}
      {data?.[0] && (
        <div className="space-y-1">
          <h3 className="text-lg font-bold text-brand-800">➜ {t('cleaner.next')}</h3>
          {card(data[0], true)}
        </div>
      )}
      {data && data.length > 1 && <h3 className="text-lg font-bold text-stone-700">{t('cleaner.later')}</h3>}
      <ol className="stagger space-y-3">
        {data?.slice(1).map((r) => <li key={r.id}>{card(r, false)}</li>)}
      </ol>
    </section>
  )
}

const MINIBAR = ['water', 'soft_drink', 'juice', 'beer', 'snack', 'chocolate'] // same list as db/models.py MINIBAR_ITEMS

function Room({ id, onBack }: { id: string; onBack: (msg: string) => void }) {
  const { t } = useTranslation()
  const h2 = useFocus()
  const { data, error, load } = useLoad<Detail>(`/tasks/${id}`)
  const [done, setDone] = useState<string[]>([])
  const [restocked, setRestocked] = useState(false)
  const [minibar, setMinibar] = useState<Record<string, number>>({}) // item -> how many the guest used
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
        await api(`/tasks/${id}/finish`, { done, restocked, minibar })
        onBack(t('cleaner.sent', { number: data.number }))
      }
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  async function flag(f: 'dnd' | 'refused_service') {
    if (busy || !data) return
    setBusy(true)
    setErr('')
    try {
      await api(`/rooms/${data.room_id}/flags`, { flag: f, on: true })
      onBack(t('cleaner.flagSent', { number: data.number, flag: t(`flags.${f}`) }))
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setBusy(false)
    }
  }

  const tick = 'flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border-2 border-white bg-white/85 px-3 text-lg shadow-sm transition has-checked:border-emerald-400 has-checked:bg-emerald-50 has-disabled:cursor-default has-disabled:opacity-60'
  return (
    <section className="space-y-4">
      <button className="btn btn-ghost" onClick={() => onBack('')}>← {t('cleaner.back')}</button>
      <h2 ref={h2} tabIndex={-1} className="heading text-3xl font-extrabold">{data ? t('room', { number: data.number }) : t('app.loading')}</h2>
      <Alert text={error || err} />
      {data && (
        <>
          <p className="inline-block rounded-full bg-brand-100 px-3 py-1 font-semibold text-brand-900">{t(`types.${data.cleaning_type}`)}</p>
          <Flags room={data} />
          {data.priority_reason && <p className="text-stone-700">{t('cleaner.why', { reason: data.priority_reason })}</p>}
          <fieldset className="card space-y-2">
            <legend className="mb-2 text-lg font-bold">{t('cleaner.checklist')}</legend>
            {!cleaning && <p className="text-stone-700">{t('cleaner.startFirst')}</p>}
            {data.checklist.map((c) => (
              <label key={c.id} className={tick}>
                <input type="checkbox" className="h-6 w-6 accent-emerald-600" disabled={!cleaning} checked={done.includes(c.id)}
                       onChange={(e) => setDone(e.target.checked ? [...done, c.id] : done.filter((d) => d !== c.id))} />
                <span className="flex-1">{t(`checklist.${c.id}`)}</span>
                {c.must && <span className="rounded-full bg-rose-100 px-2 text-sm font-bold text-rose-900">{t('cleaner.must')}</span>}
              </label>
            ))}
          </fieldset>
          <fieldset className="card">
            <legend className="mb-2 text-lg font-bold">{t('cleaner.restock')}</legend>
            <label className={tick}>
              <input type="checkbox" className="h-6 w-6 accent-emerald-600" disabled={!cleaning} checked={restocked} onChange={(e) => setRestocked(e.target.checked)} />
              <span>{t('cleaner.restocked')}</span>
            </label>
          </fieldset>
          <fieldset className="card space-y-2">
            <legend className="mb-2 text-lg font-bold">{t('minibar.used')}</legend>
            {MINIBAR.map((item) => {
              const n = minibar[item] ?? 0
              const set = (v: number) => { const { [item]: _, ...rest } = minibar; setMinibar(v ? { ...rest, [item]: v } : rest) }
              return (
                <div key={item} className="flex items-center gap-3">
                  <span className="flex-1 text-lg">{t(`minibar.items.${item}`)}</span>
                  <button className="btn btn-ghost min-h-12 min-w-12" disabled={!cleaning || n === 0} onClick={() => set(n - 1)}
                          aria-label={t('minibar.less', { item: t(`minibar.items.${item}`) })}>−</button>
                  <span className="w-8 text-center text-xl font-bold" aria-live="polite">{n}</span>
                  <button className="btn btn-ghost min-h-12 min-w-12" disabled={!cleaning || n === 20} onClick={() => set(n + 1)}
                          aria-label={t('minibar.more', { item: t(`minibar.items.${item}`) })}>+</button>
                </div>
              )
            })}
          </fieldset>
          {data.photos_needed !== false && <Photos id={id} cleaning={cleaning} saved={data.photos ?? {}} onSent={() => setErr('')} />}
          <button className={`${big} min-h-16 w-full text-2xl ${cleaning ? 'btn-go' : 'btn-primary'}`}
                  aria-disabled={busy} onClick={act}>
            {cleaning ? t('cleaner.finish') : t('cleaner.start')}
          </button>
          {['occupied', 'due_out'].includes(data.occupancy) && <section className="card space-y-2" aria-labelledby="guest-no">
            <h3 id="guest-no" className="text-lg font-bold">{t('cleaner.guest')}</h3>
            <p className="text-stone-700">{t('cleaner.guestHint')}</p>
            <div className="grid gap-2 sm:grid-cols-2">
              <button className="btn btn-ghost" aria-disabled={busy} onClick={() => flag('dnd')}><span aria-hidden>🚪</span> {t('flags.dnd')}</button>
              <button className="btn btn-ghost" aria-disabled={busy} onClick={() => flag('refused_service')}><span aria-hidden>✋</span> {t('flags.refused_service')}</button>
            </div>
          </section>}
          <FoundItem roomId={data.room_id} />
        </>
      )}
    </section>
  )
}

/** AI photo check: one photo per slot while cleaning. The back camera opens; each photo is sent at once (a new one replaces it). */
function Photos({ id, cleaning, saved, onSent }: { id: string; cleaning: boolean; saved: Record<string, string>; onSent: () => void }) {
  const { t } = useTranslation()
  const [mine, setMine] = useState<Record<string, string>>({}) // slot -> local preview, this visit only (cleaners cannot load photos back)
  const [sending, setSending] = useState('')
  const [err, setErr] = useState('')
  const taken = (s: string) => s in mine || s in saved
  async function send(slot: string, file: File | undefined) {
    if (!file || sending) return
    setSending(slot)
    setErr('')
    try {
      await api(`/tasks/${id}/photos/${slot}`, file)
      setMine((m) => { if (m[slot]) URL.revokeObjectURL(m[slot]); return { ...m, [slot]: URL.createObjectURL(file) } })
      onSent() // an old "take every photo" warning is out of date now
    } catch (e) {
      setErr(errorKey(e))
    } finally {
      setSending('')
    }
  }
  const done = SLOTS.filter(taken).length
  return (
    <fieldset className="card space-y-2">
      <legend className="mb-2 text-lg font-bold">{t('photos.title')}</legend>
      <p className="text-stone-700">{cleaning ? t('photos.hint') : t('photos.startFirst')}</p>
      <p className="font-semibold" role="status">{t('photos.count', { done, total: SLOTS.length })}</p>
      <Alert text={err} />
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {SLOTS.map((s) => {
          const name = t(`photos.slots.${s}`)
          return (
            <li key={s}>
              {/* the label is the 48 dp button; the real file input is hidden but still reachable by keyboard */}
              <label className={`flex min-h-24 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 p-2 text-center font-semibold has-focus-visible:ring-4 has-focus-visible:ring-brand-300 has-disabled:cursor-default has-disabled:opacity-60 ${taken(s) ? 'border-emerald-400 bg-emerald-50' : 'border-dashed border-stone-400 bg-white/85'}`}>
                <input type="file" accept="image/*" capture="environment" className="sr-only" disabled={!cleaning || !!sending}
                       aria-label={t(taken(s) ? 'photos.retake' : 'photos.take', { slot: name })}
                       onChange={(e) => { send(s, e.target.files?.[0]); e.target.value = '' }} />
                {mine[s] ? <img src={mine[s]} alt="" className="h-16 w-full rounded-lg object-cover" />
                         : <span aria-hidden className="text-2xl">📷</span>}
                <span>{name}</span>
                <span className="text-sm">{sending === s ? t('photos.sending') : taken(s) ? `✓ ${t('photos.taken')}` : ''}</span>
              </label>
            </li>
          )
        })}
      </ul>
    </fieldset>
  )
}
