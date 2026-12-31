import { devices, expect, test, type Page } from '@playwright/test'
import { find, logIn, logOut, openSection } from './helpers'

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
  await card(manager).page().getByRole('button', { name: 'Check out', exact: true }).click()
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
  await expect(card(manager)).toContainText('Vacant · Ready')

  // 7. Nobody was logged out by the others.
  for (const p of [manager, desk, supervisor, maintenance, cleaner]) expect((await p.request.get('/api/v1/auth/me')).status()).toBe(200)
  for (const p of [manager, desk, supervisor, maintenance, cleaner]) await p.context().close()
})

test('two tabs of one browser keep their own logins at once', async ({ browser }, info) => {
  test.setTimeout(120_000)
  const { defaultBrowserType: _, ...device } = devices[info.project.name === 'phone' ? 'Pixel 7' : 'Desktop Chrome']
  const context = await browser.newContext({ ...device, baseURL: info.project.use.baseURL })
  const manager = await context.newPage()
  const admin = await context.newPage()
  const hello = (p: Page, person: string) => expect(p.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()

  // Both tabs show the login first: a tab opened after a login starts as that person (the shared cookie).
  await admin.goto('/login')
  await expect(admin.getByRole('heading', { name: 'Log in' })).toBeFocused()
  await logIn(manager, 'Manager A')
  await hello(manager, 'Manager A')
  const { login, secret } = find('Admin A')
  await admin.getByLabel('Email').fill(login)
  await admin.getByLabel('Password').fill(secret)
  await admin.getByRole('button', { name: 'Log in', exact: true }).click()
  await hello(admin, 'Admin A')

  // The admin tab overwrote the shared cookie; the manager tab stays Manager A through its own tab token.
  await manager.reload()
  await hello(manager, 'Manager A')
  await hello(admin, 'Admin A')

  await context.close()
})

test('a tab with an old login uses the browser\'s newer one: no second login on any management address', async ({ browser }, info) => {
  test.setTimeout(120_000)
  const { defaultBrowserType: _, ...device } = devices[info.project.name === 'phone' ? 'Pixel 7' : 'Desktop Chrome']
  const context = await browser.newContext({ ...device, baseURL: info.project.use.baseURL })
  const [old, other] = [await context.newPage(), await context.newPage()]
  const hello = (p: Page) => expect(p.getByRole('heading', { name: 'Hello, Manager A' })).toBeVisible()
  await logIn(old, 'Manager A')
  await hello(old)
  await other.goto('/manager/linen') // a new tab: already logged in, and on the page that was asked for
  await hello(other)
  await expect(other).toHaveURL(/\/manager\/linen$/)
  await logOut(other) // ends every login of this person, the old tab's too
  await old.goto('/manager/rooms')
  await expect(old.getByRole('heading', { name: 'Log in' })).toBeFocused() // really logged out: a login is needed
  await logIn(other, 'Manager A')
  await hello(other)
  for (const path of ['/manager/rooms', '/manager/repairs', '/manager/profile']) {
    await old.goto(path)
    await hello(old)
    await expect(old).toHaveURL(new RegExp(`${path}$`))
  }
  await context.close()
})
