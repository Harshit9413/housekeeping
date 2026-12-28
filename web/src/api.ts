export type Me = {
  user_id: string
  display_name: string
  role: string
  hotel_id: string
  hotel_name: string
  language: string
}

/** Thrown with the server's error code (API_SPEC §1.2), or NETWORK / UNKNOWN. Screens turn it into words. */
export class ApiError extends Error {
  constructor(public code: string, public status = 0) {
    super(code)
  }
}

/** GET without a body, POST with JSON, PUT with a photo (a File / Blob is sent as it is); `method` overrides it (PATCH). */
export async function api<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const file = body instanceof Blob
  let res: Response
  try {
    res = await fetch(`/api/v1${path}`, {
      method: method ?? (body === undefined ? 'GET' : file ? 'PUT' : 'POST'),
      headers: body === undefined ? {} : { 'Content-Type': file ? body.type || 'image/jpeg' : 'application/json' },
      body: body === undefined ? undefined : file ? body : JSON.stringify(body),
      credentials: 'same-origin',
    })
  } catch {
    throw new ApiError('NETWORK')
  }
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(data?.code ?? 'UNKNOWN', res.status)
  if (data === null) throw new ApiError('UNKNOWN', res.status) // e.g. a hotel Wi-Fi page answering 200 with HTML
  return data as T
}

const KNOWN = ['INVALID_LOGIN', 'INVALID_PIN', 'PIN_LOCKED', 'BAD_INPUT', 'NETWORK', 'NOT_FOUND', 'WRONG_STEP', 'CHECKLIST_OPEN', 'ALREADY_INSPECTED', 'ALREADY_VACANT', 'RESTOCK_OPEN',
  'NOTHING_TO_RUSH', 'ALREADY_RUSHED', 'BAD_TIME_ZONE', 'EMAIL_TAKEN', 'NOT_YOURSELF', 'ROLE_GROUP', 'ROOM_NUMBER_TAKEN', 'TRY_AGAIN', 'WRONG_STATE', 'FORBIDDEN', 'CROSS_SITE',
  'PHOTOS_MISSING', 'REASON_NEEDED', 'BAD_PHOTO', 'TOO_BIG', 'SAME_PHOTO', 'TOO_MANY_PHOTOS',
  'ID_NOT_CHECKED', 'ALREADY_REQUESTED', 'NOT_REQUESTED', 'SAME_PERSON', 'TOO_EARLY', 'RETURN_WAITING', 'NO_ID_PHOTO', 'NOT_LOGGED_IN', 'NO_GUEST', 'ALREADY_ASKED', 'ALREADY_REPORTED', 'TOO_MANY', 'NOT_ENOUGH_DIRTY', 'CANNOT_MOVE', 'NOT_ON_SHIFT', 'CLEANER_FULL', 'LOGIN_LOCKED', 'ALREADY_DONE', 'TOO_LATE', 'PRICE_CHANGED', 'MAIL_OFF']

/** i18n key for an error; anything unexpected shows the plain "something went wrong". */
export const errorKey = (e: unknown) =>
  `errors.${e instanceof ApiError && KNOWN.includes(e.code) ? e.code : 'UNKNOWN'}`
