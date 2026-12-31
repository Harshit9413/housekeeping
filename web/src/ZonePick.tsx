import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { useLoad } from './ui'

type Zone = { zone: string; country: string; offset: string }

/** "São_Paulo" and "sao paulo" are the same search. */
const plain = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').replaceAll('_', ' ').toLowerCase()
const names = new Intl.DisplayNames('en', { type: 'region' })

/** A time zone, found by city, country or UTC offset. What is typed is the value, so the form refuses anything that is not in the list (the server too). */
export default function ZonePick({ value, onChange }: { value: string; onChange: (zone: string) => void }) {
  const { t } = useTranslation()
  const { data } = useLoad<Zone[]>('/admin/zones', 600_000)
  const [saved, setSaved] = useState(value) // the last real choice: Escape goes back to it
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState(false) // opened without typing: every time zone shows
  const [at, setAt] = useState(0)
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const list = useRef<HTMLUListElement>(null)

  const all = useMemo(() => (data ?? []).map((z) => {
    const country = z.country ? names.of(z.country) ?? '' : ''
    const city = z.zone.split('/').pop()!
    return { ...z, country, exact: [plain(city), plain(country)], words: plain(`${city} ${country} ${z.zone} UTC${z.offset}`) }
  }), [data])
  const q = plain(value.trim())
  const rank = (z: (typeof all)[number]) => (z.exact.includes(q) ? 0 : z.exact.some((w) => w.startsWith(q)) ? 1 : 2) // India before Indiana
  const hits = !typed || !q ? all : all.filter((z) => z.words.includes(q)).sort((a, b) => rank(a) - rank(b))
  const now = all.find((z) => z.zone === value)
  const known = !data || !!now || value === saved

  useEffect(() => { input.current!.setCustomValidity(known ? '' : t('admin.hotel.zoneWrong')) }, [known, t])
  useEffect(() => { if (open) list.current?.scrollIntoView({ block: 'nearest' }) }, [open]) // low on a phone: bring the list into view
  useEffect(() => { if (open) list.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' }) }, [open, at, typed, value])

  const show = () => { if (!open) { setTyped(false); setAt(Math.max(0, all.findIndex((z) => z.zone === value))); setOpen(true) } }
  const choose = (zone: string) => { setSaved(zone); onChange(zone); setOpen(false) }
  const keys = (e: KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (!open) show()
      else if (hits.length) setAt((at + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length)
    } else if (e.key === 'Enter' && open) {
      e.preventDefault() // chooses, does not save the form
      if (hits[at]) choose(hits[at].zone)
    } else if (e.key === 'Escape' && open) {
      e.preventDefault()
      onChange(saved)
      setOpen(false)
    }
  }

  return (
    <div>
      <label htmlFor={id}>{t('admin.hotel.timeZone')}</label>
      <div className="relative">
      <input ref={input} id={id} className="field pr-10" required role="combobox" aria-expanded={open} aria-controls={`${id}-list`} aria-autocomplete="list" autoComplete="off"
        aria-activedescendant={open && hits[at] ? `${id}-${at}` : undefined} aria-describedby={`${id}-help`} placeholder={t('ph.zone')} value={value}
        onClick={show} onFocus={(e) => e.target.select()} onKeyDown={keys} onBlur={() => setOpen(false)}
        onChange={(e) => { onChange(e.target.value); setTyped(true); setAt(0); setOpen(true) }} />
      <span className="pointer-events-none absolute top-3 right-4 text-stone-600" aria-hidden>▾</span>
      {open && (
        <ul ref={list} id={`${id}-list`} role="listbox" aria-label={t('admin.hotel.timeZone')} onMouseDown={(e) => e.preventDefault() /* the field keeps the focus */}
            className="absolute inset-x-0 top-full mt-1 z-[5] max-h-60 scroll-mb-4 overflow-y-auto rounded-xl border-2 border-stone-200 bg-white shadow-lg">
          {hits.map((z, i) => (
            <li key={z.zone} id={`${id}-${i}`} role="option" aria-selected={i === at} onClick={() => choose(z.zone)}
                className={`flex min-h-12 cursor-pointer flex-wrap items-center justify-between gap-x-3 px-3 py-1 hover:bg-stone-100 ${i === at ? 'bg-brand-100 text-brand-900' : ''}`}>
              <span className="wrap-anywhere">{z.zone.replaceAll('_', ' ')}{z.country && <span className="block text-sm text-stone-700">{z.country}</span>}</span>
              <span className="text-sm tabular-nums">UTC{z.offset}</span>
            </li>
          ))}
          {!hits.length && <li role="option" aria-selected={false} aria-disabled className="p-3">{t('admin.hotel.zoneNone')}</li>}
        </ul>
      )}
      </div>
      <p id={`${id}-help`} className="text-sm text-stone-700">{now ? t('admin.hotel.zoneNow', { country: now.country || 'UTC', offset: now.offset }) : t('admin.hotel.zoneHelp')}</p>
    </div>
  )
}
