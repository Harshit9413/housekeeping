import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Bar } from './Overview'
import { Alert, Done, Hero, Skeleton, Stats, TINT, useAction, useLoad } from './ui'

/** Same list as LINEN_TYPES in db/linens.py. */
export const LINEN_TYPES = ['sheets', 'pillowcases', 'bath_towels', 'hand_towels', 'washcloths', 'bath_mats', 'duvet_covers']

type Row = { linen_type: string; current_stock_clean: number; current_stock_dirty: number; needed: number }

/** Linen and laundry stock for the supervisor and the manager: laundry washed, new linen added. */
export default function Linen() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Row[]>('/linens', 30_000)
  const sum = (f: (l: Row) => number) => data?.reduce((n, l) => n + f(l), 0)
  return (
    <section className="space-y-4" aria-labelledby="linen-title">
      <Hero id="linen-title" title={t('linen.title')} text={t('linen.hint')} scene="wash" tint="from-sky-950 to-cyan-900" />
      <Stats cards={[
        { key: 'low', icon: 'alert', label: t('linen.statLow'), n: sum((l) => Number(l.current_stock_clean < l.needed)), tint: TINT.bad },
        { key: 'enough', icon: 'inspect', label: t('linen.statEnough'), n: sum((l) => Number(l.current_stock_clean >= l.needed)), tint: TINT.good },
        { key: 'clean', icon: 'linen', label: t('linen.statClean'), n: sum((l) => l.current_stock_clean), tint: TINT.info },
        { key: 'dirty', icon: 'change', label: t('linen.statDirty'), n: sum((l) => l.current_stock_dirty), tint: TINT.warn },
      ]} />
      <Alert text={error} />
      {!data && !error && <Skeleton n={2} />}
      <ul className="stagger grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {data?.map((l) => <LinenCard key={l.linen_type} l={l} load={load} />)}
      </ul>
    </section>
  )
}

function LinenCard({ l, load }: { l: Row; load: () => void }) {
  const { t } = useTranslation()
  const [qty, setQty] = useState('1')
  const box = useRef<HTMLInputElement>(null)
  const act = useAction()
  const item = t(`linen.items.${l.linen_type}`)
  const low = l.current_stock_clean < l.needed
  const send = (what: 'washed' | 'restock') =>
    box.current!.reportValidity() && act.run(async () => {
      await api(`/linens/${what}`, { linen_type: l.linen_type, qty: Number(qty) })
      setQty('1')
      load()
      return t(`linen.${what}Done`, { item, n: qty })
    })

  return (
    <li className="card space-y-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-bold">{item}</h3>
        <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${low ? 'bg-rose-100 text-rose-900' : 'bg-emerald-100 text-emerald-900'}`}>
          {low ? `⚠ ${t('linen.low', { n: l.needed })}` : `✓ ${t('linen.ok', { n: l.needed })}`}
        </span>
      </div>
      <Bar part={Math.min(l.current_stock_clean, l.needed)} all={Math.max(l.needed, 1)} className={low ? 'bg-rose-700' : 'bg-emerald-700'} />
      <p className="text-slate-700">{t('linen.clean', { n: l.current_stock_clean })} · {t('linen.dirty', { n: l.current_stock_dirty })}</p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="w-20 text-sm font-semibold">{t('linen.qty')}
          <input ref={box} required className="field" type="number" min="1" max="200" placeholder={t('ph.number', { n: 10 })} aria-label={t('linen.qtyLabel', { item })} value={qty} onChange={(e) => setQty(e.target.value)} />
        </label>
        <button className="btn btn-go btn-sm flex-1 whitespace-nowrap" disabled={!l.current_stock_dirty} aria-disabled={act.busy} aria-label={t('linen.washedLabel', { item })} onClick={() => send('washed')}>{t('linen.washed')}</button>
        <button className="btn btn-ghost btn-sm flex-1 whitespace-nowrap" aria-disabled={act.busy} aria-label={t('linen.restockLabel', { item })} onClick={() => send('restock')}>{t('linen.restock')}</button>
      </div>
      {!l.current_stock_dirty && <p className="text-sm text-slate-700">{t('linen.nothingDirty')}</p>}
      <Alert text={act.err} />
      <Done text={act.msg} />
    </li>
  )
}
