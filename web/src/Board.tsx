import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { clock } from './dates'
import { api } from './api'
import { Avatar, Bar, type Worker } from './Overview'
import { Alert, Done, Flags, initials, Skeleton, stage, STAGE_BG, STAGE_ICON, STAGES, statusKey, useAction, useLoad, type Out, type RoomFlags } from './ui'

type Room = RoomFlags & Out & { needs_cleaner: boolean; id: string; number: string; floor: number; occupancy: string; task_id: string | null; task_status: string | null; staff_id: string | null; cleaner: string | null }

const hasTask = (r: Room) => !!r.task_id && r.task_status !== 'ready' // an open one; without it the server makes one

/** Rooms and people for both boards, the picked rooms, and the one action: give the picked rooms to a person. */
function useGive() {
  const { t } = useTranslation()
  const rooms = useLoad<{ rooms: Room[] }>('/rooms')
  const team = useLoad<Worker[]>('/staff/workload')
  const act = useAction()
  const [picked, setPicked] = useState<string[]>([])
  const list = rooms.data?.rooms ?? []
  // Same rule as the server (it checks again): nobody started the room, and it is not blocked or on hold.
  const movable = (r: Room) => (r.needs_cleaner || (!!r.task_id && (r.task_status === 'assigned' || r.task_status === 'pending')))
    && !r.dnd && !r.refused_service && !r.green && !r.condition.startsWith('out_of')
  const chosen = list.filter((r) => picked.includes(r.id) && movable(r)) // a room started meanwhile drops out by itself
  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))
  const give = (staff_id: string, which = chosen) => {
    const person = team.data?.find((p) => p.id === staff_id)
    if (!person || !which.length || act.busy) return
    void act.run(async () => {
      await api('/tasks/assign', { task_ids: which.filter(hasTask).map((r) => r.task_id), room_ids: which.filter((r) => !hasTask(r)).map((r) => r.id), staff_id })
      setPicked([])
      rooms.load(); team.load()
      return t('board.given', { count: which.length, name: person.name })
    })
  }
  return { list, team: team.data, loading: !rooms.data, error: rooms.error || team.error, movable, chosen, setPicked, toggle, give, ...act }
}

const tab = 'min-h-12 cursor-pointer border-b-4 px-3 font-semibold aria-pressed:border-brand-600 aria-pressed:text-brand-800 border-transparent text-slate-600 hover:text-slate-900'
const bySearch = (q: string) => (r: Room) => !q.trim() || `${r.number} ${r.cleaner ?? ''}`.toLowerCase().includes(q.trim().toLowerCase())

function Filters({ list, floor, setFloor, q, setQ }: { list: Room[]; floor: number | null; setFloor: (f: number | null) => void; q: string; setQ: (q: string) => void }) {
  const { t } = useTranslation()
  const floors = [...new Set(list.map((r) => r.floor))].sort((a, b) => a - b)
  return (
    <div className="card flex flex-col gap-3 p-4 lg:flex-row lg:items-center">
      <input type="search" className="field lg:max-w-xs" aria-label={t('board.search')} placeholder={t('ph.searchBoard')} value={q} onChange={(e) => setQ(e.target.value)} />
      <div role="group" aria-label={t('board.floorTabs')} className="flex flex-wrap gap-1">
        <button className={tab} aria-pressed={floor === null} onClick={() => setFloor(null)}>{t('board.allFloors')} <span className="text-sm">{list.length}</span></button>
        {floors.map((f) => <button key={f} className={tab} aria-pressed={floor === f} onClick={() => setFloor(f)}>{t('rooms.floor', { floor: f })} <span className="text-sm">{list.filter((r) => r.floor === f).length}</span></button>)}
      </div>
    </div>
  )
}

/** The supervisor's first page: every room as a coloured tile, floor by floor. "Assign staff" turns the tiles into pick buttons. */
export function RoomMap({ onAssign }: { onAssign: () => void }) {
  const { t } = useTranslation()
  const g = useGive()
  const [floor, setFloor] = useState<number | null>(null)
  const [q, setQ] = useState('')
  const [picking, setPicking] = useState(false)
  const [who, setWho] = useState('')
  if (g.loading) return g.error ? <Alert text={g.error} /> : <Skeleton n={4} />

  const shown = g.list.filter((r) => floor === null || r.floor === floor).filter(bySearch(q))
  const stop = () => { setPicking(false); g.setPicked([]); setWho('') }
  const tile = (r: Room) => {
    const s = stage(r)
    const on = g.chosen.some((c) => c.id === r.id)
    const body = (
      <>
        <span className="flex items-start justify-between text-base" aria-hidden><span>{STAGE_ICON[s]}</span>
          {r.cleaner && <span className="grid size-7 place-items-center rounded-full bg-white text-xs font-bold text-slate-800">{initials(r.cleaner)}</span>}</span>
        <span className="block font-display text-2xl leading-none font-extrabold">{r.number}</span>
        <span className="block text-xs leading-tight font-semibold">{t(statusKey(r))}</span>
        {s === 'out' && r.cleaning && <span className="block text-xs leading-tight">{t(`condition.${r.cleaning}`)}</span>}
        {r.needs_cleaner ? <span className="block text-xs leading-tight">{t('board.noCleaner')}</span> : r.cleaner && <span className="sr-only">{t('board.cleaner', { name: r.cleaner })}</span>}
      </>
    )
    const cls = `flex h-full min-h-28 w-full flex-col justify-between rounded-xl p-2.5 text-left text-white ${STAGE_BG[s]}`
    return (
      <li key={r.id} data-tile={r.number} title={[t(`occupancy.${r.occupancy}`), r.cleaner].filter(Boolean).join(' · ')}>
        {!picking ? <div className={cls}>{body}</div>
          : g.movable(r) ? <button className={`${cls} cursor-pointer ${on ? 'ring-4 ring-slate-900 ring-offset-2' : ''}`} aria-pressed={on} onClick={() => g.toggle(r.id)}>{body}</button>
            : <div className="flex h-full min-h-28 w-full flex-col justify-between rounded-xl bg-slate-200 p-2.5 text-slate-700">{body}</div>}
      </li>
    )
  }

  return (
    <div className={`space-y-5 ${picking ? 'pb-40' : ''}`}>
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="heading text-2xl font-extrabold">{t('board.title')}</h2>
        <span className="rounded-full bg-slate-200 px-3 py-1 text-sm font-semibold text-slate-800">{t('board.total', { count: g.list.length })}</span>
        <span className="ml-auto flex flex-wrap gap-2">
          <button className="btn btn-ghost" onClick={onAssign}>{t('board.openAssign')}</button>
          {!picking && <button className="btn btn-primary" onClick={() => setPicking(true)}>{t('board.pickMode')}</button>}
        </span>
      </div>
      {g.error && <Alert text={g.error} />}{!picking && g.err && <Alert text={g.err} />}<Done text={g.msg} />
      <ul aria-label={t('board.legend')} className="flex flex-wrap gap-2">
        {STAGES.map((s) => <li key={s} className="flex items-center gap-2 rounded-full bg-white px-3 py-1.5 text-sm ring-1 ring-slate-200"><span className={`size-3 rounded-full ${STAGE_BG[s]}`} aria-hidden /><span aria-hidden>{STAGE_ICON[s]}</span>{t(`stage.${s}`)} <b>{g.list.filter((r) => stage(r) === s).length}</b></li>)}
      </ul>
      <Filters list={g.list} floor={floor} setFloor={setFloor} q={q} setQ={setQ} />
      {picking && <p className="font-semibold text-slate-700">{t('board.onlyThese')}</p>}

      <div className="grid items-start gap-5 xl:grid-cols-[1fr_18rem]">
        <div className="space-y-6">
          {!shown.length && <p className="card">{t('board.none')}</p>}
          {[...new Set(shown.map((r) => r.floor))].sort((a, b) => a - b).map((f) => {
            const on = shown.filter((r) => r.floor === f)
            return (
              <section key={f}>
                <h3 className="heading mb-2 text-lg font-bold">{t('rooms.floor', { floor: f })} <span className="text-sm font-semibold text-slate-600">{t('board.total', { count: on.length })}</span></h3>
                <ul className="grid grid-cols-3 gap-2 sm:grid-cols-[repeat(auto-fill,minmax(7rem,1fr))]">{on.map(tile)}</ul>
              </section>
            )
          })}
        </div>
        <details open className="card p-4 xl:sticky xl:top-20">
          <summary className="heading min-h-12 cursor-pointer content-center font-bold">{t('board.team')} <span className="ml-1 rounded-full bg-slate-200 px-2 text-sm">{g.team?.length ?? 0}</span></summary>
          {g.team?.length === 0 && <p className="text-slate-600">{t('dash.nobody')}</p>}
          <ul className="space-y-3 pt-2">
            {g.team?.map((p) => (
              <li key={p.id} className="flex items-center gap-3"><Avatar name={p.name} />
                <span className="min-w-0 flex-1 space-y-1"><b className="block truncate text-slate-900">{p.name}</b><span className="block text-sm text-slate-600">{t('dash.rooms', { n: p.rooms, count: p.max_rooms })}</span><Bar part={p.rooms} all={p.max_rooms} /></span></li>
            ))}
          </ul>
        </details>
      </div>

      {picking && (
        <div role="group" aria-label={t('board.pickMode')} className="sticky bottom-3 z-10 flex flex-wrap items-center gap-2 rounded-2xl bg-white p-3 shadow-xl ring-1 ring-slate-300">
          {g.err && <div className="w-full"><Alert text={g.err} /></div>}
          <button className="btn btn-ghost" onClick={stop}>{t('board.cancel')}</button>
          <b role="status" className="px-1">{t('board.selected', { count: g.chosen.length })}</b>
          <button className="btn btn-ghost" onClick={() => g.setPicked(shown.filter(g.movable).map((r) => r.id))}>{t('board.selectAll')}</button>
          <button className="btn btn-ghost" onClick={() => g.setPicked([])}>{t('board.clear')}</button>
          <select className="field w-auto min-w-40 flex-1" aria-label={t('board.who')} value={who} onChange={(e) => setWho(e.target.value)}>
            <option value="">{t('select')}</option>
            {g.team?.map((p) => <option key={p.id} value={p.id}>{p.name} · {t('dash.rooms', { n: p.rooms, count: p.max_rooms })}</option>)}
          </select>
          <button className="btn btn-primary" disabled={!who || !g.chosen.length || g.busy} onClick={() => g.give(who)}>{t('board.give')}</button>
        </div>
      )}
    </div>
  )
}

const EDGE: Record<string, string> = { due_out: 'border-l-amber-600', arrival_today: 'border-l-rose-700', occupied: 'border-l-emerald-700', vacant: 'border-l-slate-500' }

/** Three columns: rooms not started, the give button, and the people at work. Tap or keyboard; a mouse can also drag. */
export function AssignBoard() {
  const { t } = useTranslation()
  const g = useGive()
  const [floor, setFloor] = useState<number | null>(null)
  const [q, setQ] = useState('')
  const [who, setWho] = useState('')
  const [over, setOver] = useState('')
  if (g.loading) return g.error ? <Alert text={g.error} /> : <Skeleton n={4} />

  const open = g.list.filter((r) => r.needs_cleaner || g.movable(r)) // a guest's "do not disturb" room is listed too, but nobody can get it yet
  const shown = open.filter((r) => floor === null || r.floor === floor).filter(bySearch(q)).sort((a, b) => Number(!!a.staff_id) - Number(!!b.staff_id)) // no cleaner first
  const person = g.team?.find((p) => p.id === who)
  const drop = (staff: string, id: string) => {
    setOver('')
    const r = open.find((x) => x.id === id)
    if (r) g.give(staff, g.chosen.includes(r) ? g.chosen : [r]) // dragging one of the picked rooms takes them all
  }

  return (
    <div className="space-y-5">
      <h2 className="heading text-2xl font-extrabold">{t('assign.title')}</h2>
      {g.error && <Alert text={g.error} />}
      <Filters list={open} floor={floor} setFloor={setFloor} q={q} setQ={setQ} />
      <div className="grid items-start gap-5 lg:grid-cols-3">
        <section className="card p-4">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <h3 className="heading text-lg font-bold">{t('assign.rooms')} <span className="rounded-full bg-amber-100 px-2 text-sm text-amber-900">{shown.length}</span></h3>
            {shown.length > 0 && <button className="btn btn-ghost btn-sm ml-auto" onClick={() => g.setPicked(shown.filter(g.movable).map((r) => r.id))}>{t('board.selectAll')}</button>}
          </div>
          {!shown.length && <p className="text-slate-600">{t(open.length ? 'board.none' : 'assign.noRooms')}</p>}
          <ul className="space-y-2">
            {shown.map((r) => {
              const on = g.chosen.includes(r)
              return (
                <li key={r.id}>
                  <button draggable={g.movable(r)} disabled={!g.movable(r)} onDragStart={(e) => e.dataTransfer.setData('text/plain', r.id)} aria-pressed={on} onClick={() => g.toggle(r.id)}
                    className={`w-full cursor-pointer space-y-1 rounded-xl border border-l-8 p-3 text-left ${EDGE[r.occupancy] ?? ''} ${on ? 'border-y-brand-600 border-r-brand-600 bg-brand-50 ring-2 ring-brand-600' : 'border-y-slate-200 border-r-slate-200 bg-white hover:bg-slate-50'}`}>
                    <span className="flex flex-wrap items-center gap-2"><b className="text-lg text-slate-900">{t('room', { number: r.number })}</b><span className="text-sm text-slate-600">{t('rooms.floor', { floor: r.floor })}</span>
                      <span className="ml-auto rounded-full bg-slate-100 px-2 py-0.5 text-sm font-semibold text-slate-800">{t(`occupancy.${r.occupancy}`)}</span></span>
                    <span className="block text-sm text-slate-700">{r.cleaner ? t('board.cleaner', { name: r.cleaner }) : t('board.noCleaner')}</span>
                    <Flags room={r} />
                  </button>
                </li>
              )
            })}
          </ul>
        </section>

        <section className="card space-y-4 p-4 max-lg:order-last max-lg:sticky max-lg:bottom-3 max-lg:z-10 max-lg:shadow-xl lg:sticky lg:top-20">
          <h3 className="heading text-lg font-bold">{t('assign.work')}</h3>
          <div className="rounded-xl bg-slate-50 p-4 max-lg:hidden">
            <h4 className="mb-2 font-bold">{t('assign.how')}</h4>
            <ol className="space-y-2">{['step1', 'step2', 'step3'].map((s, i) => <li key={s} className="flex gap-3"><span className="grid size-7 shrink-0 place-items-center rounded-full bg-brand-600 text-sm font-bold text-white" aria-hidden>{i + 1}</span>{t(`assign.${s}`)}</li>)}</ol>
            <p className="mt-3 text-sm text-slate-600">{t('assign.drag')}</p>
          </div>
          <p role="status" className="font-semibold">{t('board.selected', { count: g.chosen.length })} <span aria-hidden>→</span> {person?.name ?? t('assign.nobodyPicked')}</p>
          {g.err && <Alert text={g.err} />}<Done text={g.msg} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-primary flex-1" disabled={!person || !g.chosen.length || g.busy} onClick={() => g.give(who)}>{t('board.give')}</button>
            <button className="btn btn-ghost" onClick={() => { g.setPicked([]); setWho('') }}>{t('board.clear')}</button>
          </div>
        </section>

        <section className="card p-4">
          <h3 className="heading mb-3 text-lg font-bold">{t('assign.staff')} <span className="rounded-full bg-emerald-100 px-2 text-sm text-emerald-900">{g.team?.length ?? 0}</span></h3>
          {g.team?.length === 0 && <p className="text-slate-600">{t('dash.nobody')}</p>}
          <ul className="space-y-2">
            {g.team?.map((p) => {
              const full = p.rooms >= p.max_rooms
              return (
                <li key={p.id}>
                  <button aria-pressed={who === p.id} onClick={() => setWho(who === p.id ? '' : p.id)}
                    onDragOver={(e) => { e.preventDefault(); setOver(p.id) }} onDragLeave={() => setOver('')} onDrop={(e) => { e.preventDefault(); drop(p.id, e.dataTransfer.getData('text/plain')) }}
                    className={`flex w-full cursor-pointer items-center gap-3 rounded-xl border p-3 text-left ${over === p.id ? 'border-dashed border-brand-600 bg-brand-50' : who === p.id ? 'border-brand-600 bg-brand-50 ring-2 ring-brand-600' : 'border-slate-200 bg-white hover:bg-slate-50'}`}>
                    <Avatar name={p.name} />
                    <span className="min-w-0 flex-1 space-y-1">
                      <span className="flex flex-wrap items-center justify-between gap-x-2"><b className="text-slate-900">{p.name}</b><span className="text-sm font-semibold text-slate-700">{t('dash.rooms', { n: p.rooms, count: p.max_rooms })}</span></span>
                      <span className="flex flex-wrap items-center justify-between gap-x-2 text-sm text-slate-600"><span>{t('assign.shift', { from: clock(p.starts), to: clock(p.ends) })}</span>
                        <span className="flex items-center gap-1.5"><span className={`size-2.5 rounded-full ${full ? 'bg-rose-700' : 'bg-emerald-600'}`} aria-hidden />{t(full ? 'assign.full' : 'assign.free')}</span></span>
                      <Bar part={p.rooms} all={p.max_rooms} className={full ? 'bg-rose-700' : undefined} />
                      {over === p.id && <span className="block text-sm font-semibold text-brand-800">{t('assign.drop')}</span>}
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </section>
      </div>
    </div>
  )
}
