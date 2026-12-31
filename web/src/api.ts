export type Me = {
  user_id: string
  display_name: string
  role: string
  hotel_id: string
  hotel_name: string
  language: string
  time_zone: string
}

/** This tab's own login token, kept in sessionStorage: one tab never overwrites another tab's login. */
const TAB_TOKEN = 'hk_tab_token'

export function tabToken(): string | null {
  try {
    return sessionStorage.getItem(TAB_TOKEN)
  } catch {
    return null
  }
}

export function saveTabToken(token: string | null) {
  try {
    token ? sessionStorage.setItem(TAB_TOKEN, token) : sessionStorage.removeItem(TAB_TOKEN)
  } catch {}
}

/** Thrown with the server's error code (API_SPEC §1.2), or NETWORK / UNKNOWN. Screens turn it into words. */
export class ApiError extends Error {
  constructor(public code: string, public status = 0) {
    super(code)
  }
}

/** Sent when the server refuses this login while a page is open. App then checks it and asks for a new one. */
export const LOGIN_ENDED = 'hk-login-ended'

/** GET without a body, POST with JSON, PUT with a photo (a File / Blob is sent as it is); `method` overrides it (PATCH). */
export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const file = body instanceof Blob
  const headers: Record<string, string> = {}
  const token = tabToken()
  if (token) headers['X-HK-Session'] = token
  if (body !== undefined) headers['Content-Type'] = file ? body.type || 'image/jpeg' : 'application/json'
  let res: Response
  try {
    res = await fetch(`/api/v1${path}`, {
      method: method ?? (body === undefined ? 'GET' : file ? 'PUT' : 'POST'),
      headers,
      body: body === undefined ? undefined : file ? body : JSON.stringify(body),
      credentials: 'same-origin',
    })
  } catch {
    throw new ApiError('NETWORK')
  }
  const fresh = res.headers.get('X-HK-Session')
  if (fresh) saveTabToken(fresh)
  if (res.status === 204) return undefined as T
  if (res.ok && res.headers.get('Content-Type') === 'image/jpeg') return await res.blob() as T
  const data = await res.json().catch(() => null)
  if (res.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(LOGIN_ENDED))
  if (!res.ok) throw new ApiError(data?.code ?? 'UNKNOWN', res.status)
  if (data === null) throw new ApiError('UNKNOWN', res.status) // e.g. a hotel Wi-Fi page answering 200 with HTML
  return data as T
}

const KNOWN = ['INVALID_LOGIN', 'WRONG_PASSWORD', 'WEAK_PASSWORD', 'SAME_PASSWORD', 'INVALID_PIN', 'PIN_LOCKED', 'BAD_INPUT', 'FUTURE_DATE', 'NETWORK', 'NOT_FOUND', 'WRONG_STEP', 'CHECKLIST_OPEN', 'ALREADY_INSPECTED', 'ALREADY_VACANT', 'RESTOCK_OPEN',
  'NOTHING_TO_RUSH', 'ALREADY_RUSHED', 'NOT_RUSHED', 'BAD_TIME_ZONE', 'EMAIL_TAKEN', 'NOT_YOURSELF', 'ROLE_NEEDED', 'HAS_WORK', 'ONE_ADMIN', 'ADMIN_ROLE', 'ROLE_GROUP', 'ROOM_NUMBER_TAKEN', 'GUEST_IN_ROOM', 'ROOM_BOOKED', 'GUEST_EXPECTED', 'ROOM_HAS_HISTORY', 'TRY_AGAIN', 'WRONG_STATE', 'FORBIDDEN', 'CROSS_SITE',
  'PHOTOS_MISSING', 'REASON_NEEDED', 'BAD_PHOTO', 'TOO_BIG', 'SAME_PHOTO', 'TOO_MANY_PHOTOS',
  'ID_NOT_CHECKED', 'ALREADY_REQUESTED', 'NOT_REQUESTED', 'SAME_PERSON', 'TOO_EARLY', 'RETURN_WAITING', 'NO_ID_PHOTO', 'NOT_LOGGED_IN', 'NO_GUEST', 'ALREADY_ASKED', 'ALREADY_REPORTED', 'TOO_MANY', 'TOO_MANY_MESSAGES', 'NOT_ENOUGH_DIRTY', 'CANNOT_MOVE', 'NOT_ON_SHIFT', 'CLEANER_FULL', 'LOGIN_LOCKED', 'ALREADY_DONE', 'TOO_LATE', 'PRICE_CHANGED', 'TOO_MANY_GUESTS', 'ALREADY_SENT', 'ALREADY_BOOKED', 'ROOM_CLOSED', 'ROOM_NOT_EMPTY', 'MAIL_OFF', 'MOVE_REASON', 'LEAVES_SAFE', 'UNDO_TOO_LATE', 'NEW_GUEST', 'CLEANING_STARTED', 'DECLINED']

/** i18n key for an error; anything unexpected shows the plain "something went wrong". */
export const errorKey = (e: unknown) =>
  `errors.${e instanceof ApiError && KNOWN.includes(e.code) ? e.code : 'UNKNOWN'}`
