import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Popup, Skeleton, stage, STAGE_BG, STAGE_ICON, statusKey, Toast, useAction, useLoad } from './ui'

type Room = {
  id: string; number: string; floor: number; room_type: string; turned_off: boolean; occupancy: string; condition: string; task_status: string | null; to_inspect: boolean
  guest: boolean; booked: number; expected: boolean; history: boolean; problem: string | null; since: string | null; waiting: boolean; more: number
}
type Open = { kind: 'add' } | { kind: 'edit' | 'off' | 'delete'; room: Room }

const TYPES = ['standard', 'regular', 'deluxe'] // the names are the hotel website's: hotel.<type>
const STATUSES = ['dirty', 'progress', 'clean', 'ready', 'out', 'off'] as const
/** The filter a room falls under. "Clean, not checked" is a clean room too. */
const statusOf = (r: Room) => { const s = r.turned_off ? 'off' : stage(r); return s === 'check' ? 'clean' : s }
/** The hotel's rule: the last two digits are the room, those before are the floor. 154 = floor 1, 1001 = floor 10, 1 to 99 = ground floor. */
const usualFloor = (number: string) => Math.floor(Number(number) / 100)

/** Add and Edit are the same form. A floor that does not fit the number is asked about, never refused. */
function RoomForm({ room, busy, err, save, cancel, clear }: { room?: Room; busy: boolean; err: string; save: (r: { number: string; floor: number; room_type: string }) => void; cancel: () => void; clear: () => void }) {
  const { t } = useTranslation()
  const [r, setR] = useState({ number: room?.number ?? '', floor: room ? String(room.floor) : '', room_type: room && TYPES.includes(room.room_type) ? room.room_type : '' })
  const [ask, setAsk] = useState(false)
  const set = (change: Partial<typeof r>) => { setR({ ...r, ...change }); setAsk(false); clear() }
  const send = () => save({ ...r, floor: Number(r.floor) })
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (Number(r.floor) !== usualFloor(r.number)) setAsk(true); else send() }}>
      <label className="block">{t('admin.rooms.number')}
        <input className="field" required inputMode="numeric" pattern="[1-9][0-9]{0,3}" title={t('admin.rooms.number')} placeholder={t('ph.room')} value={r.number}
               onChange={(e) => { // a 5th digit is refused, never cut: a pasted 12054 must not become room 1205
                 const number = e.target.value.replace(/\D/g, '')
                 if (number.length <= 4) set({ number })
               }} /></label>
      <label className="block">{t('admin.rooms.floor')}
        <input className="field" type="number" required min={0} max={99} step={1} placeholder={t('ph.number', { n: 1 })} value={r.floor} onChange={(e) => set({ floor: e.target.value })} /></label>
      <label className="block">{t('admin.rooms.type')}
        <select className="field" required value={r.room_type} onChange={(e) => set({ room_type: e.target.value })}>
          <option value="" disabled>{t('admin.rooms.selectType')}</option>
          {TYPES.map((x) => <option key={x} value={x}>{t(`hotel.${x}`)}</option>)}
        </select></label>
      {!room && <p className="text-stone-700">{t('admin.rooms.note')}</p>}
      <Alert text={err} />
      {ask && (
        <div role="alert" className="space-y-2 rounded-xl border-l-4 border-amber-600 bg-amber-50 p-3 font-semibold text-amber-950">
          <p>{t('admin.rooms.mismatch', { number: r.number, usual: usualFloor(r.number), floor: Number(r.floor) })}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setAsk(false)}>{t('admin.rooms.change')}</button>
            <button type="button" className="btn btn-primary btn-sm" aria-disabled={busy} onClick={send}>{t('admin.rooms.saveAnyway')}</button>
          </div>
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {!ask && <button className="btn btn-primary" aria-disabled={busy}>{t(room ? 'admin.rooms.update' : 'admin.rooms.add')}</button>}
        <button type="button" className="btn btn-ghost" onClick={cancel}>{t('admin.cancel')}</button>
      </div>
    </form>
  )
}

/** Why the room cannot be turned off or deleted now, in words; '' = it can. The server checks it again. */
function useBlocked() {
  const { t } = useTranslation()
  return (r: Room) => r.guest ? t('errors.GUEST_IN_ROOM') : r.booked ? t('admin.rooms.booked', { count: r.booked }) : r.expected ? t('errors.GUEST_EXPECTED') : ''
}

export default function RoomsPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Room[]>('/admin/rooms')
  const a = useAction()
  const [open, setOpen] = useState<Open | null>(null)
  const [q, setQ] = useState('')
  const [floor, setFloor] = useState('')
  const [type, setType] = useState('')
  const [status, setStatus] = useState('')
  const blocked = useBlocked()

  const floorName = (f: number) => f === 0 ? t('admin.rooms.ground') : t('rooms.floor', { floor: f })
  const show = (o: Open) => { a.clear(); setOpen(o) }
  const close = () => { setOpen(null); a.clear() }
  const run = async (send: () => Promise<unknown>, done: string) => {
    if (await a.run(async () => { await send(); return done })) setOpen(null)
    load() // also after a refusal: the popup then says why
  }
  const turn = (r: Room, on: boolean) => run(() => api(`/admin/rooms/${r.id}/switch`, { on }), t(on ? 'admin.rooms.turnedOn' : 'admin.rooms.turnedOff', { number: r.number }))

  const all = data ?? [] // the server sorts: floor, then the number as a number
  const filtered = !!(q.trim() || floor || type || status)
  const shown = all.filter((r) => r.number.includes(q.trim()) && (!floor || r.floor === Number(floor)) && (!type || r.room_type === type) && (!status || statusOf(r) === status))
  const picked = open && open.kind !== 'add' ? all.find((r) => r.id === open.room.id) ?? open.room : null // the newest facts
  const why = picked ? blocked(picked) : ''

  const card = (r: Room) => {
    const s = stage(r)
    const closed = !r.turned_off && r.condition.startsWith('out_of')
    const word = t(`condition.${r.condition}`)
    return (
      <li key={r.id} className="card flex flex-col gap-2" data-room={r.number}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-lg font-bold">{t('room', { number: r.number })}</p>
          <span className={`rounded-full px-2.5 py-0.5 text-sm font-semibold text-white ${r.turned_off ? 'bg-slate-900' : STAGE_BG[s]}`}>
            <span aria-hidden>{r.turned_off ? '⏻' : STAGE_ICON[s]}</span> {t(r.turned_off ? 'admin.rooms.off' : statusKey(r))}</span>
        </div>
        <p>{t(`hotel.${r.room_type}`, { defaultValue: r.room_type })} · {t(`occupancy.${r.occupancy}`)}</p>
        {closed && (
          <p className="text-sm font-semibold text-stone-800">
            {r.problem ? t('admin.rooms.problem', { status: word, problem: t(`repairs.items.${r.problem}`), since: r.since }) + (r.waiting ? t('admin.rooms.waiting') : '') : t('admin.rooms.noReason', { status: word })}
            {r.more > 0 && ` ${t('admin.rooms.more', { n: r.more })}`}
          </p>
        )}
        <div className="mt-auto flex flex-wrap gap-2">
          <button className="btn btn-ghost btn-sm" aria-label={t('admin.rooms.edit', { number: r.number })} onClick={() => show({ kind: 'edit', room: r })}>{t('admin.rooms.editButton')}</button>
          {r.turned_off
            ? <button className="btn btn-go btn-sm" aria-disabled={a.busy} aria-label={t('admin.rooms.turnOnRoom', { number: r.number })} onClick={() => turn(r, true)}>{t('admin.rooms.turnOn')}</button>
            : <button className="btn btn-ghost btn-sm" aria-label={t('admin.rooms.turnOffRoom', { number: r.number })} onClick={() => show({ kind: 'off', room: r })}>{t('admin.rooms.turnOff')}</button>}
          <button className="btn btn-stop btn-sm" aria-label={t('admin.rooms.deleteRoom', { number: r.number })} onClick={() => show({ kind: 'delete', room: r })}>{t('admin.rooms.delete')}</button>
        </div>
      </li>
    )
  }
  const pick = (label: string, value: string, set: (v: string) => void, every: string, options: [string, string][]) => (
    <label className="block font-semibold">{label}
      <select className="field font-normal" value={value} onChange={(e) => set(e.target.value)}>
        <option value="">{every}</option>
        {options.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select></label>
  )

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="heading text-2xl font-extrabold">{data ? t('admin.rooms.count', { count: all.length }) : t('admin.rooms.title')}</h2>
        <button className="btn btn-primary" onClick={() => show({ kind: 'add' })}><span aria-hidden>+</span> {t('admin.rooms.add')}</button>
      </div>
      <Alert text={error} />
      <Toast msg={a.msg} err={open ? '' : a.err} onClose={a.clear} />
      <div className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="block font-semibold">{t('admin.rooms.search')}
          <input type="search" inputMode="numeric" className="field font-normal" placeholder={t('ph.searchDesk')} value={q} onChange={(e) => setQ(e.target.value)} /></label>
        {pick(t('admin.rooms.floorFilter'), floor, setFloor, t('admin.rooms.allFloors'), [...new Set(all.map((r) => r.floor))].map((f) => [String(f), floorName(f)]))}
        {pick(t('admin.rooms.type'), type, setType, t('admin.rooms.allTypes'), TYPES.map((x) => [x, t(`hotel.${x}`)]))}
        {pick(t('admin.rooms.status'), status, setStatus, t('admin.rooms.allStatuses'), STATUSES.map((s) => [s, t(s === 'off' ? 'admin.rooms.off' : `stage.${s}`)]))}
      </div>
      {!data && !error && <Skeleton n={6} />}
      {data && filtered && (
        <div className="flex flex-wrap items-center gap-3">
          <p aria-live="polite" className="font-semibold">{shown.length ? t('admin.rooms.shown', { n: shown.length, count: all.length }) : t('admin.rooms.none')}</p>
          <button className="btn btn-ghost btn-sm" onClick={() => { setQ(''); setFloor(''); setType(''); setStatus('') }}>{t('admin.rooms.clear')}</button>
        </div>
      )}
      {[...new Set(shown.map((r) => r.floor))].map((f) => (
        <section key={f} className="space-y-2">
          <h3 className="heading text-lg font-bold">{floorName(f)} <span className="text-sm font-semibold text-stone-700">{t('rooms.floorCount', { count: shown.filter((r) => r.floor === f).length })}</span></h3>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{shown.filter((r) => r.floor === f).map(card)}</ul>
        </section>
      ))}

      {open && (open.kind === 'add' || open.kind === 'edit') && (
        <Popup key={open.kind} title={picked ? t('admin.rooms.edit', { number: picked.number }) : t('admin.rooms.addTitle')} onClose={close}>
          <RoomForm room={open.kind === 'edit' ? open.room : undefined} busy={a.busy} err={a.err} cancel={close} clear={a.clear}
                    save={(r) => run(() => api(open.kind === 'edit' ? `/admin/rooms/${open.room.id}` : '/admin/rooms', r), t(open.kind === 'edit' ? 'admin.rooms.updated' : 'admin.rooms.added', { number: r.number }))} />
        </Popup>
      )}
      {picked && open?.kind === 'off' && (
        <Popup key="off" alert title={t('admin.rooms.turnOffRoom', { number: picked.number })} onClose={close}>
          <p>{why || t('admin.rooms.turnOffText')}</p>
          {!why && <Alert text={a.err} />}
          <div className="flex flex-wrap gap-2">
            {!why && <button className="btn btn-primary" aria-disabled={a.busy} onClick={() => turn(picked, false)}>{t('admin.rooms.turnOff')}</button>}
            <button className="btn btn-ghost" onClick={close}>{t('admin.cancel')}</button>
          </div>
        </Popup>
      )}
      {picked && open?.kind === 'delete' && (
        <Popup key="delete" alert title={t('admin.rooms.deleteRoom', { number: picked.number })} onClose={close}>
          <p>{picked.history ? t('errors.ROOM_HAS_HISTORY') : why || t('admin.rooms.deleteText')}</p>
          {!why && !picked.history && <Alert text={a.err} />}
          <div className="flex flex-wrap gap-2">
            {picked.history
              ? !picked.turned_off && <button className="btn btn-primary" onClick={() => show({ kind: 'off', room: picked })}>{t('admin.rooms.turnOff')}</button>
              : !why && <button className="btn btn-stop" aria-disabled={a.busy} onClick={() => run(() => api(`/admin/rooms/${picked.id}`, undefined, 'DELETE'), t('admin.rooms.deleted', { number: picked.number }))}>{t('admin.rooms.deleteRoom', { number: picked.number })}</button>}
            <button className="btn btn-ghost" onClick={close}>{t('admin.cancel')}</button>
          </div>
        </Popup>
      )}
    </section>
  )
}
