import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Done, Skeleton, useAction, useLoad } from './ui'

type Req = { id: string; number: string; item: string; qty: number; cleaner: string | null; minutes: number; late: boolean; assigned?: boolean }
type Repair = { id: string; room_id: string; number: string; item: string; blocks_room: boolean; reported_at: string }

/** Open guest requests (from the room QR code). `mine`: the cleaner's own; otherwise every one in the hotel.
 *  The front desk gets no cleaner names from the API, only `assigned`. */
export function GuestRequests({ mine = false }: { mine?: boolean }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Req[]>(mine ? '/guest-requests/mine' : '/guest-requests')
  const act = useAction()
  if (mine && !data?.length && !act.msg) return null // a cleaner with nothing to bring sees nothing
  return (
    <section className="space-y-3" aria-labelledby="gr-title">
      <h2 id="gr-title" className="heading text-2xl font-extrabold">{t('guestRequests.title')}</h2>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={1} />}
      {data?.length === 0 && <p>{t('guestRequests.none')}</p>}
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

/** Open repairs (staff damage reports and the guest's "Something is broken"). `canClose` (manager): a Repair done
 *  button, which closes every open repair of that room; the room turns Dirty and gets a new cleaning task. */
export function OpenRepairs({ canClose = false }: { canClose?: boolean }) {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Repair[]>('/repairs')
  const act = useAction()
  return (
    <section className="space-y-3" aria-labelledby="rep-title">
      <h2 id="rep-title" className="heading text-2xl font-extrabold">{t('repairs.title')}</h2>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={1} />}
      {data?.length === 0 && <p>{t('repairs.none')}</p>}
      <ul className="space-y-1">
        {data?.map((r, i) => (
          <li key={r.id} className="card flex flex-wrap items-center justify-between gap-2">
            <span>
              <span className="font-bold">{t('room', { number: r.number })}</span> · {t(`repairs.items.${r.item}`)}
              {r.blocks_room && <span className="font-bold text-red-800"> · ⚠ {t('repairs.blocks')}</span>}
            </span>
            {canClose && data.findIndex((x) => x.room_id === r.room_id) === i && ( // one button per room: it closes them all
              <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('repairs.doneLabel', { number: r.number })}
                      onClick={() => act.run(async () => { await api(`/rooms/${r.room_id}/repair-done`, {}); load(); return t('repairs.closed', { number: r.number }) })}>
                {t('repairs.done')}
              </button>
            )}
          </li>
        ))}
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
  if (!data?.length && !error && !act.msg) return null // nothing to charge: no card
  const decide = (u: Use, outcome: 'charged' | 'waived') =>
    act.run(async () => { await api(`/minibar/${u.id}`, { outcome }); load(); return t(`minibar.${outcome}Done`, { number: u.number }) })
  return (
    <section className="space-y-3" aria-labelledby="mb-title">
      <h2 id="mb-title" className="heading text-2xl font-extrabold">{t('minibar.title')}</h2>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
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
