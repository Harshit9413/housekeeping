import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, DAMAGE_ITEMS, Done, Empty, Hero, OutNote, Photo, Skeleton, stage, Stats, TINT, useAction, useLoad, type Out } from './ui'

type Req = { id: string; number: string; item: string; qty: number; cleaner: string | null; minutes: number; late: boolean; assigned?: boolean }
export type Repair = {
  id: string; room_id: string; number: string; item: string; blocks_room: boolean; details: string | null; redo: boolean; reported_at: string
  status: 'new' | 'assigned' | 'fixing'; staff_id: string | null; assigned_to: string | null; reported_by: string | null // null = the guest
}

type Rooms = { rooms: (Out & { id: string; number: string; task_status: string | null })[] }

/** Open guest requests (from the room QR code). `mine`: the cleaner's own; otherwise every one in the hotel.
 *  The front desk gets no cleaner names from the API, only `assigned`. `page`: the full page, with banner and numbers. */
export function GuestRequests({ mine = false, page = false }: { mine?: boolean; page?: boolean }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Req[]>(mine ? '/guest-requests/mine' : '/guest-requests')
  const act = useAction()
  if (mine && !data?.length && !act.msg) return null // a cleaner with nothing to bring sees nothing
  return (
    <section className="space-y-3" aria-labelledby="gr-title">
      {page ? <>
        <Hero id="gr-title" title={t('guestRequests.title')} text={t('guestRequests.hint')} scene="bell" tint="from-brand-950 to-sky-900" />
        <Stats cards={[
          { key: 'gr-open', icon: 'requests', label: t('guestRequests.statOpen'), n: data?.length, tint: TINT.info },
          { key: 'gr-late', icon: 'clock', label: t('guestRequests.statLate'), n: data?.filter((r) => r.late).length, tint: TINT.bad },
          { key: 'gr-nobody', icon: 'assign', label: t('guestRequests.statNobody'), n: data?.filter((r) => !r.assigned).length, tint: TINT.warn },
          { key: 'gr-given', icon: 'inspect', label: t('guestRequests.statGiven'), n: data?.filter((r) => r.assigned).length, tint: TINT.good },
        ]} />
      </> : <h2 id="gr-title" className="heading text-2xl font-extrabold">{t('guestRequests.title')}</h2>}
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={1} />}
      {data?.length === 0 && (page ? <Empty scene="room" title={t('guestRequests.none')} text={t('guestRequests.noneText')} /> : <p>{t('guestRequests.none')}</p>)}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((r) => {
          const item = `${t(`guest.items.${r.item}`)} × ${r.qty}`
          return (
            <li key={r.id} className={`card space-y-2 ${r.late ? 'border-2 border-red-600 bg-red-50' : ''}`}>
              <p className="text-lg font-bold">{t('room', { number: r.number })} · {item}</p>
              <p className={r.late ? 'font-bold text-red-800' : 'text-stone-700'}>
                {r.late && `⚠ ${t('guestRequests.late')} · `}{t('guestRequests.minutes', { count: r.minutes })}
              </p>
              {r.assigned !== undefined && (
                <p className={r.assigned ? 'text-stone-700' : 'font-bold text-red-800'}>
                  {r.cleaner ? t('guestRequests.who', { name: r.cleaner }) : t(r.assigned ? 'guestRequests.assigned' : 'guestRequests.nobody')}
                </p>
              )}
              <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('guestRequests.doneLabel', { number: r.number, item })}
                      onClick={() => act.run(async () => { await api(`/guest-requests/${r.id}/done`, {}); load(); return t('guestRequests.closed', { number: r.number }) })}>
                {t('guestRequests.done')}
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** The word and colour for how far a repair is. */
export function RepairFacts({ r }: { r: Repair }) {
  const { t } = useTranslation()
  return (
    <>
      <p className="text-lg font-bold">{t('room', { number: r.number })} · {t(`repairs.items.${r.item}`)}</p>
      {r.details && <p className="rounded-lg bg-stone-100 px-3 py-2 wrap-anywhere whitespace-pre-wrap"><span className="font-semibold">{t('repairs.details')}</span> {r.details}</p>}
      {r.blocks_room && <p className="font-bold text-red-800">⚠ {t('repairs.blocks')}</p>}
      {r.redo && <p className="font-bold text-red-800">↩ {t('repairs.redo')}</p>}
      <p className="text-stone-700">
        {t('repairs.reported', { name: r.reported_by ?? t('repairs.guest'), when: new Date(r.reported_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) })}
      </p>
    </>
  )
}

/** Open repairs (staff damage reports and the guest's "Something is broken"). Supervisor and manager check the fixed
 *  ones. `manage` (manager): give each one to a maintenance person, or press Repair done, which closes every open repair of that room. */
export function OpenRepairs({ manage = false, onChange }: { manage?: boolean; onChange?: () => void }) {
  const { t } = useTranslation()
  const { data, error, load: again } = useLoad<Repair[]>('/repairs')
  const rooms = useLoad<Rooms>('/rooms') // the same list and rule as the dashboard, so both show the same number
  const load = () => { again(); rooms.load(); onChange?.() }
  const act = useAction()
  const [toCheck, setToCheck] = useState<number>()
  return (
    <div className="space-y-5">
      <Hero id="rep-title" title={t('repairs.title')} text={t('repairs.hint')} scene="tools" tint="from-slate-950 to-blue-900" />
      <Stats cards={[
        { key: 'rep-new', icon: 'alert', label: t('repairs.statNew'), n: data?.filter((r) => r.status === 'new').length, tint: TINT.bad },
        { key: 'rep-given', icon: 'repairs', label: t('repairs.statGiven'), n: data?.filter((r) => r.status !== 'new').length, tint: TINT.info },
        { key: 'rep-blocked', icon: 'rooms', label: t('repairs.statBlocked'), n: rooms.data?.rooms.filter((r) => stage(r) === 'out').length, tint: TINT.warn },
        { key: 'rep-check', icon: 'inspect', label: t('repairs.statCheck'), n: toCheck, tint: TINT.good },
      ]} />
      <ReportProblem rooms={rooms} onSent={load} />
      <ToCheck onSentBack={load} onCount={setToCheck} />
      <section className="space-y-3" aria-labelledby="rep-title">
        <Alert text={error || act.err} />
        <Done text={act.msg} />
        {!data && !error && <Skeleton n={1} />}
        {data?.length === 0 && <Empty scene="room" title={t('repairs.none')} text={t('repairs.noneText')} />}
        <ul className="grid gap-3 lg:grid-cols-2">
          {data?.map((r, i) => (
            <li key={r.id} className="card space-y-2">
              <RepairFacts r={r} />
              {r.blocks_room && rooms.data?.rooms.filter((x) => x.id === r.room_id).map((x) => <OutNote key={x.id} room={x} />)}
              <p className={r.status === 'new' ? 'font-bold text-red-800' : 'font-semibold text-brand-800'}>
                {t(`repairs.status.${r.status}`, { name: r.assigned_to })}
              </p>
              {manage && <Assign r={r} act={act} load={load} />}
              {manage && data.findIndex((x) => x.room_id === r.room_id) === i && ( // one button per room: it closes them all
                <button className="btn btn-ghost btn-sm" aria-disabled={act.busy} aria-label={t('repairs.doneLabel', { number: r.number })}
                        onClick={() => act.run(async () => { await api(`/rooms/${r.room_id}/repair-done`, {}); load(); return t('repairs.closed', { number: r.number }) })}>
                  {t('repairs.done')}
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}

/** Manager and supervisor: report damage in any room, without walking to a cleaner's phone. */
function ReportProblem({ rooms: { data, error }, onSent }: { rooms: { data: Rooms | null; error: string }; onSent: () => void }) {
  const { t } = useTranslation()
  const act = useAction()
  return (
    <form className="card grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_auto_auto]" aria-labelledby="rp-title" onSubmit={(e) => {
      e.preventDefault()
      const form = e.currentTarget
      const f = new FormData(form)
      const room = f.get('room') as string
      const item = f.get('item') as string
      act.run(async () => {
        await api(`/rooms/${room}/damage`, { item, blocks_room: f.has('blocks') })
        form.reset()
        onSent()
        return t('damage.sent', { number: data?.rooms.find((r) => r.id === room)?.number, item: t(`repairs.items.${item}`) })
      })
    }}>
      <h2 id="rp-title" className="col-span-full text-lg font-bold">{t('repairs.report')}</h2>
      <label className="block">{t('repairs.reportRoom')}
        <select name="room" className="field" required defaultValue="">
          <option value="" disabled>{t('repairs.reportPickRoom')}</option>
          {data?.rooms.map((r) => <option key={r.id} value={r.id}>{t('room', { number: r.number })}</option>)}
        </select></label>
      <label className="block">{t('repairs.reportWhat')}
        <select name="item" className="field" required defaultValue="">
          <option value="" disabled>{t('repairs.reportPickWhat')}</option>
          {DAMAGE_ITEMS.map((i) => <option key={i} value={i}>{t(`repairs.items.${i}`)}</option>)}
        </select></label>
      <label className="flex min-h-12 items-center gap-3"><input type="checkbox" name="blocks" className="h-6 w-6 accent-emerald-600" />{t('damage.blocks')}</label>
      <button className="btn btn-primary" aria-disabled={act.busy}>{t('repairs.reportSend')}</button>
      <div className="col-span-full empty:hidden"><Alert text={error || act.err} /><Done text={act.msg} /></div>
    </form>
  )
}

/** Pick a maintenance person and press Assign. Starts on the one who has it now, or the one with the fewest open jobs. */
function Assign({ r, act, load }: { r: Repair; act: ReturnType<typeof useAction>; load: () => void }) {
  const { t } = useTranslation()
  const { data: people, load: reload } = useLoad<{ id: string; name: string; jobs: number }[]>('/repairs/people')
  const [picked, setPicked] = useState('')
  if (!people) return null
  if (!people.length) return <p className="text-stone-700">{t('repairs.nobody')}</p>
  const who = picked || r.staff_id || people.reduce((a, b) => (b.jobs < a.jobs ? b : a)).id
  const label = { number: r.number, item: t(`repairs.items.${r.item}`) }
  return (
    <div className="flex flex-wrap gap-2">
      <select className="field min-w-0 flex-1" aria-label={t('repairs.pick', label)} value={who} onChange={(e) => setPicked(e.target.value)}>
        {people.map((p) => <option key={p.id} value={p.id}>{t('repairs.person', { name: p.name, count: p.jobs })}</option>)}
      </select>
      {who !== r.staff_id && (
        <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('repairs.assignLabel', label)}
                onClick={() => act.run(async () => {
                  await api(`/repairs/${r.id}/assign`, { staff_id: who })
                  setPicked('')
                  load()
                  reload()
                  return t('repairs.assigned', { number: r.number, name: people.find((p) => p.id === who)?.name })
                })}>
          {t('repairs.assign')}
        </button>
      )}
    </div>
  )
}

type Advice = { result: 'fixed' | 'not_fixed' | 'unsure' | null; summary?: string } // result null: the AI check failed
const ADVICE = { fixed: 'bg-emerald-50 text-emerald-900 ring-emerald-400', not_fixed: 'bg-red-50 text-red-900 ring-red-400', unsure: 'bg-amber-50 text-amber-900 ring-amber-400' }

/** What agent #6 says about the photo of the repair. Advice only: the person below presses the button. */
function RepairAdvice({ ai }: { ai: Advice | null }) {
  const { t } = useTranslation()
  if (!ai) return <p aria-live="polite" className="rounded-lg bg-stone-100 px-2 py-1 font-semibold text-stone-700">⏳ {t('ai.running')}</p>
  return (
    <div className={`rounded-lg px-2 py-1 ring-1 ${ADVICE[ai.result ?? 'unsure']}`}>
      <p className="text-sm">{t('ai.title')}</p>
      <p className="font-bold"><span aria-hidden>{ai.result === 'fixed' ? '✓' : '⚠'}</span> {t(`repairs.ai.${ai.result ?? 'error'}`)}</p>
      {ai.summary && <p>{ai.summary}</p>}
    </div>
  )
}

type Fixed = Repair & { fixed_by: string; minutes: number | null; photo_id: string | null; ai: Advice | null }

/** What maintenance says is fixed: who, how long it took, the photo with the AI summary, and the answer of the
 *  supervisor or manager (good work, or do it again). */
function ToCheck({ onSentBack, onCount }: { onSentBack: () => void; onCount: (n?: number) => void }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Fixed[]>('/repairs/fixed')
  const act = useAction()
  const count = data?.length
  useEffect(() => onCount(count), [count, onCount])
  const check = (r: Fixed, good: boolean) =>
    act.run(async () => {
      await api(`/repairs/${r.id}/check`, { good })
      load()
      if (!good) onSentBack()
      return t(good ? 'repairs.goodSaved' : 'repairs.badSaved', { number: r.number, name: r.fixed_by })
    })
  return (
    <section className="space-y-3" aria-labelledby="check-title">
      <h2 id="check-title" className="heading text-2xl font-extrabold">{t('repairs.check')}</h2>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {data?.length === 0 && <p className="card p-4 text-slate-700"><span aria-hidden>✓</span> {t('repairs.checkNone')}</p>}
      <ul className="grid gap-3 lg:grid-cols-2">
        {data?.map((r) => {
          const label = { number: r.number, item: t(`repairs.items.${r.item}`) }
          return (
            <li key={r.id} className="card space-y-2">
              <RepairFacts r={r} />
              <p className="font-semibold text-brand-800">
                {t('repairs.fixedBy', { name: r.fixed_by })}{r.minutes !== null && ` · ${t('repairs.took', { count: r.minutes })}`}
              </p>
              {r.photo_id ? <>
                <Photo path={`/photos/${r.photo_id}`} label={t('photos.open', { slot: t('repairs.photo'), number: r.number })}
                       alt={t('photos.photoOf', { slot: t('repairs.photo'), number: r.number })} className="h-40 w-full rounded-lg object-cover" />
                <RepairAdvice ai={r.ai} />
              </> : <p className="text-stone-700">{t('repairs.noPhoto')}</p>}
              <div className="flex flex-wrap gap-2">
                <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('repairs.goodLabel', label)} onClick={() => check(r, true)}>
                  <span aria-hidden>👍</span> {t('repairs.good')}
                </button>
                <button className="btn btn-ghost btn-sm" aria-disabled={act.busy} aria-label={t('repairs.badLabel', label)} onClick={() => check(r, false)}>
                  <span aria-hidden>↩</span> {t('repairs.bad')}
                </button>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

type Use = { id: string; number: string; item: string; qty: number; cleaning_type: string }

/** Minibar use the cleaners saw (front desk, manager). Departures first: that guest has left. Decided once. */
export function Minibar() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Use[]>('/minibar')
  const act = useAction()
  const decide = (u: Use, outcome: 'charged' | 'waived') =>
    act.run(async () => { await api(`/minibar/${u.id}`, { outcome }); load(); return t(`minibar.${outcome}Done`, { number: u.number }) })
  return (
    <section className="space-y-3" aria-labelledby="mb-title">
      <Hero id="mb-title" title={t('minibar.title')} text={t('minibar.hint')} scene="room" tint="from-indigo-950 to-violet-900" />
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={2} />}
      {data?.length === 0 && <Empty scene="room" title={t('minibar.none')} text={t('minibar.noneText')} />}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((u) => {
          const item = `${t(`minibar.items.${u.item}`)} × ${u.qty}`
          return (
            <li key={u.id} className="card space-y-2">
              <p className="text-lg font-bold">{t('room', { number: u.number })} · {item}</p>
              {u.cleaning_type === 'departure' && <p className="font-bold text-red-800">⚠ {t('minibar.left')}</p>}
              <div className="grid grid-cols-2 gap-2">
                <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('minibar.chargedLabel', { number: u.number, item })}
                        onClick={() => decide(u, 'charged')}>{t('minibar.charged')}</button>
                <button className="btn btn-ghost btn-sm" aria-disabled={act.busy} aria-label={t('minibar.waivedLabel', { number: u.number, item })}
                        onClick={() => decide(u, 'waived')}>{t('minibar.waived')}</button>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
