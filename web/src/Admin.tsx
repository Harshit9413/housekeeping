import { useId, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import LostPart from './AdminLost'
import { setZone } from './dates'
import Profile from './Profile'
import QrPart from './QrCodes'
import { usePage } from './usePage'
import { Alert, big, Done, useAction, useLoad } from './ui'
import { money, type Prices } from './HotelShell'
import RoomsPart from './Rooms'
import RulesPart from './Rules'
import Users from './Users'
import ZonePick from './ZonePick'

type Hotel = { name: string; time_zone: string; pms_connected: boolean; lost_days: number; valuable_days: number; photo_keep_days: number | null; lost_item_hold_days: number | null; pms_writeback_as: string
  phone: string | null; address: string | null; email: string | null; check_in: string | null; check_out: string | null; messages_to: string | null }

const field = 'field'
const box = 'card space-y-3'

/** A whole number with its limits and a help line. unit = what stands before the number, like a currency sign. */
function NumberField({ label, help, unit, value, onChange, empty = false, max, example }: {
  label: string; help?: ReactNode; unit?: string; value: number | null; onChange: (v: number | null) => void; empty?: boolean; max: number; example: number
}) {
  const { t } = useTranslation()
  const id = useId()
  return (
    <div>
      <label htmlFor={id}>{label}</label>
      <div className="flex items-center gap-2">
        {unit && <span className="mt-1 min-w-6 text-lg font-semibold text-stone-700" aria-hidden>{unit}</span>}
        <input id={id} className={field} type="number" required={!empty} min={1} max={max} step={1} placeholder={t('ph.number', { n: example })} value={value ?? ''}
               aria-describedby={help ? `${id}-help` : undefined} onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))} />
      </div>
      {help && <p id={`${id}-help`} className="text-sm text-stone-700">{help}</p>}
    </div>
  )
}

/** A-01 setup only: hotel, users, rooms, readiness rules, checklist (view), lost and found (view). Every save writes an audit_log row. */
export default function Admin() {
  const { t } = useTranslation()
  const parts = ['hotel', 'website', 'users', 'rooms', 'rules', 'checklist', 'lost', 'qr', 'profile'] as const
  const [part, setPart] = usePage(parts)
  return (
    <div className="space-y-4">
      <nav aria-label={t('admin.nav')} className="flex flex-wrap gap-2">
        {parts.map((p) => (
          <button key={p} aria-pressed={part === p} onClick={() => setPart(p)}
                  className="chip">
            {t(p === 'profile' ? 'profile.title' : `admin.${p}.title`)}
          </button>
        ))}
      </nav>
      {part === 'hotel' && <HotelPart />}
      {part === 'website' && <WebsitePart />}
      {part === 'users' && <Users toProfile={() => setPart('profile')} />}
      {part === 'rooms' && <RoomsPart />}
      {part === 'rules' && <RulesPart />}
      {part === 'checklist' && <ChecklistPart />}
      {part === 'lost' && <LostPart />}
      {part === 'qr' && <QrPart toHotel={() => setPart('hotel')} />}
      {part === 'profile' && <Profile />}
    </div>
  )
}

function HotelPart() {
  const { t } = useTranslation()
  const { data, error } = useLoad<Hotel>('/admin/hotel', 600_000)
  // key: the form starts from the saved values once they arrive
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.hotel.title')}</h2>
      <Alert text={error} />
      {data && <HotelForm key={JSON.stringify(data)} saved={data} />}
    </section>
  )
}

function HotelForm({ saved }: { saved: Hotel }) {
  const { t } = useTranslation()
  const [h, setH] = useState(saved)
  const a = useAction()
  const set = (k: keyof Hotel, v: Hotel[keyof Hotel]) => setH({ ...h, [k]: v })
  return (
    <form className={`${box} max-w-xl`} onChange={a.clear} onSubmit={(e) => {
      e.preventDefault()
      a.run(async () => { await api('/admin/hotel', h); setZone(h.time_zone); return t('admin.saved') })
    }}>
      <label className="block">{t('admin.hotel.name')}
        <input className={field} required maxLength={120} placeholder={t('ph.hotel')} value={h.name} onChange={(e) => set('name', e.target.value)} /></label>
      <ZonePick value={h.time_zone} onChange={(z) => set('time_zone', z)} />
      <NumberField label={t('admin.hotel.photoDays')} help={t('admin.hotel.photoHelp')} max={3650} example={30} value={h.photo_keep_days} onChange={(v) => set('photo_keep_days', v)} />
      <NumberField label={t('admin.hotel.lostDays')} help={t('admin.hotel.lostHelp', { days: h.lost_days, valuable: h.valuable_days })} empty max={3650} example={90}
                   value={h.lost_item_hold_days} onChange={(v) => set('lost_item_hold_days', v)} />
      <div>
        <label htmlFor="pms">{t('admin.hotel.writeback')}</label>
        <select id="pms" className={field} aria-describedby="pms-help" value={h.pms_writeback_as} onChange={(e) => set('pms_writeback_as', e.target.value)}>
          <option value="inspected">{t('condition.inspected')}</option>
          <option value="clean">{t('condition.clean')}</option>
        </select>
        <p id="pms-help" className="text-sm text-stone-700">{t('admin.hotel.pmsHelp')} {!h.pms_connected && <b>{t('admin.hotel.pmsNone')}</b>}</p>
      </div>
      <fieldset className="space-y-3">
        <legend className="text-lg font-bold">{t('admin.hotel.contact')}</legend>
        <p>{t('admin.hotel.contactNote')}</p>
        {([['phone', 'tel', 30], ['address', 'text', 200], ['email', 'email', 120], ['check_in', 'time'], ['check_out', 'time'], ['messages_to', 'email', 120]] as const).map(([k, type, max]) => (
          <label key={k} className="block">{t(`admin.hotel.${k}`)}
            <input className={field} type={type} maxLength={max} pattern={k === 'phone' ? '\\+?[0-9][0-9 \\(\\)\\-]{4,28}' : undefined} title={k === 'phone' ? t('admin.hotel.phoneHint') : undefined}
                   placeholder={type === 'time' ? undefined : t(type === 'email' ? 'ph.email' : `ph.${k}`)} value={h[k] ?? ''} onChange={(e) => set(k, e.target.value || null)} /></label>
        ))}
      </fieldset>
      <Done text={a.msg} />
      <Alert text={a.err} />
      <button className={`${big} btn-primary`} aria-disabled={a.busy}>{t('admin.save')}</button>
    </form>
  )
}

function WebsitePart() {
  const { t } = useTranslation()
  const { data, error } = useLoad<AdminPrices>('/admin/website', 600_000)
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.website.title')}</h2>
      <Alert text={error} />
      {data && <WebsiteForm saved={data} /> /* no key: a later refresh must not wipe what is being typed */}
    </section>
  )
}

/** Prices, extras and the cancel rule of the hotel website. A booking already made keeps its own. */
const EXTRA = ['pickup', 'early_checkin'] as const
type AdminPrices = Prices & { last_pickup: number | null; last_early_checkin: number | null }
/** An extra that is off shows its last price again when it is turned on. */
const start = (p: AdminPrices) => ({ ...p, pickup: p.pickup ?? p.last_pickup, early_checkin: p.early_checkin ?? p.last_early_checkin })
const isOn = (p: Prices) => ({ pickup: p.pickup !== null, early_checkin: p.early_checkin !== null })
const currencyName = new Intl.DisplayNames('en', { type: 'currency' })
const sign = (currency: string) => money(0, currency).replace(/[\d\s]/g, '')

function WebsiteForm({ saved }: { saved: AdminPrices }) {
  const { t } = useTranslation()
  const [{ sample, ...p }, setP] = useState(() => start(saved))
  const [on, setOn] = useState(() => isOn(saved))
  const [currency, setCurrency] = useState(saved.currency) // the saved one
  const a = useAction()
  const price = (k: 'standard' | 'regular' | 'deluxe' | (typeof EXTRA)[number]) => (
    <NumberField key={k} label={t(`admin.website.${k}`)} unit={sign(p.currency)} max={1_000_000} example={1500} value={p[k]} onChange={(v) => setP({ ...p, sample, [k]: v })}
                 help={p[k] && Number.isInteger(p[k]) ? t('admin.website.preview', { price: money(p[k], p.currency) }) : undefined} />
  )
  return (
    <form className={`${box} max-w-xl`} onChange={a.clear} onSubmit={(e) => {
      e.preventDefault()
      a.run(async () => {
        const now = await api<AdminPrices>('/admin/website', { ...p, pickup: on.pickup ? p.pickup : null, early_checkin: on.early_checkin ? p.early_checkin : null })
        setP(start(now))
        setOn(isOn(now))
        setCurrency(now.currency)
        return t('admin.saved')
      })
    }}>
      {sample && <p className="font-bold">{t('admin.website.sample')}</p>}
      <label className="block">{t('admin.website.currency')}
        <select className={field} value={p.currency} onChange={(e) => setP({ ...p, sample, currency: e.target.value })}>
          {['INR', 'USD', 'EUR', 'GBP', 'AED'].map((c) => <option key={c} value={c}>{t('admin.website.currencyRow', { code: c, sign: sign(c), name: currencyName.of(c) })}</option>)}
        </select></label>
      <div role="status">{p.currency !== currency && <p className="rounded-xl border-l-4 border-amber-500 bg-amber-50 p-3 font-semibold text-amber-900"><span aria-hidden>⚠</span> {t('admin.website.notConverted')}</p>}</div>
      {(['standard', 'regular', 'deluxe'] as const).map(price)}
      {EXTRA.map((k) => (
        <div key={k} className="space-y-2">
          <label className="flex min-h-12 cursor-pointer items-center gap-3">
            <input type="checkbox" role="switch" className="h-6 w-6 accent-emerald-600" checked={on[k]} onChange={(e) => setOn({ ...on, [k]: e.target.checked })} />
            {t(`admin.website.offer_${k}`)} <b aria-hidden>{t(on[k] ? 'admin.website.on' : 'admin.website.off')}</b>
          </label>
          {on[k] && price(k)}
        </div>
      ))}
      <NumberField label={t('admin.website.free_cancel_days')} max={60} example={2} value={p.free_cancel_days} onChange={(v) => setP({ ...p, sample, free_cancel_days: v! })}
                   help={<>{p.free_cancel_days >= 1 && p.free_cancel_days <= 60 && Number.isInteger(p.free_cancel_days) && <span className="block font-semibold">{t('admin.website.cancelHelp', { count: p.free_cancel_days })}</span>}{t('admin.website.cancelLimits')}</>} />
      <p>{t('admin.website.note')}</p>
      <Done text={a.msg} />
      <Alert text={a.err} />
      <button className={`${big} btn-primary`} aria-disabled={a.busy}>{t('admin.save')}</button>
    </form>
  )
}

function ChecklistPart() {
  const { t } = useTranslation()
  const { data, error } = useLoad<{ id: string; must: boolean }[]>('/admin/checklist', 600_000)
  return (
    <section className="max-w-xl space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.checklist.title')}</h2>
      <p className="text-stone-700">{t('admin.checklist.note')}</p>
      <Alert text={error} />
      <ul className="divide-y divide-stone-200 border-y border-stone-200">
        {data?.map((i) => (
          <li key={i.id} className="py-3">
            {t(`checklist.${i.id}`)} · <span className="font-semibold">{t(i.must ? 'cleaner.must' : 'admin.checklist.optional')}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
