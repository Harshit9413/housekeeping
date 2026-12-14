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

export async function api<T>(path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api/v1${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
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
  'NOTHING_TO_RUSH', 'ALREADY_RUSHED', 'BAD_TIME_ZONE', 'EMAIL_TAKEN', 'NOT_YOURSELF', 'ROLE_GROUP', 'ROOM_NUMBER_TAKEN', 'TRY_AGAIN', 'WRONG_STATE', 'FORBIDDEN', 'CROSS_SITE']

/** i18n key for an error; anything unexpected shows the plain "something went wrong". */
export const errorKey = (e: unknown) =>
  `errors.${e instanceof ApiError && KNOWN.includes(e.code) ? e.code : 'UNKNOWN'}`
