import QRCode from 'qrcode'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import Profile from './Profile'
import { usePage } from './usePage'
import { Alert, big, Done, Skeleton, useAction, useLoad } from './ui'
import { money, type Prices } from './HotelShell'
import ZonePick from './ZonePick'
import { day, fold, type Item } from './LostFound'

type Hotel = { name: string; time_zone: string; pms_connected: boolean; lost_days: number; valuable_days: number; photo_keep_days: number | null; lost_item_hold_days: number | null; pms_writeback_as: string
  phone: string | null; address: string | null; email: string | null; check_in: string | null; check_out: string | null; messages_to: string | null }
type User = { id: string; display_name: string; role: string; email: string | null; is_active: boolean; has_pin: boolean; locked: boolean; waiting: boolean }
type Room = { id: string; number: string; floor: number; room_type: string; occupancy: string; condition: string }
type Rules = { version: number; rules: Record<string, boolean> | null }

const WEB = ['manager', 'supervisor', 'front_desk', 'admin']
const NEW_WEB = WEB.filter((r) => r !== 'admin') // one admin per hotel; the server checks it again (api/admin.py)
const PHONE = ['staff', 'maintenance']
const ROOM_TYPES = ['standard', 'regular', 'deluxe'] // the names are the hotel website's: hotel.<type>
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
      {part === 'users' && <UsersPart />}
      {part === 'rooms' && <RoomsPart />}
      {part === 'rules' && <RulesPart />}
      {part === 'checklist' && <ChecklistPart />}
      {part === 'lost' && <LostPart />}
      {part === 'qr' && <QrPart />}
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
      a.run(async () => { await api('/admin/hotel', h); return t('admin.saved') })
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

function UsersPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<User[]>('/admin/users')
  const [name, setName] = useState('')
  const [role, setRole] = useState('staff')
  const [email, setEmail] = useState('')
  // The new login secret: shown once, only in this box, never saved in the browser.
  const [secret, setSecret] = useState<{ who: string; login: string; secret: string } | null>(null)
  const a = useAction()
  const web = WEB.includes(role)

  const add = () => a.run(async () => {
    const r = await api<{ login: string; secret: string }>('/admin/users', { display_name: name, role, email: web ? email : null })
    setSecret({ who: name, login: r.login, secret: r.secret })
    setName('')
    setEmail('')
    load()
    return t('admin.users.added', { name })
  })
  const change = (u: User, body: object, text: string, path = '') => a.run(async () => {
    setSecret(null)
    await api(`/admin/users/${u.id}${path}`, body)
    load()
    return text
  })
  const remove = (u: User) => {
    if (confirm(t('admin.users.deleteSure', { name: u.display_name }))) change(u, {}, t('admin.users.deleted', { name: u.display_name }), '/delete')
  }
  const resetPin = (u: User) => a.run(async () => {
    const pin = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1_000_000).padStart(6, '0')
    await api('/auth/pin-reset', { user_id: u.id, new_pin: pin })
    setSecret({ who: u.display_name, login: 'pin', secret: pin })
    load()
    return t('admin.users.pinReset', { name: u.display_name })
  })
  const resetPassword = (u: User) => a.run(async () => {
    const r = await api<{ login: string; secret: string }>(`/admin/users/${u.id}/password`, {})
    setSecret({ who: u.display_name, ...r })
    return t('admin.users.passwordReset', { name: u.display_name })
  })

  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.users.title')}</h2>
      {data?.some((u) => u.waiting) && (
        <section className={`${box} max-w-xl border-l-4 border-l-amber-500`}>
          <h3 className="text-lg font-bold">{t('admin.users.waiting')}</h3>
          <p>{t('admin.users.waitingNote')}</p>
          <ul className="space-y-4">
            {data.filter((u) => u.waiting).map((u) => (
              <li key={u.id}>
                <form className="space-y-2" onSubmit={(e) => {
                  e.preventDefault()
                  change(u, { role: new FormData(e.currentTarget).get('role'), is_active: true }, t('admin.users.approved', { name: u.display_name }))
                }}>
                  <p className="break-words"><b>{u.display_name}</b> · {u.email}</p>
                  <label className="block">{t('admin.users.roleOf', { name: u.display_name })}
                    <select className={field} name="role" required defaultValue="">
                      <option value="" disabled>{t('select')}</option>
                      {NEW_WEB.map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
                    </select></label>
                  <div className="flex flex-wrap gap-2">
                    <button className={`${big} btn-primary`} aria-disabled={a.busy}>{t('admin.users.approve', { name: u.display_name })}</button>
                    <button type="button" className={`${big} btn-ghost`} aria-disabled={a.busy}
                            onClick={() => change(u, { is_active: false }, t('admin.users.declined', { name: u.display_name }))}>
                      {t('admin.users.decline', { name: u.display_name })}</button>
                  </div>
                </form>
              </li>
            ))}
          </ul>
        </section>
      )}
      <form className={`${box} max-w-xl`} onSubmit={(e) => { e.preventDefault(); add() }}>
        <h3 className="text-lg font-bold">{t('admin.users.add')}</h3>
        <label className="block">{t('admin.users.name')}
          <input className={field} required maxLength={80} placeholder={t('ph.name')} value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label className="block">{t('admin.users.role')}
          <select className={field} value={role} onChange={(e) => setRole(e.target.value)}>
            {[...PHONE, ...NEW_WEB].map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
          </select></label>
        {web
          ? <label className="block">{t('login.email')}
              <input className={field} type="email" required placeholder={t('ph.email')} value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          : <p className="text-stone-700">{t('admin.users.phoneNote')}</p>}
        <button className={`${big} btn-primary`} aria-disabled={a.busy}>{t('admin.users.addButton')}</button>
      </form>
      <Done text={a.msg} />
      {secret && (
        <div className="max-w-xl animate-pop space-y-1 rounded-2xl border-2 border-amber-500 bg-amber-50 p-4 shadow-md" data-testid="secret">
          <p className="font-semibold">{t('admin.users.once', { name: secret.who })}</p>
          <p>{secret.login === 'pin' ? t('admin.users.pin') : t('admin.users.password', { email: secret.login })}</p>
          <p className="font-mono text-2xl font-bold">{secret.secret}</p>
          <button className={`${big} btn-ghost`} onClick={() => setSecret(null)}>{t('admin.users.hide')}</button>
        </div>
      )}
      <Alert text={error || a.err} />
      <ul className="stagger grid gap-3 md:grid-cols-2">
        {data?.filter((u) => !u.waiting).map((u) => {
          const group = WEB.includes(u.role) ? NEW_WEB : PHONE
          return (
            <li key={u.id} className={`${box} ${u.is_active ? 'border-l-4 border-l-emerald-500' : 'border-l-4 border-l-stone-400 bg-stone-100'}`}>
              <p className="text-lg font-bold">{u.display_name}</p>
              <p>{`${u.email ?? t('admin.users.phoneLogin')} · `}{t(u.is_active ? 'admin.users.on' : 'admin.users.off')}{u.locked && ` · ${t('admin.users.locked')}`}</p>
              {u.role === 'admin' ? <p>{t('admin.users.role')}: <b>{t('roles.admin')}</b></p> : (
                <label className="block">{t('admin.users.roleOf', { name: u.display_name })}
                  <select className={field} value={u.role} aria-disabled={a.busy}
                          onChange={(e) => change(u, { role: e.target.value }, t('admin.saved'))}>
                    {group.map((r) => <option key={r} value={r}>{t(`roles.${r}`)}</option>)}
                  </select></label>
              )}
              <div className="flex flex-wrap gap-2">
                <button className={`${big} btn-ghost`} aria-disabled={a.busy}
                        onClick={() => change(u, { is_active: !u.is_active }, t('admin.saved'))}>
                  {t(u.is_active ? 'admin.users.turnOff' : 'admin.users.turnOn', { name: u.display_name })}
                </button>
                {u.is_active && WEB.includes(u.role) && (
                  <button className={`${big} btn-ghost`} aria-disabled={a.busy} onClick={() => resetPassword(u)}>
                    {t('admin.users.resetPassword', { name: u.display_name })}
                  </button>
                )}
                {NEW_WEB.includes(u.role) && (
                  <button className={`${big} btn-stop`} aria-disabled={a.busy} onClick={() => remove(u)}>
                    {t('admin.users.delete', { name: u.display_name })}
                  </button>
                )}
                {PHONE.includes(u.role) && (
                  <button className={`${big} btn-ghost`} aria-disabled={a.busy} onClick={() => resetPin(u)}>
                    {t('admin.users.resetPin', { name: u.display_name })}
                  </button>
                )}
              </div>
              <details>
                <summary className="min-h-12 cursor-pointer content-center font-semibold">{t('admin.users.rename', { name: u.display_name })}</summary>
                <form className="space-y-2" onSubmit={(e) => {
                  e.preventDefault()
                  change(u, { display_name: new FormData(e.currentTarget).get('display_name') }, t('admin.saved'))
                }}>
                  <label className="block">{t('admin.users.newName', { name: u.display_name })}
                    <input className={field} name="display_name" required maxLength={80} placeholder={t('ph.name')} defaultValue={u.display_name} /></label>
                  <button className={`${big} btn-ghost`} aria-disabled={a.busy}>{t('admin.save')}</button>
                </form>
              </details>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function RoomsPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Room[]>('/admin/rooms')
  const [edit, setEdit] = useState<Room | null>(null)
  const blank = { number: '', floor: 1, room_type: 'standard' }
  const [r, setR] = useState(blank)
  const first = useRef<HTMLInputElement>(null)
  const a = useAction()

  const save = () => a.run(async () => {
    await api(edit ? `/admin/rooms/${edit.id}` : '/admin/rooms', r)
    setEdit(null)
    setR(blank)
    load()
    return t('admin.rooms.saved', { number: r.number.trim() })
  })
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.rooms.title')}</h2>
      <form className={`${box} max-w-xl`} onSubmit={(e) => { e.preventDefault(); save() }}>
        <h3 className="text-lg font-bold">{edit ? t('admin.rooms.edit', { number: edit.number }) : t('admin.rooms.add')}</h3>
        <label className="block">{t('admin.rooms.number')}
          <input ref={first} className={field} required inputMode="numeric" pattern="[1-9][0-9]{0,2}" title={t('admin.rooms.number')} placeholder={t('ph.room')} value={r.number}
                 onChange={(e) => { // a 4th digit is refused, never cut: a pasted 1205 must not become room 120
                   const number = e.target.value.replace(/\D/g, '')
                   if (number.length <= 3) setR({ ...r, number })
                 }} /></label>
        <label className="block">{t('admin.rooms.floor')}
          <input className={field} type="number" required min={0} max={25} placeholder={t('ph.number', { n: 1 })} value={r.floor}
                 onChange={(e) => setR({ ...r, floor: Number(e.target.value) })} /></label>
        <label className="block">{t('admin.rooms.type')}
          <select className={field} value={r.room_type} onChange={(e) => setR({ ...r, room_type: e.target.value })}>
            {ROOM_TYPES.map((x) => <option key={x} value={x}>{t(`hotel.${x}`)}</option>)}
          </select></label>
        <p className="text-stone-700">{t('admin.rooms.note')}</p>
        <div className="flex flex-wrap gap-2">
          <button className={`${big} btn-primary`} aria-disabled={a.busy}>{t('admin.save')}</button>
          {edit && <button type="button" className={`${big} btn-ghost`} onClick={() => { setEdit(null); setR(blank) }}>{t('admin.cancel')}</button>}
        </div>
      </form>
      <Done text={a.msg} />
      <Alert text={error || a.err} />
      <ul className="stagger grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data?.map((x) => (
          <li key={x.id} className={box}>
            <p className="text-lg font-bold">{t('room', { number: x.number })}</p>
            <p>{t('admin.rooms.line', { floor: x.floor, type: t(`hotel.${x.room_type}`, { defaultValue: x.room_type }) })}</p>
            <p>{t(`occupancy.${x.occupancy}`)} · {t(`condition.${x.condition}`)}</p>
            <button className={`${big} btn-ghost`} aria-label={t('admin.rooms.edit', { number: x.number })}
                    onClick={() => {
                      setEdit(x)
                      setR({ number: x.number, floor: x.floor, room_type: ROOM_TYPES.includes(x.room_type) ? x.room_type : 'standard' })
                      // The form is at the top of a long list: bring it into view, or the button seems to do nothing.
                      first.current?.focus({ preventScroll: true })
                      first.current?.scrollIntoView({ block: 'center' })
                    }}>
              {t('admin.rooms.editButton')}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

function RulesPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Rules>('/admin/rules', 600_000)
  const a = useAction()
  const now = { R2: data?.rules?.R2 ?? false, R3: data?.rules?.R3 ?? true }
  const flip = (k: 'R2' | 'R3') => a.run(async () => {
    const r = await api<Rules>('/admin/rules', { ...now, [k]: !now[k] })
    load()
    return t('admin.rules.saved', { version: r.version })
  })
  return (
    <section className="max-w-xl space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.rules.title')}</h2>
      <p>{t('admin.rules.version', { version: data?.version ?? 0 })}</p>
      <p className="text-stone-700">{t('admin.rules.always')}</p>
      <Done text={a.msg} />
      <Alert text={error || a.err} />
      {data && (['R2', 'R3'] as const).map((k) => (
        <div key={k} className={box}>
          <p className="font-bold">{t(`admin.rules.${k}`)}</p>
          <p>{t(now[k] ? 'admin.rules.on' : 'admin.rules.off')}</p>
          {k === 'R2' && <p className="text-stone-700">{t('admin.rules.R2note')}</p>}
          <button role="switch" aria-checked={now[k]} aria-disabled={a.busy} onClick={() => flip(k)}
                  className={`${big} ${now[k] ? 'btn-go' : 'btn-ghost'}`}>
            {t(now[k] ? 'admin.rules.turnOff' : 'admin.rules.turnOn', { rule: k })}
          </button>
        </div>
      ))}
    </section>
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
      <ul className="stagger space-y-2">
        {data?.map((i) => (
          <li key={i.id} className="card py-3">
            {t(`checklist.${i.id}`)} · <span className="font-semibold">{t(i.must ? 'cleaner.must' : 'admin.checklist.optional')}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}

type Change = { id: string; action: string; at: string; description: string; who: string; after: Record<string, unknown> | null; before: Record<string, unknown> | null }

/** Audit rows, loaded only when the fold is opened. Values are shown as plain text, never as HTML. */
function History({ path, label, name }: { path: string; label: string; name?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <details onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className={fold} aria-label={name}>{label}</summary>
      {open && <Changes path={path} all={!name} />}
    </details>
  )
}

function Changes({ path, all }: { path: string; all: boolean }) {
  const { t } = useTranslation()
  const { data, error } = useLoad<Change[]>(path, 60_000)
  const show = (v: unknown) => (v === null || v === undefined ? '—' : String(v))
  return (
    <div className="pt-2">
      <Alert text={error} />
      {!data && !error && <Skeleton />}
      {data?.length === 0 && <p>{t('admin.lost.noHistory')}</p>}
      <ol className="space-y-2">
        {data?.map((c) => (
          <li key={c.id} className="wrap-anywhere">
            <span className="font-semibold">{t(`admin.lost.actions.${c.action.replace('lost_item.', '')}`)}</span>
            {all && ` · ${c.description}`} · {c.who} · {new Date(c.at).toLocaleString()}
            {c.after && <span className="block text-sm text-stone-600">
              {Object.entries(c.after).map(([k, v]) => (c.before && k in c.before ? `${k}: ${show(c.before[k])} → ${show(v)}` : `${k}: ${show(v)}`)).join(' · ')}
            </span>}
          </li>
        ))}
      </ol>
    </div>
  )
}

/** Records, return requests and who changed what. The admin decides only a return a manager asked for (one-manager hotels). */
function LostPart() {
  const { t } = useTranslation()
  const [view, setView] = useState('held')
  const { data, error, load } = useLoad<Item[]>(`/lost-items?status=${view}`, 60_000)
  const act = useAction()
  const send = (path: string, ok: string) => act.run(async () => { await api(path, undefined, 'POST'); load(); return t(ok) })
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.lost.title')}</h2>
      <p className="text-stone-700">{t('admin.lost.note')}</p>
      <Alert text={error} />
      <Done text={act.msg} />
      <Alert text={act.err} />
      <History path="/lost-items/audit" label={t('admin.lost.all')} />
      <div role="group" aria-label={t('lost.show')} className="flex flex-wrap gap-2">
        {['held', 'returned', 'disposed'].map((v) => <button key={v} className="chip" aria-pressed={view === v} onClick={() => setView(v)}>{t(`lost.status.${v}`)}</button>)}
      </div>
      {!data && !error && <Skeleton />}
      {data?.length === 0 && <p>{t('lost.none')}</p>}
      <ul className="stagger grid gap-3 md:grid-cols-2">
        {data?.map((i) => (
          <li key={i.id} className={`${box} wrap-anywhere`}>
            <p className="font-bold">{i.valuable && `💎 ${t('lost.valuableBadge')} · `}{i.description}</p>
            <p>{t(`lost.categories.${i.category}`)} · {t('lost.where', { place: i.number ? t('room', { number: i.number }) : i.place })}</p>
            {i.storage_place && <p>{t('lost.keptAt', { place: i.storage_place })}</p>}
            {i.status === 'held' && <p>{t('lost.until', { date: day(i.hold_until) })}</p>}
            {i.return_requested_at && <p className="font-semibold">{t('admin.lost.asked', { date: new Date(i.return_requested_at).toLocaleString() })}</p>}
            {i.status === 'held' && i.return_requested_at && i.asked_by_manager && <div className="flex flex-wrap gap-2">
              <button className="btn btn-go btn-sm" aria-disabled={act.busy} aria-label={t('lost.approveItem', { item: i.description })}
                      onClick={() => send(`/lost-items/${i.id}/approve-return`, 'lost.approved')}>{t('lost.approve')}</button>
              <button className="btn btn-stop btn-sm" aria-disabled={act.busy} aria-label={t('lost.rejectItem', { item: i.description })}
                      onClick={() => send(`/lost-items/${i.id}/reject-return`, 'lost.rejected')}>{t('lost.reject')}</button>
            </div>}
            <History path={`/lost-items/audit?item_id=${i.id}`} label={t('admin.lost.history')} name={t('admin.lost.historyItem', { item: i.description })} />
          </li>
        ))}
      </ul>
    </section>
  )
}

type Qr = { room_id: string; number: string; token: string; accepting: boolean }

/** One QR sticker per room. The code is the page link with the room's secret after # (the browser never sends it). */
function QrImg({ r }: { r: Qr }) {
  const { t } = useTranslation()
  const [src, setSrc] = useState('')
  useEffect(() => { QRCode.toDataURL(`${location.origin}/guest/#${r.token}`, { width: 240, margin: 1 }).then(setSrc) }, [r.token])
  return src ? <img src={src} width={160} height={160} alt={t('admin.qr.alt', { number: r.number })} className="mx-auto" /> : <div className="skeleton h-40" />
}

function QrPart() {
  const { t } = useTranslation()
  const { data, error, load } = useLoad<Qr[]>('/admin/guest-qr', 600_000)
  const act = useAction()
  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.qr.title')}</h2>
      <p className="text-stone-700">{t('admin.qr.note')}</p>
      <Alert text={error || act.err} />
      <Done text={act.msg} />
      <button className="btn btn-primary" onClick={() => window.print()}>{t('admin.qr.print')}</button>
      {!data && !error && <Skeleton />}
      <ul className="qr-sheet grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {data?.map((r) => (
          <li key={r.room_id} className={`${box} text-center`}>
            <p className="text-xl font-extrabold">{t('room', { number: r.number })}</p>
            <QrImg r={r} />
            {!r.accepting && <p className="no-print text-sm font-semibold text-stone-700">{t('admin.qr.noGuest')}</p>}
            <a className="btn btn-ghost btn-sm no-print" href={`/guest/#${r.token}`} target="_blank" rel="noopener"
               aria-label={t('admin.qr.openLabel', { number: r.number })}>{t('admin.qr.open')}</a>
            <button className="btn btn-ghost btn-sm no-print" aria-disabled={act.busy} aria-label={t('admin.qr.renewLabel', { number: r.number })}
                    onClick={() => act.run(async () => { await api(`/admin/rooms/${r.room_id}/guest-token`, {}); load(); return t('admin.qr.renewed', { number: r.number }) })}>
              {t('admin.qr.renew')}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
