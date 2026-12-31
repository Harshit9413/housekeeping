import QRCode from 'qrcode'
import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { useTranslation } from 'react-i18next'
import { api } from './api'
import { Alert, Popup, Skeleton, useAction, useLoad } from './ui'

type Qr = { room_id: string; number: string; floor: number; token: string; accepting: boolean }

/** The code is the page link with the room's secret after # (the browser never sends it). */
function QrImg({ r }: { r: Qr }) {
  const { t } = useTranslation()
  const [img, setImg] = useState({ token: '', src: '' })
  useEffect(() => {
    let gone = false
    QRCode.toDataURL(`${location.origin}/guest/#${r.token}`, { width: 240, margin: 1 }).then((src) => { if (!gone) setImg({ token: r.token, src }) })
    return () => { gone = true }
  }, [r.token])
  // an old picture is never shown (or printed) for a new code
  return img.token === r.token ? <img src={img.src} width={160} height={160} alt={t('admin.qr.alt', { number: r.number })} className="mx-auto" /> : <div className="skeleton h-40" />
}

/** One QR card per room, to print and put in the room. */
export default function QrPart({ toHotel }: { toHotel: () => void }) {
  const { t } = useTranslation()
  const { data, error } = useLoad<Qr[]>('/admin/guest-qr', 600_000)
  const hotel = useLoad<{ name: string; phone: string | null }>('/admin/hotel', 600_000)
  const [fresh, setFresh] = useState<Record<string, string>>({}) // room id -> the new code made here
  const [q, setQ] = useState('')
  const [floor, setFloor] = useState('')
  const [only, setOnly] = useState('') // the one room to print; empty = every card on the page
  const [ask, setAsk] = useState<{ room: Qr; done: boolean } | null>(null) // first the warning, then "print it now?"
  const act = useAction()
  const all = data?.map((r) => ({ ...r, token: fresh[r.room_id] ?? r.token })) ?? []
  const shown = all.filter((r) => r.number.toLowerCase().includes(q.trim().toLowerCase()) && (!floor || String(r.floor) === floor))
  const filtered = !!(q.trim() || floor)

  function print(id = '') {
    flushSync(() => { setAsk(null); setOnly(id) }) // on the page before the print window reads it
    addEventListener('afterprint', () => setOnly(''), { once: true })
    window.print()
  }
  const renew = (room: Qr) => act.run(async () => {
    const { token } = await api<{ token: string }>(`/admin/rooms/${room.room_id}/guest-token`, {})
    setFresh((f) => ({ ...f, [room.room_id]: token }))
    setAsk({ room, done: true })
    return ''
  })

  return (
    <section className="space-y-3">
      <h2 className="heading text-2xl font-extrabold">{t('admin.qr.title')}</h2>
      <p className="text-stone-700">{t('admin.qr.note')}</p>
      <Alert text={error || hotel.error || (ask ? '' : act.err)} />
      {hotel.data && !hotel.data.phone && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border-l-4 border-amber-600 bg-amber-50 p-3 text-amber-950">
          <p className="font-semibold"><span aria-hidden>⚠</span> {t('admin.qr.noPhone')}</p>
          <button className="btn btn-ghost btn-sm" onClick={toHotel}>{t('admin.qr.addPhone')}</button>
        </div>
      )}
      <div className="card grid items-end gap-3 sm:grid-cols-3">
        <label className="block font-semibold">{t('admin.rooms.search')}
          <input type="search" inputMode="numeric" className="field font-normal" placeholder={t('ph.searchDesk')} value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <label className="block font-semibold">{t('admin.rooms.floorFilter')}
          <select className="field font-normal" value={floor} onChange={(e) => setFloor(e.target.value)}>
            <option value="">{t('admin.rooms.allFloors')}</option>
            {[...new Set(all.map((r) => r.floor))].map((f) => <option key={f} value={f}>{f === 0 ? t('admin.rooms.ground') : t('rooms.floor', { floor: f })}</option>)}
          </select></label>
        {hotel.data && shown.length > 0 && <button className="btn btn-primary" onClick={() => print()}>{filtered ? t('admin.qr.printShown', { count: shown.length }) : t('admin.qr.printAll')}</button>}
      </div>
      {!data && !error && <Skeleton />}
      <p role="status" className={data && !shown.length ? '' : 'sr-only'}>{data && !shown.length ? t('admin.rooms.none') : ''}</p>
      <ul className="qr-sheet grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {hotel.data && shown.map((r) => (
          <li key={r.room_id} className={`card flex flex-col items-center gap-2 text-center ${only && only !== r.room_id ? 'print:hidden' : ''}`}>
            <p className="font-semibold wrap-anywhere">{hotel.data!.name}</p>
            <p className="text-xl font-extrabold">{t('room', { number: r.number })}</p>
            <QrImg r={r} />
            <p className="text-sm">{t('admin.qr.scan')}</p>
            {!r.accepting && <p className="no-print text-sm font-semibold text-stone-700">{t('admin.qr.noGuest')}</p>}
            <button className="btn btn-ghost btn-sm no-print mt-auto" aria-label={t('admin.qr.printLabel', { number: r.number })} onClick={() => print(r.room_id)}>{t('admin.qr.print')}</button>
            {/* opener: the new tab gets this tab's login, so the guest page can ask the server if an admin is looking */}
            <a className="btn btn-ghost btn-sm no-print" href={`/guest/?from=qr#${r.token}`} target="_blank" rel="opener"
               aria-label={t('admin.qr.openLabel', { number: r.number })}>{t('admin.qr.open')}</a>
            <button className="btn btn-ghost btn-sm no-print" aria-label={t('admin.qr.renewLabel', { number: r.number })}
                    onClick={() => { act.clear(); setAsk({ room: r, done: false }) }}>{t('admin.qr.renew')}</button>
          </li>
        ))}
      </ul>
      {ask && !ask.done && (
        <Popup alert title={t('admin.qr.askTitle', { number: ask.room.number })} text={t('admin.qr.askText')} onClose={() => setAsk(null)}>
          <Alert text={act.err} />
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-ghost" onClick={() => setAsk(null)}>{t('admin.cancel')}</button>
            <button className="btn btn-stop" aria-disabled={act.busy} onClick={() => renew(ask.room)}>{t('admin.qr.askGo')}</button>
          </div>
        </Popup>
      )}
      {ask?.done && (
        <Popup key="done" title={t('admin.qr.doneTitle', { number: ask.room.number })} text={t('admin.qr.doneText')} onClose={() => setAsk(null)}>
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-primary" onClick={() => print(ask.room.room_id)}>{t('admin.qr.printLabel', { number: ask.room.number })}</button>
            <button className="btn btn-ghost" onClick={() => setAsk(null)}>{t('admin.qr.later')}</button>
          </div>
        </Popup>
      )}
    </section>
  )
}
