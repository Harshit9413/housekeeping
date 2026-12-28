'use client'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Done, Empty, Hero, Skeleton, useAction, useLoad } from './ui'

type Request = { id: string; name: string; email: string } & (
  | { kind: 'message'; message: string }
  | { kind: 'room'; room_type: string | null; arrive: string; leave: string; rooms: number; adults: number; children: number
      room_numbers: string[] | null; mail: 'sent' | 'failed' | null }
)

const date = (d: string) => new Date(`${d}T00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })

// Room requests and messages guests sent from the hotel website, oldest first.
export function WebsiteRequests() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Request[]>('/website/requests')
  const act = useAction()

  const done = (r: Request) => act.run(async () => {
    await api(`/website/requests/${r.id}/done`, {})
    load()
    return t('websiteRequests.doneMsg', { name: r.name })
  })

  return (
    <section className="space-y-3" aria-labelledby="website-requests">
      <Hero id="website-requests" title={t('websiteRequests.title')} text={t('websiteRequests.hint')} scene="hotel" tint="from-brand-950 to-indigo-900" />
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={2} />}
      {data?.length === 0 && <Empty scene="hotel" title={t('websiteRequests.none')} text={t('websiteRequests.noneText')} />}
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((r) => (
          <li key={r.id} className="card space-y-2 break-words">
            <h3 className="font-extrabold">{r.name}</h3>
            {r.kind === 'message' ? (
              <>
                <p className="font-bold">{t('websiteRequests.message')}</p>
                <p className="whitespace-pre-wrap">{r.message}</p>
              </>
            ) : (
              <>
                <p className="font-bold">{t('websiteRequests.room', { room: r.room_type ? t(`hotel.${r.room_type}`) : t('websiteRequests.any') })}</p>
                <p>{t('websiteRequests.dates', { arrive: date(r.arrive), leave: date(r.leave) })}</p>
                <p>{t('websiteRequests.counts', r)}</p>
                <p className="font-bold">{r.room_numbers ? t('websiteRequests.assigned', { rooms: r.room_numbers.join(', ') }) : t('websiteRequests.noRoom')}</p>
                <p>{t(`websiteRequests.mail_${r.mail ?? 'none'}`)}</p>
              </>
            )}
            <a href={`mailto:${r.email}`} className="flex min-h-12 items-center break-all underline">{r.email}</a>
            <button type="button" className="btn btn-go btn-sm" aria-disabled={act.busy}
              aria-label={t('websiteRequests.doneFor', { name: r.name })} onClick={() => done(r)}>{t('websiteRequests.done')}</button>
          </li>
        ))}
      </ul>
    </section>
  )
}
