import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Skeleton, useLoad } from './ui'

type Report = {
  date: string
  today: string
  time_zone: string
  numbers: Record<string, { value: number | null; formula: string }>
  maintenance: { name: string; repairs_fixed: number; avg_wait_minutes: number | null; avg_fix_minutes: number | null; good_work: number; sent_back: number }[]
  cleaners: { name: string; cleanings_finished: number; avg_cleaning_minutes: number | null; inspections_failed: number
    inspections_passed: number; pass_rate: number | null; rooms_per_hour: number | null }[]
}

const FIRST = '2000-01-01' // the server refuses older days

/** Daily report for manager and supervisor. Every number shows how it is counted (no hidden scores). */
export default function DailyReport() {
  const { t } = useTranslation()
  const [today, setToday] = useState('') // on the hotel's clock, from the server
  const [typed, setTyped] = useState('') // empty: today
  const [date, setDate] = useState('') // the last allowed day: only this one is asked from the server
  const wrong = typed > today ? 'errors.FUTURE_DATE' : typed && typed < FIRST ? 'errors.BAD_INPUT' : ''
  useEffect(() => { if (!wrong) setDate(typed) }, [typed, wrong])
  const { data: shown, error } = useLoad<Report>(`/reports/daily${date ? `?date=${date}` : ''}`, 60_000)
  useEffect(() => { if (shown) setToday(shown.today) }, [shown])
  const n = (v: number | null) => v ?? t('report.empty')
  return (
    <section className="space-y-4">
      <h2 className="heading text-2xl font-extrabold">{t('report.title')}</h2>
      <label className="block w-fit">{t('report.date')}
        <input type="date" className="field" min={FIRST} max={today} disabled={!today} value={typed || today} onChange={(e) => setTyped(e.target.value)}
               aria-invalid={!!wrong} aria-describedby={wrong ? 'day-error' : undefined} /></label>
      {wrong && <p id="day-error" role="alert" className="font-semibold text-red-800">⚠ {t(wrong)}</p>}
      {!wrong && <Alert text={error} />}
      {!wrong && !shown && !error && <Skeleton />}
      {!wrong && shown && <>
        <p className="text-sm text-stone-600">{t('report.timeZone', { zone: shown.time_zone })}</p>
        <dl className="stagger grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {Object.entries(shown.numbers).map(([k, { value, formula }]) => (
            <div key={k} className="card">
              <dt className="font-semibold">{t(`report.names.${k}`)}</dt>
              <dd className="text-3xl font-extrabold">{n(value)}</dd>
              <dd className="text-sm text-stone-600">{t('report.how', { formula })}</dd>
            </div>
          ))}
        </dl>
        <h3 className="text-lg font-bold">{t('report.cleaners')}</h3>
        {shown.cleaners.length === 0 ? <p>{t('report.noCleaners')}</p> : (
          <div className="card overflow-x-auto p-0" tabIndex={0} role="region" aria-label={t('report.cleaners')}>
            <table className="w-full text-left">
              <thead><tr>{['cleaner', 'finished', 'avg', 'perHour', 'passed', 'failed', 'passRate'].map((h) => <th key={h} scope="col" className="p-3">{t(`report.${h}`)}</th>)}</tr></thead>
              <tbody>
                {shown.cleaners.map((c, i) => (
                  <tr key={i} className="border-t border-stone-200">
                    <th scope="row" className="p-3">{c.name}</th>
                    <td className="p-3">{c.cleanings_finished}</td>
                    <td className="p-3">{n(c.avg_cleaning_minutes)}</td>
                    <td className="p-3">{n(c.rooms_per_hour)}</td>
                    <td className="p-3">{c.inspections_passed}</td>
                    <td className="p-3">{c.inspections_failed}</td>
                    <td className="p-3">{n(c.pass_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {shown.cleaners.length > 0 && <p className="text-sm text-stone-600">{t('report.cleanersHow')}</p>}
        <h3 className="text-lg font-bold">{t('report.maintenance')}</h3>
        {shown.maintenance.length === 0 ? <p>{t('report.noMaintenance')}</p> : <>
          <div className="card overflow-x-auto p-0" tabIndex={0} role="region" aria-label={t('report.maintenance')}>
            <table className="w-full text-left">
              <thead><tr>{['person', 'repairsFixed', 'wait', 'fix', 'good', 'sentBack'].map((h) => <th key={h} scope="col" className="p-3">{t(`report.${h}`)}</th>)}</tr></thead>
              <tbody>
                {shown.maintenance.map((m, i) => (
                  <tr key={i} className="border-t border-stone-200">
                    <th scope="row" className="p-3">{m.name}</th>
                    <td className="p-3">{m.repairs_fixed}</td>
                    <td className="p-3">{n(m.avg_wait_minutes)}</td>
                    <td className="p-3">{n(m.avg_fix_minutes)}</td>
                    <td className="p-3">{m.good_work}</td>
                    <td className="p-3">{m.sent_back}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-sm text-stone-600">{t('report.maintenanceHow')}</p>
        </>}
      </>}
      {!wrong && <Week date={date} />}
    </section>
  )
}

// The trend charts: [number, lower is better].
const TREND: [string, boolean][] = [['cleanings_finished', false], ['pass_rate', false], ['checkout_to_ready_minutes', true], ['late_rooms', true]]

/** The 7 days ending on the chosen day: one small bar chart per number, its best and worst day, and a table view. */
function Week({ date }: { date: string }) {
  const { t } = useTranslation()
  const { data: days, error } = useLoad<Report[]>(`/reports/week${date ? `?date=${date}` : ''}`, 60_000)
  const day = (d: string) => new Date(`${d}T00:00`).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
  const n = (v: number | null) => v ?? t('report.empty')
  return (
    <div className="space-y-3 pt-2">
      <h3 className="text-lg font-bold">{t('report.week')}</h3>
      <Alert text={error} />
      {!days && !error && <Skeleton />}
      {days && <>
        <div className="grid gap-3 sm:grid-cols-2">
          {TREND.map(([k, low]) => {
            const vals = days.map((d) => d.numbers[k].value)
            const known = vals.filter((v): v is number => v != null)
            const top = Math.max(1, ...known)
            const pick = (f: (...v: number[]) => number) => { const v = f(...known); return `${day(days[vals.indexOf(v)].date)} (${v})` }
            return (
              <figure key={k} className="card space-y-2">
                <figcaption className="font-semibold">{t(`report.names.${k}`)}</figcaption>
                <div className="flex h-28 items-end gap-0.5 border-b border-stone-300" aria-hidden>
                  {days.map((d, i) => (
                    <div key={d.date} className="flex h-full flex-1 items-end" title={`${day(d.date)}: ${n(vals[i])}`}>
                      {vals[i] != null && <div className="w-full rounded-t bg-brand-600" style={{ height: `${Math.max(2, (vals[i]! / top) * 100)}%` }} />}
                    </div>
                  ))}
                </div>
                <div className="flex gap-0.5 text-center text-xs text-stone-600" aria-hidden>
                  {days.map((d) => <span key={d.date} className="flex-1">{day(d.date).split(' ')[0]}</span>)}
                </div>
                <p className="text-sm text-stone-700">{new Set(known).size > 1
                  ? t('report.bestWorst', { best: pick(low ? Math.min : Math.max), worst: pick(low ? Math.max : Math.min) })
                  : t('report.flat')}</p>
              </figure>
            )
          })}
        </div>
        <WeekCleaners days={days} />
        <details className="card">
          <summary className="cursor-pointer font-semibold">{t('report.asTable')}</summary>
          <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={t('report.week')}>
            <table className="mt-2 w-full text-left">
              <thead><tr><th scope="col" className="p-2">{t('report.date')}</th>
                {TREND.map(([k]) => <th key={k} scope="col" className="p-2">{t(`report.names.${k}`)}</th>)}</tr></thead>
              <tbody>
                {days.map((d) => (
                  <tr key={d.date} className="border-t border-stone-200">
                    <th scope="row" className="p-2">{day(d.date)}</th>
                    {TREND.map(([k]) => <td key={k} className="p-2">{n(d.numbers[k].value)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </>}
    </div>
  )
}

/** Each cleaner's work over the 7 days: the daily rows added up, their share of all cleanings and their rework rate. */
function WeekCleaners({ days }: { days: Report[] }) {
  const { t } = useTranslation()
  const sum = new Map<string, { done: number; fails: number }>()
  for (const c of days.flatMap((d) => d.cleaners)) {
    const r = sum.get(c.name) ?? { done: 0, fails: 0 }
    sum.set(c.name, { done: r.done + c.cleanings_finished, fails: r.fails + c.inspections_failed })
  }
  const total = [...sum.values()].reduce((a, r) => a + r.done, 0)
  const pct = (a: number, b: number) => (b ? Math.round((1000 * a) / b) / 10 : t('report.empty'))
  return (
    <>
      <h4 className="font-bold">{t('report.weekCleaners')}</h4>
      {sum.size === 0 ? <p>{t('report.noWeekCleaners')}</p> : (
        <div className="card overflow-x-auto p-0" tabIndex={0} role="region" aria-label={t('report.weekCleaners')}>
          <table className="w-full text-left">
            <thead><tr>{['cleaner', 'finished', 'share', 'failed', 'rework'].map((h) => <th key={h} scope="col" className="p-3">{t(`report.${h}`)}</th>)}</tr></thead>
            <tbody>
              {[...sum].map(([name, r]) => (
                <tr key={name} className="border-t border-stone-200">
                  <th scope="row" className="p-3">{name}</th>
                  <td className="p-3">{r.done}</td>
                  <td className="p-3">{pct(r.done, total)}</td>
                  <td className="p-3">{r.fails}</td>
                  <td className="p-3">{pct(r.fails, r.done)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-sm text-stone-600">{t('report.weekCleanersHow')}</p>
    </>
  )
}
