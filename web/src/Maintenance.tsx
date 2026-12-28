import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { RepairFacts, type Repair } from './GuestRequests'
import { Alert, Done, Skeleton, useAction, useLoad } from './ui'

/** The maintenance person's own repairs, rooms that cannot be sold first. Start, a photo of the finished
 *  repair, then Fixed. The AI writes advice on the photo and the supervisor checks the work. */
export default function Maintenance() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<(Repair & { has_photo: boolean })[]>('/repairs/mine')
  const act = useAction()
  const send = (r: Repair, step: 'start' | 'fixed') =>
    act.run(async () => { await api(`/repairs/${r.id}/${step}`, {}); load(); return t(`myRepairs.${step}Done`, { number: r.number }) })
  const [shots, setShots] = useState<Record<string, string>>({}) // repair id -> preview of the photo taken on this phone
  const [sending, setSending] = useState('')
  const upload = (r: Repair, file: File | undefined) => {
    if (!file || act.busy) return
    setSending(r.id)
    act.run(async () => {
      await api(`/repairs/${r.id}/photos/fixed`, file)
      setShots((s) => { if (s[r.id]) URL.revokeObjectURL(s[r.id]); return { ...s, [r.id]: URL.createObjectURL(file) } })
      await load()
      return t('myRepairs.photoDone', { number: r.number })
    }).finally(() => setSending(''))
  }
  return (
    <section className="space-y-3" aria-labelledby="mine-title">
      <h2 id="mine-title" className="heading text-2xl font-extrabold">{t('myRepairs.title')}</h2>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      {!data && !error && <Skeleton n={2} />}
      {data?.length === 0 && <p className="card">{t('myRepairs.none')}</p>}
      <ul className="space-y-3">
        {data?.map((r) => {
          const step = r.status === 'fixing' ? 'fixed' : 'start'
          const label = { number: r.number, item: t(`repairs.items.${r.item}`) }
          const photo = t(r.has_photo ? 'photos.retake' : 'photos.take', { slot: t('myRepairs.photoOf', label) })
          return (
            <li key={r.id} className="card space-y-2">
              <RepairFacts r={r} />
              {step === 'fixed' && ( // the label is the 48 dp button; the real file input is hidden but still reachable by keyboard
                <label className={`flex min-h-24 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl border-2 p-2 text-center font-semibold has-focus-visible:ring-4 has-focus-visible:ring-brand-300 has-disabled:cursor-default has-disabled:opacity-60 ${r.has_photo ? 'border-emerald-400 bg-emerald-50' : 'border-dashed border-stone-400 bg-white/85'}`}>
                  <input type="file" accept="image/*" capture="environment" className="sr-only" disabled={act.busy} aria-label={photo}
                         onChange={(e) => { upload(r, e.target.files?.[0]); e.target.value = '' }} />
                  {r.has_photo && shots[r.id] ? <img src={shots[r.id]} alt="" className="h-32 w-full rounded-lg object-cover" />
                                              : <span aria-hidden className="text-2xl">📷</span>}
                  <span>{photo}</span>
                  <span className="text-sm">{sending === r.id ? t('photos.sending') : r.has_photo ? `✓ ${t('photos.taken')}` : ''}</span>
                </label>
              )}
              <button className={`btn w-full ${step === 'fixed' ? 'btn-go' : 'btn-primary'}`} aria-disabled={act.busy || (step === 'fixed' && !r.has_photo)}
                      aria-label={t(`myRepairs.${step}Label`, label)} onClick={() => send(r, step)}>
                {t(`myRepairs.${step}`)}
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
