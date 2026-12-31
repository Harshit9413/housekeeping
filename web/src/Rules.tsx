import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Done, Popup, Skeleton, useAction, useLoad } from './ui'

const RULES = ['R2', 'R3'] as const // the names in the code and the database; the page shows words only
type Rule = (typeof RULES)[number]
type Rules = { version: number; rules: Record<Rule, boolean> | null }
type History = { more: boolean; items: { version: number; at: string; who: string | null; changes: { rule: Rule; on: boolean }[] }[] }

/** Admin > Readiness rules: two switches, the rules that are always on, and who changed what. Turning a rule off asks first. */
export default function RulesPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Rules>('/admin/rules')
  const [page, setPage] = useState(1)
  const history = useLoad<History>(`/admin/rules/history?page=${page}`)
  const [ask, setAsk] = useState<Rule | null>(null)
  const a = useAction()
  const now = { R2: data?.rules?.R2 ?? false, R3: data?.rules?.R3 ?? true }

  const save = async (rule: Rule, on: boolean) => {
    const ok = await a.run(async () => {
      await api('/admin/rules', { [rule]: on })
      await Promise.all([load(), history.load()])
      return t(on ? 'admin.rules.nowOn' : 'admin.rules.nowOff', { rule: t(`admin.rules.${rule}`) })
    })
    if (ok) { setAsk(null); setPage(1) }
  }

  return (
    <section className="max-w-2xl space-y-4">
      <h2 className="heading text-2xl font-extrabold">{t('admin.rules.title')}</h2>
      <Done text={a.msg} />
      <Alert text={error || (ask ? '' : a.err)} />
      {!data && !error && <Skeleton n={2} />}
      {data && !now.R3 && <p className="rounded-xl border-l-4 border-amber-600 bg-amber-50 p-3 font-semibold text-amber-950">⚠ {t('admin.rules.inspectionOff')}</p>}
      {data && RULES.map((k) => (
        <div key={k} className="card flex items-center justify-between gap-4">
          <div className="min-w-0">
            <p id={`rule-${k}`} className="font-bold">{t(`admin.rules.${k}`)}</p>
            <p id={`rule-${k}-help`} className="text-stone-700">{t(`admin.rules.${k}note`)}</p>
          </div>
          <button role="switch" aria-checked={now[k]} aria-labelledby={`rule-${k}`} aria-describedby={`rule-${k}-help`} aria-disabled={a.busy}
                  className="flex min-h-12 shrink-0 cursor-pointer items-center gap-2 rounded-lg px-1 font-bold"
                  onClick={() => { a.clear(); if (now[k]) setAsk(k); else save(k, true) }}>
            <span aria-hidden className="w-7 text-right">{t(now[k] ? 'admin.rules.on' : 'admin.rules.off')}</span>
            <span aria-hidden className={`flex h-8 w-14 items-center rounded-full border-2 p-0.5 transition ${now[k] ? 'justify-end border-brand-600 bg-brand-600' : 'justify-start border-stone-500 bg-stone-500'}`}>
              <span className="size-6 rounded-full bg-white shadow" /></span>
          </button>
        </div>
      ))}

      <section className="card space-y-2">
        <h3 className="heading text-lg font-bold">{t('admin.rules.alwaysTitle')}</h3>
        <ul className="divide-y divide-stone-200">
          {['left', 'cleaned', 'restocked', 'noProblem'].map((k) => (
            <li key={k} className="flex items-center justify-between gap-3 py-2">{t(`admin.rules.always.${k}`)}
              <span className="shrink-0 rounded-full bg-emerald-100 px-2.5 py-0.5 text-sm font-semibold text-emerald-900">{t('admin.rules.alwaysOn')}</span></li>
          ))}
        </ul>
      </section>

      <section className="card space-y-2">
        <h3 className="heading text-lg font-bold">{t('admin.rules.history')}</h3>
        <Alert text={history.error} />
        {!history.data && !history.error && <Skeleton n={1} />}
        {history.data?.items.length === 0 && <p>{t('admin.rules.noHistory')}</p>}
        <ol className="divide-y divide-stone-200">
          {history.data?.items.map((v) => (
            <li key={v.version} className="py-2 wrap-anywhere">
              {v.changes.length ? v.changes.map((c) => (
                <p key={c.rule}><b>{t(`admin.rules.${c.rule}`)}</b>: {t(c.on ? 'admin.rules.offToOn' : 'admin.rules.onToOff')}</p>
              )) : <p>{t('admin.rules.notRecorded')}</p>}
              <p className="text-sm text-stone-700">{new Date(v.at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })} · {v.who ?? t('admin.rules.whoNotRecorded')}</p>
            </li>
          ))}
        </ol>
        {(page > 1 || history.data?.more) && (
          <nav aria-label={t('admin.rules.historyPages')} className="flex flex-wrap gap-3">
            <button className="btn btn-ghost btn-sm" aria-disabled={page === 1} onClick={() => { if (page > 1) setPage(page - 1) }}>{t('admin.rules.newer')}</button>
            <button className="btn btn-ghost btn-sm" aria-disabled={!history.data?.more} onClick={() => { if (history.data?.more) setPage(page + 1) }}>{t('admin.rules.older')}</button>
          </nav>
        )}
      </section>

      {ask && (
        <Popup alert title={t('admin.rules.askTitle', { rule: t(`admin.rules.${ask}`) })} text={t(`admin.rules.${ask}ask`)} onClose={() => setAsk(null)}>
          <Alert text={a.err} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-ghost" onClick={() => setAsk(null)}>{t('admin.cancel')}</button>
            <button className="btn btn-primary" aria-disabled={a.busy} onClick={() => save(ask, false)}>{t('admin.rules.turnOff')}</button>
          </div>
        </Popup>
      )}
    </section>
  )
}
