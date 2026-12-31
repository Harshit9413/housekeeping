import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { date, dateTime, hotelDay } from './dates'
import { CATEGORIES, fold, type Item } from './LostFound'
import { Alert, Done, Photo, Skeleton, useAction, useLoad } from './ui'

type Saved = { place?: string | null; storage_place?: string | null; hold_until?: string; valuable?: boolean; reason?: string }
type Change = { id: string; action: string; at: string; description: string; who: string | null; number: string | null; after: Saved | null; before: Saved | null }

/** Audit rows, loaded only when the fold is opened. */
function History({ path, label, name }: { path: string; label: string; name?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className={fold} aria-label={name}>{label}</summary>
      {open && <Changes path={path} all={!name} />}
    </details>
  )
}

/** What a saved change says in plain words: only what is known here, so a new field in the record never shows as a raw name. */
function useWords() {
  const { t } = useTranslation()
  return ({ action, number, after: a, before: b }: Change) => {
    const h = (k: string, v: Record<string, unknown> = {}) => t(`admin.lost.words.${k}`, v)
    switch (action.replace('lost_item.', '')) {
      case 'item_found': return [
        h('found', { place: number ? t('room', { number }) : a?.place ?? t('lost.notRecorded') }), a?.storage_place && h('keptAt', { place: a.storage_place }),
        a?.hold_until && h('until', { date: date(a.hold_until) }), a?.valuable !== undefined && h(a.valuable ? 'valuable' : 'notValuable')]
      case 'item_moved': return [
        b?.storage_place ? h('moved', { from: b.storage_place, to: a?.storage_place }) : h('movedTo', { to: a?.storage_place }), a?.reason && h('reason', { reason: a.reason })]
      case 'item_disposed': return [a?.reason && `${t(`lost.reasons.${a.reason}`)}.`]
      case 'return_requested': return [h('asked')]
      case 'return_rejected': return [h('rejected')]
      default: return []
    }
  }
}

function Changes({ path, all }: { path: string; all: boolean }) {
  const { t } = useTranslation()
  const words = useWords()
  const { data, error } = useLoad<Change[]>(path, 60_000)
  return (
    <div className="pt-2">
      <Alert text={error} />
      {!data && !error && <Skeleton />}
      {data?.length === 0 && <p>{t('admin.lost.noHistory')}</p>}
      <ol className="space-y-2">
        {data?.map((c) => (
          <li key={c.id} className="wrap-anywhere">
            <span className="font-semibold">{t(`admin.lost.actions.${c.action.replace('lost_item.', '')}`)}</span>
            {all && ` · ${c.description}`} · {c.who ?? t('admin.lost.system')} · {dateTime(c.at)}
            <span className="block text-sm text-stone-700">{words(c).filter(Boolean).join(' ')}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

const DAY = 86_400_000
const NONE = { q: '', category: '', from: '', to: '', valuable: '' }

/** Records, return requests and who changed what. The admin decides only a return a manager asked for (one-manager hotels). */
export default function LostPart() {
  const { t } = useTranslation()
  const [view, setView] = useState('held')
  const [f, setF] = useState(NONE)
  const { data, error, load } = useLoad<Item[]>('/lost-items', 60_000) // every status, for the counts on the tabs
  const act = useAction()
  const send = (path: string, ok: string) => act.run(async () => { await api(path, undefined, 'POST'); load(); return t(ok) })
  const set = (k: keyof typeof NONE) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const filtered = Object.values(f).some(Boolean)
  const q = f.q.trim().toLowerCase()
  const found = data?.filter((i) => {
    const on = hotelDay(i.created_at)
    return (!q || [i.description, i.place, i.number, i.number && t('room', { number: i.number })].some((x) => x?.toLowerCase().includes(q)))
      && (!f.category || i.category === f.category) && (!f.valuable || i.valuable === (f.valuable === 'yes')) && (!f.from || on >= f.from) && (!f.to || on <= f.to)
  })
  const shown = found?.filter((i) => i.status === view)
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.lost.title')}</h2>
      <p className="text-stone-700">{t('admin.lost.note')}</p>
      <Alert text={error} />
      <Done text={act.msg} />
      <Alert text={act.err} />
      <History path="/lost-items/audit" label={t('admin.lost.all')} />
      <div className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <label className="block font-semibold">{t('admin.lost.search')}
          <input type="search" className="field font-normal" placeholder={t('ph.searchLost')} value={f.q} onChange={set('q')} /></label>
        <label className="block font-semibold">{t('lost.category')}
          <select className="field font-normal" value={f.category} onChange={set('category')}>
            <option value="">{t('admin.lost.allTypes')}</option>
            {CATEGORIES.map((c) => <option key={c} value={c}>{t(`lost.categories.${c}`)}</option>)}
          </select></label>
        <label className="block font-semibold">{t('lost.valuableBadge')}
          <select className="field font-normal" value={f.valuable} onChange={set('valuable')}>
            <option value="">{t('admin.lost.allItems')}</option>
            <option value="yes">{t('lost.valuableBadge')}</option>
            <option value="no">{t('admin.lost.notValuable')}</option>
          </select></label>
        <label className="block font-semibold">{t('admin.lost.from')}
          <input type="date" className="field font-normal" max={f.to || undefined} value={f.from} onChange={set('from')} /></label>
        <label className="block font-semibold">{t('admin.lost.to')}
          <input type="date" className="field font-normal" min={f.from || undefined} value={f.to} onChange={set('to')} /></label>
      </div>
      <div role="group" aria-label={t('lost.show')} className="flex flex-wrap items-center gap-2">
        {['held', 'returned', 'disposed'].map((v) => (
          <button key={v} className="chip" aria-pressed={view === v} onClick={() => setView(v)}>
            {t(`lost.status.${v}`)}{found && ` (${found.filter((i) => i.status === v).length})`}</button>
        ))}
        {filtered && <button className="btn btn-ghost btn-sm" onClick={() => setF(NONE)}>{t('admin.rooms.clear')}</button>}
      </div>
      {!data && !error && <Skeleton />}
      <p role="status" className={shown?.length === 0 ? '' : 'sr-only'}>{shown?.length === 0 ? t(filtered ? 'admin.lost.noMatch' : 'lost.none') : ''}</p>
      <ul className="stagger grid gap-3 md:grid-cols-2">
        {shown?.map((i) => {
          const left = new Date(i.hold_until).getTime() - Date.now()
          const due = i.status !== 'held' || left > 7 * DAY ? '' : left <= 0 ? 'over' : 'soon'
          return (
            <li key={i.id} data-due={due || undefined}
                className={`card space-y-3 wrap-anywhere ${due === 'over' ? 'ring-2 ring-red-600' : due ? 'ring-2 ring-amber-500' : ''}`}>
              {i.has_photo && <Photo className="h-40 w-full rounded-lg object-cover" path={`/lost-items/${i.id}/photos/item`}
                                     label={t('lost.openPhoto', { item: i.description })} alt={t('admin.lost.photoOf', { item: i.description })} />}
              <p className="font-bold">{i.valuable && `💎 ${t('lost.valuableBadge')} · `}{i.description}</p>
              <p>{t(`lost.categories.${i.category}`)} · {t('lost.where', { place: i.number ? t('room', { number: i.number }) : i.place })}</p>
              {i.storage_place && <p>{t('lost.keptAt', { place: i.storage_place })}</p>}
              {i.status === 'held' && <p>{t('lost.until', { date: date(i.hold_until) })}
                {due && <span className={`ml-2 inline-block rounded-full px-2.5 text-sm font-bold ${due === 'over' ? 'bg-red-100 text-red-800' : 'bg-amber-100 text-amber-900'}`}>
                  {due === 'over' ? t('admin.lost.over') : t('admin.lost.dueIn', { count: Math.ceil(left / DAY) })}</span>}</p>}
              {i.status === 'held' && i.return_requested_at && <p className="font-semibold">{t('admin.lost.asked', { date: dateTime(i.return_requested_at) })}</p>}
              {i.status === 'returned' && <p className="font-semibold">{t('admin.lost.givenBack', {
                date: i.returned_at ? dateTime(i.returned_at) : t('lost.notRecorded'), name: i.return_approved_name ?? t('lost.notRecorded') })}</p>}
              {i.status === 'held' && i.return_requested_at && i.asked_by_manager && <div className="flex flex-wrap gap-2">
                <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('lost.approveItem', { item: i.description })}
                        onClick={() => send(`/lost-items/${i.id}/approve-return`, 'lost.approved')}>{t('lost.approve')}</button>
                <button className="btn btn-stop btn-sm" aria-disabled={act.busy} aria-label={t('lost.rejectItem', { item: i.description })}
                        onClick={() => send(`/lost-items/${i.id}/reject-return`, 'lost.rejected')}>{t('lost.reject')}</button>
              </div>}
              <History path={`/lost-items/audit?item_id=${i.id}`} label={t('admin.lost.history')} name={t('admin.lost.historyItem', { item: i.description })} />
            </li>
          )
        })}
      </ul>
    </section>
  )
}
