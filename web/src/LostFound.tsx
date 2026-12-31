import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, errorKey } from './api'
import { date, dateTime } from './dates'
import { Alert, Done, Empty, Hero, Photo, Popup, Skeleton, Stats, TINT, useAction, useLoad } from './ui'

export const CATEGORIES = ['electronics', 'jewellery', 'money', 'documents', 'clothing', 'keys', 'other']
/** A fold's button; its ▸ turns when open (decoration only, not read out). */
export const fold = 'btn btn-ghost btn-sm w-fit list-none [&::-webkit-details-marker]:hidden before:inline-block before:transition-transform before:content-["▸"/""] [details[open]>&]:before:rotate-90'
type Role = 'manager' | 'front_desk' | 'supervisor'
export type Item = {
  id: string; number: string | null; place: string | null; description: string; category: string; valuable: boolean
  storage_place: string | null; hold_until: string; status: string; guest_ref?: string | null; return_requested_at: string | null; has_photo: boolean
  asked_by_me?: boolean; asked_by_manager?: boolean; returned_at?: string | null; return_requested_name?: string | null; return_approved_name?: string | null; created_at: string
}
type Match = { id: string; number: string | null; place: string | null; description: string; storage_place: string | null; score: number; why: string[] }
type Act = ReturnType<typeof useAction>
type Send = (path: string, body: unknown, ok: string, method?: string) => Promise<boolean>
type Report = { id: string; description: string; category: string; number: string | null; lost_on: string | null; guest_ref: string | null; created_at: string }
/** Booking reference: letters, digits, - _ / (the server checks the same). Never a name, phone or e-mail. */
const REF = '[A-Za-z0-9_\\/\\-]{1,50}'

/** Fields side by side on a wide page; one column on a phone. */
const wide = 'grid items-end gap-3 pt-3 sm:grid-cols-2 lg:grid-cols-3 [&>:is(p,div)]:col-span-full'

/** Form text, or undefined when empty (the server refuses empty strings). */
const val = (f: FormData, k: string) => (f.get(k) as string) || undefined

function RoomPick({ onChange }: { onChange?: (id: string) => void }) {
  const { t } = useTranslation()
  const { data } = useLoad<{ rooms: { id: string; number: string }[] }>('/rooms', 600_000)
  return (
    <label className="block">{t('lost.room')}
      <select name="room_id" className="field" onChange={(e) => onChange?.(e.target.value)}>
        <option value="">{t('lost.noRoom')}</option>
        {data?.rooms.map((r) => <option key={r.id} value={r.id}>{t('room', { number: r.number })}</option>)}
      </select>
    </label>
  )
}

function Category({ onChange }: { onChange?: (c: string) => void }) {
  const { t } = useTranslation()
  return (
    <label className="block">{t('lost.category')}
      <select name="category" className="field" onChange={(e) => onChange?.(e.target.value)}>{CATEGORIES.map((c) => <option key={c} value={c}>{t(`lost.categories.${c}`)}</option>)}</select>
    </label>
  )
}

/** Log a found item. roomId set (cleaner in a room): no room or place fields. No ID photos (privacy rule). */
function ItemForm({ roomId, onSaved }: { roomId?: string; onSaved?: () => void }) {
  const { t } = useTranslation()
  const a = useAction()
  const [docs, setDocs] = useState(false) // documents: no photo field (never an ID photo)
  const [room, setRoom] = useState('') // no room picked: the place is needed
  const [photoErr, setPhotoErr] = useState('')
  function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const f = new FormData(form)
    const photo = f.get('photo') as File | null
    setPhotoErr('')
    a.run(async () => {
      const r = await api<{ id: string; hold_until: string }>('/lost-items', {
        room_id: roomId ?? val(f, 'room_id'), place: val(f, 'place'), description: val(f, 'description'), category: val(f, 'category'),
        valuable: f.has('valuable'), storage_place: val(f, 'storage_place'),
      })
      form.reset()
      setDocs(false)
      setRoom('')
      if (photo?.size) await api(`/lost-items/${r.id}/photos/item`, photo).catch((e) => setPhotoErr(errorKey(e) === 'errors.UNKNOWN' ? 'lost.photoFailed' : errorKey(e)))
      onSaved?.() // after the photo, so the list shows its Photo link at once
      return t('lost.saved', { date: date(r.hold_until) })
    })
  }
  return (
    <form className={roomId ? 'space-y-3 pt-3' : wide} onSubmit={save}>
      <Done text={a.msg} />
      <Alert text={a.err || photoErr} />
      <label className="block">{t('lost.what')}<input name="description" className="field" placeholder={t('ph.item')} required maxLength={500} pattern=".*\S.*" title={t('lost.needText')} /></label>
      <Category onChange={(c) => setDocs(c === 'documents')} />
      <label className="flex min-h-12 items-center gap-3"><input type="checkbox" name="valuable" className="h-6 w-6 accent-emerald-600" />{t('lost.valuable')}</label>
      {!roomId && <><RoomPick onChange={setRoom} /><label className="block">{t('lost.place')}<input name="place" className="field" placeholder={t('ph.place')} required={!room} maxLength={100} pattern=".*\S.*" title={t('lost.needText')} /></label></>}
      <label className="block">{t('lost.storage')}<input name="storage_place" className="field" placeholder={t('ph.storage')} maxLength={100} pattern=".*\S.*" title={t('lost.needText')} /></label>
      {!docs && <label className="block">{t('lost.photo')}<input type="file" name="photo" accept="image/*" capture="environment" className="field" /></label>}
      <p className="font-semibold text-amber-800"><span aria-hidden>⚠</span> {t('lost.noId')}</p>
      <button className="btn btn-primary" aria-disabled={a.busy}>{t('lost.save')}</button>
    </form>
  )
}

/** Cleaner, in a room: "Found an item" fold. */
export function FoundItem({ roomId }: { roomId: string }) {
  const { t } = useTranslation()
  return (
    <details className="card">
      <summary className={fold}><span aria-hidden>🧳</span> {t('lost.found')}</summary>
      <ItemForm roomId={roomId} />
    </details>
  )
}

/** Front desk: send the return to a manager for approval (two people). The ID is only looked at, never kept. */
function ReturnAsk({ id, item, guest, reportId, act, send }: { id: string; item: string; guest?: string; reportId?: string; act: Act; send: Send }) {
  const { t } = useTranslation()
  return (
    <details>
      <summary className={fold} aria-label={t('lost.askItem', { item })}>{t('lost.ask')}</summary>
      <form className="space-y-2 pt-2" onSubmit={(e) => {
        e.preventDefault()
        const f = new FormData(e.currentTarget)
        send(`/lost-items/${id}/return-request`, { guest_ref: val(f, 'guest_ref'), id_checked: f.has('id_checked'), report_id: reportId }, 'lost.askSent')
      }}>
        <label className="block">{t('lost.guest')}
          <input name="guest_ref" className="field" placeholder={t('ph.booking')} required pattern={REF} title={t('lost.refHint')} defaultValue={guest} aria-label={t('lost.guestItem', { item })} /></label>
        <label className="flex min-h-12 items-center gap-3">
          <input type="checkbox" name="id_checked" className="h-6 w-6 accent-emerald-600" aria-label={t('lost.idCheckedItem', { item })} />{t('lost.idChecked')}</label>
        <button className="btn btn-primary btn-sm" aria-disabled={act.busy} aria-label={t('lost.askGoItem', { item })}>{t('lost.askGo')}</button>
      </form>
    </details>
  )
}

type Found = { reportId: string; guest?: string; list: Match[] }

/** Kept items that may match a guest's report; asking a return links the report to the item. */
function Matches({ reportId, guest, list, act, send }: Found & { act: Act; send: Send }) {
  const { t } = useTranslation()
  if (!list.length) return null
  return (
    <section className="space-y-2" aria-label={t('lost.matches')}>
      <h3 className="text-lg font-bold">{t('lost.matches')}</h3>
      <ul className="space-y-2">
        {list.map((m) => (
          <li key={m.id} className="card space-y-1 wrap-anywhere">
            <p className="font-bold">{m.description} · {t('lost.score', { count: m.score })}</p>
            <p>{t('lost.where', { place: m.number ? t('room', { number: m.number }) : m.place })}</p>
            {m.storage_place && <p>{t('lost.keptAt', { place: m.storage_place })}</p>}
            <p className="text-sm text-stone-600">{m.why.join(' · ')}</p>
            <ReturnAsk id={m.id} item={m.description} guest={guest} reportId={reportId} act={act} send={send} />
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Open guest loss reports: look for matches again, or close one (found elsewhere, guest gone). */
function GuestReports({ act, send }: { act: Act; send: Send }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Report[]>('/loss-reports', 30_000)
  const [found, setFound] = useState<Found | null>(null)
  const go: Send = (...a) => send(...a).then((ok) => { if (ok) { setFound(null); load() } return ok })
  return (
    <div className="space-y-3 pt-3">
      <Alert text={error} />
      {!data && !error && <Skeleton />}
      {data?.length === 0 && <p>{t('lost.noReports')}</p>}
      <ul className="space-y-2">
        {data?.map((r) => (
          <li key={r.id} className="card space-y-2 wrap-anywhere">
            <p className="font-bold">{r.description}</p>
            <p>{t(`lost.categories.${r.category}`)}{r.number && ` · ${t('room', { number: r.number })}`}{r.lost_on && ` · ${date(r.lost_on)}`}</p>
            {r.guest_ref && <p>{t('lost.guestRef', { guest: r.guest_ref })}</p>}
            <div className="flex flex-wrap gap-2">
              <button className="btn btn-dark btn-sm" aria-disabled={act.busy} aria-label={t('lost.findItem', { item: r.description })}
                      onClick={() => act.run(async () => {
                        const list = await api<Match[]>(`/loss-reports/${r.id}/matches`)
                        setFound({ reportId: r.id, guest: r.guest_ref ?? undefined, list })
                        return list.length ? t('lost.matchesFound', { count: list.length }) : t('lost.noMatches')
                      })}>{t('lost.findMatches')}</button>
              <button className="btn btn-ghost btn-sm" aria-disabled={act.busy} aria-label={t('lost.closeItem', { item: r.description })}
                      onClick={() => go(`/loss-reports/${r.id}/close`, undefined, 'lost.closed', 'POST')}>{t('lost.close')}</button>
            </div>
            {found?.reportId === r.id && <Matches {...found} act={act} send={go} />}
          </li>
        ))}
      </ul>
    </div>
  )
}

/** A guest says they lost something: save the report, then show kept items that may match (server scores them). */
function LossReport({ act, send }: { act: Act; send: Send }) {
  const { t } = useTranslation()
  const [found, setFound] = useState<Found | null>(null)
  return (
    <div className="space-y-3 pt-3">
      <form className={wide} onSubmit={(e) => {
        e.preventDefault()
        const form = e.currentTarget
        const f = new FormData(form)
        act.run(async () => {
          const { id } = await api<{ id: string }>('/loss-reports', {
            description: val(f, 'description'), category: val(f, 'category'), room_id: val(f, 'room_id'), lost_on: val(f, 'lost_on'), guest_ref: val(f, 'guest_ref'),
          })
          form.reset() // saved: a second click makes a new report, not the same one twice
          const list = await api<Match[]>(`/loss-reports/${id}/matches`)
          setFound({ reportId: id, guest: val(f, 'guest_ref'), list })
          return list.length ? t('lost.matchesFound', { count: list.length }) : t('lost.noMatches')
        })
      }}>
        <label className="block">{t('lost.what')}<input name="description" className="field" placeholder={t('ph.item')} required maxLength={500} pattern=".*\S.*" title={t('lost.needText')} /></label>
        <Category />
        <RoomPick />
        <label className="block">{t('lost.lostOn')}<input type="date" name="lost_on" className="field" max={new Date().toLocaleDateString('en-CA')} /></label>
        <label className="block">{t('lost.guest')}<input name="guest_ref" className="field" placeholder={t('ph.booking')} pattern={REF} title={t('lost.refHint')} /></label>
        <button className="btn btn-primary" aria-disabled={act.busy}>{t('lost.findMatches')}</button>
      </form>
      {found && <Matches {...found} act={act} send={send} />}
    </div>
  )
}

/** Lost and found list. Supervisor: log and move. Front desk: also loss reports and return requests. Manager: also approve or reject, and dispose. */
export default function LostFound({ role }: { role: Role }) {
  const { t } = useTranslation()
  const desk = role !== 'supervisor'
  const manager = role === 'manager'
  const [view, setView] = useState('held')
  const [saved, setSaved] = useState(0) // the numbers load again after each change
  const [reports, setReports] = useState(false) // loads fresh each time it opens
  const { data, error, load } = useLoad<Item[]>(`/lost-items?status=${view === 'past' ? 'held&past_hold=true' : view}`, 30_000)
  const act = useAction()
  const reload = () => { load(); setSaved((n) => n + 1) }
  const send: Send = (path, body, ok, method) =>
    act.run(async () => { await api(path, body, method); reload(); return t(ok) })
  const [leaving, setLeaving] = useState<{ item: Item; body: object } | null>(null) // a valuable item that leaves the safe: asked first
  const move = (item: Item, body: object) => act.run(async () => {
    try {
      await api(`/lost-items/${item.id}/storage`, body, 'PATCH')
    } catch (e) {
      if (!(e instanceof ApiError && e.code === 'LEAVES_SAFE')) throw e
      setLeaving({ item, body })
      return ''
    }
    setLeaving(null)
    reload()
    return t('lost.moved')
  })
  const views = manager ? ['held', 'past', 'returned', 'disposed'] : ['held', 'returned', 'disposed']
  const action = 'card p-4 open:col-span-full'
  return (
    <section className="space-y-4" aria-labelledby="lost-title">
      <Hero id="lost-title" title={t('lost.title')} text={t('lost.hint')} scene="suitcase" tint="from-violet-950 to-fuchsia-900" />
      <LostStats key={saved} />
      <Done text={act.msg} />
      <Alert text={error} />
      <Alert text={leaving ? '' : act.err} />
      {leaving && (
        <Popup alert title={t('lost.leavesTitle')} text={t('lost.leavesText', { item: leaving.item.description, place: leaving.item.storage_place })} onClose={() => setLeaving(null)}>
          <Alert text={act.err} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-ghost" onClick={() => setLeaving(null)}>{t('lost.leavesStay')}</button>
            <button className="btn btn-stop" aria-disabled={act.busy} onClick={() => move(leaving.item, { ...leaving.body, leaves_safe: true })}>{t('lost.leavesGo')}</button>
          </div>
        </Popup>
      )}
      <div className="grid gap-3 md:grid-cols-3">
      <details className={action}>
        <summary className={fold}>{t('lost.log')}</summary>
        <ItemForm onSaved={reload} />
      </details>
      {desk && <details className={action}>
        <summary className={fold}>{t('lost.report')}</summary>
        <LossReport act={act} send={send} />
      </details>}
      {desk && <details className={action} onToggle={(e) => setReports(e.currentTarget.open)}>
        <summary className={fold}>{t('lost.reports')}</summary>
        {reports && <GuestReports act={act} send={send} />}
      </details>}
      </div>
      <div role="group" aria-label={t('lost.show')} className="flex flex-wrap gap-2">
        {views.map((v) => <button key={v} className="chip" aria-pressed={view === v} onClick={() => setView(v)}>{t(`lost.status.${v}`)}</button>)}
      </div>
      {!data && !error && <Skeleton />}
      {data?.length === 0 && <Empty scene="suitcase" title={t('lost.none')} text={t('lost.noneText')} />}
      {!!data?.length && <ul className="stagger grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {data.map((i) => {
          const item = i.description
          const held = i.status === 'held'
          return (
            <li key={i.id} className="card space-y-2 wrap-anywhere">
              <p className="font-bold">{i.valuable && <span className="mr-2 rounded-full bg-amber-100 px-2.5 text-sm text-amber-900">💎 {t('lost.valuableBadge')}</span>}{item}</p>
              <p>{t(`lost.categories.${i.category}`)} · {t('lost.where', { place: i.number ? t('room', { number: i.number }) : i.place })}</p>
              {i.storage_place && <p>{t('lost.keptAt', { place: i.storage_place })}</p>}
              {held && <p>{t('lost.until', { date: date(i.hold_until) })}</p>}
              {held && i.return_requested_at && <p className="font-semibold">{t('lost.asked', { guest: i.guest_ref ?? '—' })}</p>}
              {i.status === 'returned' && <dl className="space-y-1 text-sm">
                {/* the booking reference is for the guest side only: the server does not send it to a supervisor */}
                {([...(desk ? [['guest', i.guest_ref]] : []), ['backOn', i.returned_at && dateTime(i.returned_at)],
                  ['askedBy', i.return_requested_name], ['approvedBy', i.return_approved_name]] as [string, string | null | undefined][]).map(([k, v]) => (
                  <div key={k}><dt className="inline font-semibold">{t(`lost.${k}`)}:</dt> <dd className="inline">{v || t('lost.notRecorded')}</dd></div>
                ))}
              </dl>}
              {desk && i.has_photo && <Photo className="btn btn-ghost btn-sm w-fit" path={`/lost-items/${i.id}/photos/item`}
                                              label={t('lost.openPhoto', { item })}>{t('lost.photoLink')}</Photo>}
              {held && <details>
                <summary className={fold} aria-label={t('lost.moveGo', { item })}>{t('lost.move')}</summary>
                <form className={i.valuable ? 'space-y-2 pt-2' : 'flex items-end gap-2 pt-2'} onSubmit={(e) => {
                  e.preventDefault()
                  const f = new FormData(e.currentTarget)
                  move(i, { storage_place: val(f, 'storage_place'), reason: val(f, 'reason') })
                }}>
                  <label className="block min-w-0 flex-1">{t('lost.newPlace')}
                    <input name="storage_place" className="field" placeholder={t('ph.storage')} required maxLength={100} pattern=".*\S.*" title={t('lost.needText')} aria-label={t('lost.moveItem', { item })} /></label>
                  {i.valuable && <>
                    <label className="block">{t('lost.moveReason')}
                      <input name="reason" className="field" placeholder={t('ph.reason')} required maxLength={200} pattern=".*\S.*" title={t('lost.needText')} aria-label={t('lost.moveReasonItem', { item })} /></label>
                    <p className="text-sm text-stone-700">{t('lost.safeHint')}</p>
                  </>}
                  <button className="btn btn-dark btn-sm shrink-0" aria-disabled={act.busy} aria-label={t('lost.savePlaceItem', { item })}>{t('lost.savePlace')}</button>
                </form>
              </details>}
              {held && desk && !i.return_requested_at && <ReturnAsk id={i.id} item={item} act={act} send={send} />}
              {held && manager && i.return_requested_at && <div className="flex flex-wrap gap-2">
                {i.asked_by_me ? <p>{t('lost.notYours')}</p> /* two people: the server refuses it too */ :
                <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('lost.approveItem', { item })}
                        onClick={() => send(`/lost-items/${i.id}/approve-return`, undefined, 'lost.approved', 'POST')}>{t('lost.approve')}</button>}
                <button className="btn btn-stop btn-sm" aria-disabled={act.busy} aria-label={t('lost.rejectItem', { item })}
                        onClick={() => send(`/lost-items/${i.id}/reject-return`, undefined, 'lost.rejected', 'POST')}>{t('lost.reject')}</button>
              </div>}
              {held && manager && view === 'past' && !i.return_requested_at && <form className="flex items-end gap-2" onSubmit={(e) => {
                e.preventDefault()
                send(`/lost-items/${i.id}/dispose`, { reason: val(new FormData(e.currentTarget), 'reason') }, 'lost.disposed')
              }}>
                <label>{t('lost.reason')}
                  <select name="reason" className="field w-auto" aria-label={t('lost.reasonItem', { item })}>
                    {['donated', 'destroyed'].map((r) => <option key={r} value={r}>{t(`lost.reasons.${r}`)}</option>)}
                  </select></label>
                <button className="btn btn-stop btn-sm" aria-disabled={act.busy} aria-label={t('lost.disposeItem', { item })}>{t('lost.dispose')}</button>
              </form>}
            </li>
          )
        })}
      </ul>}
    </section>
  )
}

function LostStats() {
  const { t } = useTranslation()
  const { data } = useLoad<Item[]>('/lost-items?status=held', 30_000)
  const n = (f: (i: Item) => unknown) => data?.filter(f).length
  return <Stats cards={[
    { key: 'lost-held', icon: 'lost', label: t('lost.statHeld'), n: data?.length, tint: TINT.info },
    { key: 'lost-valuable', icon: 'inspect', label: t('lost.statValuable'), n: n((i) => i.valuable), tint: TINT.good },
    { key: 'lost-waiting', icon: 'change', label: t('lost.statWaiting'), n: n((i) => i.return_requested_at), tint: TINT.warn },
    { key: 'lost-past', icon: 'clock', label: t('lost.statPast'), n: n((i) => new Date(i.hold_until) < new Date()), tint: TINT.bad },
  ]} />
}
