import { devices, expect, test, type Page } from '@playwright/test'
import { logIn, openSection } from './helpers'

// The owner's test: every role open at the same time, each in its own tab with its own login (like
// manager.localhost, desk.localhost, cleaner.localhost… on one computer). A change in one tab must show up in
// the others by itself (the screens refresh every 10 s), and nobody gets logged out. Own rooms, one per screen size.
const ROOM = { desktop: '201', phone: '202' }
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

test('all roles in their own tabs at once: checkout → rush → clean → pass → ready', async ({ browser }, info) => {
  test.setTimeout(180_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const { defaultBrowserType: _, ...device } = devices[info.project.name === 'phone' ? 'Pixel 7' : 'Desktop Chrome']
  const tab = async () => (await browser.newContext({ ...device, baseURL: info.project.use.baseURL })).newPage()
  const card = (p: Page) => p.getByRole('listitem').filter({ has: p.getByText(`Room ${n}`, { exact: true }) })
  const hello = (p: Page, person: string) => expect(p.getByRole('heading', { name: `Hello, ${person}` })).toBeFocused()

  // 1. Four tabs log in, one after another, and all stay logged in.
  const people = ['Manager A', 'Front Desk A', 'Supervisor A', 'Maintenance A1'] as const
  const [manager, desk, supervisor, maintenance] = await Promise.all(people.map(tab))
  for (const [i, p] of [manager, desk, supervisor, maintenance].entries()) {
    await logIn(p, people[i])
    await hello(p, people[i])
  }
  await expect(maintenance.getByRole('heading', { name: 'My repairs' })).toBeVisible()
  await openSection(manager, 'All rooms')
  await openSection(supervisor, 'Rooms to inspect')

  // 2. Manager tab: guest checked out; the worker gives the room to a cleaner.
  await card(manager).getByRole('button', { name: `Guest checked out, room ${n}` }).click()
  await expect(card(manager)).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  const cleanerName = (await card(manager).textContent())!.match(/Cleaner A\d+/)![0]

  // 3. Front desk tab, no reload: the room shows up as being worked on; rush it.
  await expect(card(desk)).toContainText('Given to a cleaner', { timeout: 15_000 })
  await desk.getByLabel('Reason for a rush').selectOption({ label: 'VIP arrival' })
  await card(desk).getByRole('button', { name: `Rush this room (${n})` }).click()
  await expect(card(desk)).toContainText('Rushed', { timeout: 15_000 })

  // 4. Cleaner tab (the phone link + PIN): open the room, Start, tick everything, Finish.
  const cleaner = await tab()
  await logIn(cleaner, cleanerName)
  await hello(cleaner, cleanerName)
  await cleaner.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) }).click({ timeout: 15_000 })
  await cleaner.getByRole('button', { name: 'Start' }).click()
  await expect(cleaner.getByRole('button', { name: 'Finish' })).toBeVisible()
  for (const box of await cleaner.getByRole('checkbox').all()) await box.check()
  await cleaner.getByRole('button', { name: 'Finish' }).click()
  await expect(said(cleaner)).toHaveText(`✓ Room ${n} sent for inspection.`)

  // 5. Supervisor tab, no reload: the room is waiting; pass it.
  await supervisor.getByRole('button', { name: `Pass room ${n}` }).click({ timeout: 15_000 })
  await expect(said(supervisor)).toContainText(`Room ${n} passed`)

  // 6. Manager tab, no reload: Ready, with the cleaner who did it.
  await expect(card(manager)).toContainText(`Ready · ${cleanerName}`, { timeout: 15_000 })
  await expect(card(manager)).toContainText('Vacant · Inspected')

  // 7. Nobody was logged out by the others.
  for (const p of [manager, desk, supervisor, maintenance, cleaner]) expect((await p.request.get('/api/v1/auth/me')).status()).toBe(200)
  for (const p of [manager, desk, supervisor, maintenance, cleaner]) await p.context().close()
})
