/** The one date format of the whole site: "29 Mar 2027, 3:34 PM", on the hotel's clock. Not for <input type="date">: the browser shows those. */
let zone: string | undefined // of the logged-in hotel; undefined = this browser's own

export const setZone = (z: string) => { zone = z }

// The parts are put together here: ready-made styles write "Sept", "pm" or "Mar 29" in some browsers.
const parts = (d: Date, timeZone: string | undefined) => Object.fromEntries(new Intl.DateTimeFormat('en-US',
  { day: 'numeric', month: 'short', year: 'numeric', weekday: 'short', hour: 'numeric', minute: '2-digit', hour12: true, timeZone }).formatToParts(d).map((p) => [p.type, p.value]))
/** "2027-03-29" is a day, not a moment: no time zone may move it. */
const read = (v: string | Date) => (typeof v === 'string' && v.length === 10 ? parts(new Date(`${v}T00:00Z`), 'UTC') : parts(new Date(v), zone))

/** 29 Mar 2027 */
export const date = (v: string | Date) => { const p = read(v); return `${p.day} ${p.month} ${p.year}` }
/** 29 Mar 2027, 3:34 PM */
export const dateTime = (v: string | Date) => { const p = read(v); return `${date(v)}, ${p.hour}:${p.minute} ${p.dayPeriod}` }
/** Mon: under the bars of the week chart, where a date does not fit. */
export const weekday = (v: string) => read(v).weekday
/** "15:34" from the server, already on the hotel's clock: 3:34 PM */
export const clock = (hm: string) => { const p = parts(new Date(`2000-01-01T${hm.slice(0, 5)}Z`), 'UTC'); return `${p.hour}:${p.minute} ${p.dayPeriod}` }
/** The hotel's day of a moment as 2027-03-29, to compare with a date field. */
export const hotelDay = (v: string) => new Date(v).toLocaleDateString('en-CA', { timeZone: zone })
