// Every staff page has its own address: /<role>/<page>, e.g. /manager/rooms. The keys are the menu's keys, first = the role's start page.
export const ROLE_PATH: Record<string, string> = { manager: 'manager', supervisor: 'supervisor', front_desk: 'front-desk', admin: 'admin', staff: 'cleaner', maintenance: 'maintenance' }
export const PAGES: Record<string, string[]> = {
  'manager': ['home', 'rooms', 'requests', 'repairs', 'linen', 'lost', 'report', 'profile'],
  'supervisor': ['board', 'assign', 'inspect', 'change', 'requests', 'repairs', 'linen', 'lost', 'report', 'profile'],
  'front-desk': ['rooms', 'requests', 'website', 'minibar', 'lost', 'profile'],
  'admin': ['hotel', 'website', 'users', 'rooms', 'rules', 'checklist', 'lost', 'qr', 'profile'],
  'cleaner': [],
  'maintenance': [],
}
const NAMES: Record<string, string> = { home: 'dashboard', requests: 'guest-requests', lost: 'lost-and-found', inspect: 'inspections', change: 'room-changes', report: 'daily-report', qr: 'qr-codes' }
export const slug = (key: string) => NAMES[key] ?? key
/** Is this address one of the role's own pages? */
export const isPageOf = (role: string, path: string) =>
  [`/${role}`, ...(PAGES[role] ?? []).map((k) => `/${role}/${slug(k)}`)].includes(path.replace(/\/$/, ''))
