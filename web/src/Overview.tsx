import { type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Alert, Icon, initials, inStay, Skeleton, stage, STAGE_BG, STAGE_ICON, STAGES, useLoad } from './ui'

type Room = { id: string; occupancy: string; condition: string; task_status: string | null; to_inspect: boolean }
type Linen = { linen_type: string; current_stock_clean: number; needed: number }
type Numbers = Record<string, { value: number | null; formula: string }>
type Person = { name: string; cleanings_finished: number; avg_cleaning_minutes: number | null; inspections_passed: number; inspections_failed: number }
export type Worker = { id: string; name: string; rooms: number; max_rooms: number; starts: string; ends: string }

export const Avatar = ({ name }: { name: string }) => (
  <span className="grid size-9 shrink-0 place-items-center rounded-full bg-brand-100 text-sm font-bold text-brand-800" aria-hidden>{initials(name)}</span>
)
/** A thin bar. The number always stands next to it as text. */
export const Bar = ({ part, all, className = 'bg-brand-500' }: { part: number; all: number; className?: string }) => (
  <span className="block h-2 w-full overflow-hidden rounded bg-slate-200" aria-hidden>
    <span className={`block h-full rounded ${className}`} style={{ width: `${Math.min(100, all ? (100 * part) / all : 0)}%` }} />
  </span>
)

function Panel({ title, link, onLink, children }: { title: string; link?: string; onLink?: () => void; children: ReactNode }) {
  return (
    <section className="card flex flex-col gap-4 p-5">
      <h2 className="heading text-lg font-bold">{title}</h2>
      <div className="flex-1 space-y-3">{children}</div>
      {link && <button className="min-h-12 cursor-pointer border-t border-slate-200 pt-2 text-left font-semibold text-brand-700 hover:underline" onClick={onLink}>{link} <span aria-hidden>→</span></button>}
    </section>
  )
}

/** The manager's first page. Every number comes from the same lists as the other sections; nothing is made up. */
export default function Overview({ data, error, go }: { data: { rooms: Room[] } | null; error: string; go: (key: string, show?: string) => void }) {
  const { t } = useTranslation()
  const repairs = useLoad<unknown[]>('/repairs')
  const fixed = useLoad<unknown[]>('/repairs/fixed')
  const linens = useLoad<Linen[]>('/linens')
  const team = useLoad<Worker[]>('/staff/workload')
  const report = useLoad<{ numbers: Numbers; cleaners: Person[] }>('/reports/daily', 60_000)
  const failed = error || repairs.error || fixed.error || linens.error || team.error || report.error
  if (!data) return failed ? <Alert text={failed} /> : <Skeleton n={4} />

  const { rooms } = data
  const staying = (o: string) => rooms.filter(inStay(o)).length
  const n = Object.fromEntries(STAGES.map((s) => [s, rooms.filter((r) => stage(r) === s).length])) as Record<(typeof STAGES)[number], number>
  const open = rooms.length - n.out
  const pct = (part: number, all: number) => t('dash.percent', { n: all ? Math.round((100 * part) / all) : 0 })
  const num = report.data?.numbers
  const ok = num?.inspections_passed?.value ?? 0
  const checks = ok + (num?.inspections_failed?.value ?? 0)
  const show = (k: string, unit = false) => { const v = num?.[k]?.value; return v == null ? t('report.empty') : unit ? t('dash.minutes', { n: v }) : v }

  const cards = [
    { key: 'stay', icon: 'rooms', n: staying('occupied'), tint: 'bg-emerald-100 text-emerald-800', to: 'rooms', show: 'occupied' },
    { key: 'departures', icon: 'out', n: staying('due_out'), tint: 'bg-orange-100 text-orange-800', to: 'rooms', show: 'due_out' },
    { key: 'arrivals', icon: 'in', n: staying('arrival_today'), tint: 'bg-sky-100 text-sky-800', to: 'rooms', show: 'arrival_today' },
    { key: 'out', icon: 'repairs', n: n.out, tint: 'bg-rose-100 text-rose-800', to: 'repairs' },
  ]

  return (
    <div className="space-y-5">
      {failed && <Alert text={failed} />}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map((c) => (
          <section key={c.key} className="card p-4 sm:p-5" data-stat={c.key}>
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
              <span className={`grid size-12 shrink-0 place-items-center rounded-xl ${c.tint}`}><Icon name={c.icon} /></span>
              <div>
                <h2 className="text-xs font-bold tracking-wide text-slate-600 uppercase">{t(`dash.${c.key}`)}</h2>
                <p className="font-display text-3xl font-extrabold text-slate-900">{c.n}</p>
              </div>
            </div>
            <button className="mt-3 min-h-12 w-full cursor-pointer border-t border-slate-200 pt-2 text-left text-sm font-semibold text-brand-700 hover:underline" onClick={() => go(c.to, c.show)}
              aria-label={`${t(`dash.${c.key}`)}: ${t(c.to === 'rooms' ? 'dash.viewRooms' : 'dash.viewIssues')}`}>
              {t(c.to === 'rooms' ? 'dash.viewRooms' : 'dash.viewIssues')} <span aria-hidden>→</span>
            </button>
          </section>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title={t('dash.cleaning')} link={t('dash.viewReport')} onLink={() => go('report')}>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <p><b className="font-display text-4xl font-extrabold text-slate-900">{pct(n.ready, open)}</b> <span className="block text-sm text-slate-600">{t('dash.ofReady', { n: n.ready, total: open })}</span></p>
            {team.data && (
              <div className="text-right">
                <span className="flex justify-end -space-x-2">{team.data.slice(0, 4).map((p) => <span key={p.id} className="rounded-full ring-2 ring-white" title={p.name}><Avatar name={p.name} /></span>)}</span>
                <span className="text-sm text-slate-600">{t('dash.people', { count: team.data.length })}</span>
              </div>
            )}
          </div>
          <div className="flex h-3 gap-0.5 overflow-hidden rounded" aria-hidden>
            {STAGES.filter((s) => n[s]).map((s) => <span key={s} className={STAGE_BG[s]} style={{ flexGrow: n[s] }} title={`${t(`stage.${s}`)}: ${n[s]}`} />)}
          </div>
          <ul className="divide-y divide-slate-100">
            {STAGES.map((s) => (
              <li key={s} className="flex items-center gap-2 py-1.5" data-stage={s}>
                <span className={`size-3 rounded-full ${STAGE_BG[s]}`} aria-hidden /><span aria-hidden>{STAGE_ICON[s]}</span>
                <span className="flex-1">{t(`stage.${s}`)}</span><b>{n[s]}</b><span className="w-12 text-right text-sm text-slate-600">{pct(n[s], rooms.length)}</span>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title={t('dash.issues')} link={t('dash.viewIssues')} onLink={() => go('repairs')}>
          {([['out', 'outText', n.out, 'border-rose-200 bg-rose-50'], ['openRepairs', 'openText', repairs.data?.length, 'border-amber-200 bg-amber-50'], ['fixed', 'fixedText', fixed.data?.length, 'border-emerald-200 bg-emerald-50']] as const).map(([k, text, count, tint]) => (
            <div key={k} className={`flex items-center justify-between gap-3 rounded-xl border p-4 ${tint}`}>
              <p><b className="block text-slate-900">{t(`dash.${k}`)}</b><span className="text-sm text-slate-700">{t(`dash.${text}`)}</span></p>
              <b className="font-display text-3xl font-extrabold text-slate-900">{count ?? t('report.empty')}</b>
            </div>
          ))}
        </Panel>

        <Panel title={t('dash.linen')} link={t('dash.viewLinen')} onLink={() => go('linen')}>
          {linens.data?.length === 0 && <p className="text-slate-600">{t('dash.linenEmpty')}</p>}
          <ul className="space-y-3">
            {linens.data?.map((l) => {
              const low = l.current_stock_clean < l.needed
              return (
                <li key={l.linen_type} className="space-y-1">
                  <p className="flex justify-between gap-2"><b className="text-slate-900">{t(`linen.items.${l.linen_type}`)}</b>
                    <span className={`rounded-full px-2 text-sm font-semibold ${low ? 'bg-rose-100 text-rose-900' : 'bg-emerald-100 text-emerald-900'}`}><span aria-hidden>{low ? '⚠ ' : '✓ '}</span>{t(low ? 'dash.linenLow' : 'dash.linenOk')}</span></p>
                  <Bar part={l.current_stock_clean} all={Math.max(l.needed, l.current_stock_clean)} className={low ? 'bg-rose-700' : undefined} />
                  <p className="text-sm text-slate-600">{t('dash.linenRow', { clean: l.current_stock_clean, need: l.needed })}</p>
                </li>
              )
            })}
          </ul>
        </Panel>

        <Panel title={t('dash.quality')} link={t('dash.viewReport')} onLink={() => go('report')}>
          <div className="flex items-center gap-4">
            <svg viewBox="0 0 36 36" className="size-24 shrink-0" aria-hidden>
              <circle cx="18" cy="18" r="15.9" fill="none" strokeWidth="3" className="stroke-slate-200" />
              {ok > 0 && <circle cx="18" cy="18" r="15.9" fill="none" strokeWidth="3" strokeLinecap="round" pathLength="100" strokeDasharray={`${(100 * ok) / checks} 100`} transform="rotate(-90 18 18)" className="stroke-brand-500" />}
              <text x="18" y="21" textAnchor="middle" className="fill-slate-900 text-[8px] font-bold">{report.data ? `${ok}/${checks}` : t('report.empty')}</text>
            </svg>
            <p className="font-semibold">{!report.data ? t('app.loading') : checks ? t('dash.qualityRing', { ok, count: checks }) : t('dash.noChecks')}</p>
          </div>
          <dl className="grid grid-cols-3 gap-2 text-center">
            {([['avg', 'avg_cleaning_minutes', true], ['toReady', 'checkout_to_ready_minutes', true], ['late', 'late_rooms', false]] as const).map(([label, k, unit]) => (
              <div key={k} className="flex flex-col-reverse justify-end rounded-xl bg-slate-50 p-2"><dt className="text-xs text-slate-600">{t(`dash.${label}`)}</dt><dd className="text-lg font-bold text-slate-900">{show(k, unit)}</dd></div>
            ))}
          </dl>
          {num?.pass_rate && <p className="text-sm text-slate-600">{t('report.how', { formula: num.pass_rate.formula })}</p>}
        </Panel>

        <Panel title={t('dash.staff')} link={t('dash.viewReport')} onLink={() => go('report')}>
          {report.data?.cleaners.length === 0 ? <p className="text-slate-600">{t('report.noCleaners')}</p> : report.data && (
            <table className="w-full text-left text-sm">
              <thead className="text-slate-600"><tr>{['cleaner', 'finished', 'avg', 'passed'].map((h) => <th key={h} scope="col" className="py-1 pr-2 font-semibold">{t(`report.${h}`)}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-100">
                {report.data.cleaners.map((p, i) => (
                  <tr key={i}><th scope="row" className="py-2 pr-2 font-semibold text-slate-900">{p.name}</th><td>{p.cleanings_finished}</td><td>{p.avg_cleaning_minutes ?? t('report.empty')}</td><td>{p.inspections_passed}/{p.inspections_passed + p.inspections_failed}</td></tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="text-sm text-slate-600">{t('report.cleanersHow')}</p>
        </Panel>

        <Panel title={t('dash.work')}>
          {team.data?.length === 0 && <p className="text-slate-600">{t('dash.nobody')}</p>}
          <ul className="space-y-4">
            {team.data?.map((p) => (
              <li key={p.id} className="flex items-center gap-3"><Avatar name={p.name} />
                <span className="min-w-0 flex-1 space-y-1"><span className="flex justify-between gap-2"><b className="truncate text-slate-900">{p.name}</b><span className="shrink-0 text-sm text-slate-600">{t('dash.rooms', { n: p.rooms, count: p.max_rooms })}</span></span>
                  <Bar part={p.rooms} all={p.max_rooms} /></span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>
    </div>
  )
}
