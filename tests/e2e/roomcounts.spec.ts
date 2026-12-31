import { devices, expect, test, type Page } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Bugs 38 and 39: every screen counts the rooms by the same rule while a room is cleaned, and a rush can be taken off again.
// Own rooms, two per screen size. Each person on their own device.
const ROOMS = { desktop: ['304', '305'], phone: ['306', '307'] }

test('counts are the same on every screen; a removed rush puts the room back', async ({ browser }, info) => {
  test.setTimeout(240_000)
  const [first, second] = ROOMS[info.project.name as keyof typeof ROOMS]
  const { defaultBrowserType: _, ...device } = devices[info.project.name === 'phone' ? 'Pixel 7' : 'Desktop Chrome']
  const open = async (person: string) => {
    const p = await (await browser.newContext({ ...device, baseURL: info.project.use.baseURL })).newPage()
    await logIn(p, person)
    await expect(p.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()
    return p
  }
  const card = (p: Page, n: string) => p.getByRole('listitem').filter({ has: p.getByText(`Room ${n}`, { exact: true }) })
  const [home, rooms, desk, board, admin] = [await open('Manager A'), await open('Manager A'), await open('Front Desk A'), await open('Supervisor A'), await open('Admin A')]
  await admin.goto('/admin/rooms')
  /** Bug 65: the same status word for every role. */
  const says = async (word: string) => {
    for (const p of [rooms, desk, admin]) await expect(card(p, second)).toContainText(word, { timeout: 15_000 })
    await expect(board.locator(`[data-tile="${second}"]`)).toContainText(word, { timeout: 15_000 })
  }
  await openSection(rooms, 'All rooms')
  await openSection(board, 'Room board')

  for (const n of [first, second]) {
    await card(rooms, n).getByRole('button', { name: `Guest checked out, room ${n}` }).click()
    await card(rooms, n).page().getByRole('button', { name: 'Check out', exact: true }).click()
    await expect(card(rooms, n)).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  }
  // Both rooms to one cleaner, so the order of the list can be seen.
  type R = { number: string; task_id: string; staff_id: string; cleaner: string }
  const all = (await (await board.request.get('/api/v1/rooms')).json()).rooms as R[]
  const [a, b] = [first, second].map((n) => all.find((r) => r.number === n)!)
  if (a.staff_id !== b.staff_id) expect((await board.request.post('/api/v1/tasks/assign', { data: { task_ids: [b.task_id], staff_id: a.staff_id } })).status()).toBe(204)

  // [all, dirty, being cleaned, clean not checked, clean, ready, out] on each screen
  const numbers = async (p: Page, sel: string) => (await p.locator(sel).allTextContents()).map((x) => Number(x.match(/(\d+)\D*$/)![1]))
  const chips = 'main [role="group"][aria-label="Show rooms"] button.chip'
  const same = async () => {
    let got: number[][] = []
    await expect.poll(async () => {
      got = [await numbers(rooms, chips), await numbers(desk, chips)].map(([, ...steps]) => steps)
      got.push(await numbers(home, '[data-stage] b'), await numbers(board, 'main ul[aria-label="Colours"] li b'))
      return got.length === 4 && got.every((g) => g.length === 6 && g.join() === got[0].join())
    }, { timeout: 30_000, message: 'the same six numbers on four screens' }).toBe(true)
    for (const p of [rooms, desk]) { const [total, ...steps] = await numbers(p, chips); expect(steps.reduce((x, y) => x + y)).toBe(total) }
    return got[0]
  }
  const before = await same()
  await says('Dirty')

  // Rush the second room and take it off again.
  const cleaner = await open(a.cleaner)
  const list = async () => (await cleaner.getByRole('button', { name: /^Room \d+/ }).allTextContents()).map((x) => x.match(/Room (\d+)/)![1])
  await expect.poll(async () => (await list()).filter((n) => [first, second].includes(n)), { timeout: 15_000 }).toEqual([first, second])
  const order = await list()
  await card(desk, second).getByRole('button', { name: `Rush this room (${second})` }).click()
  await expect(card(desk, second)).toContainText('Rushed', { timeout: 15_000 })
  await expect.poll(async () => (await list())[0], { timeout: 15_000 }).toBe(second)
  await expect(card(rooms, second).getByRole('button', { name: `Remove rush (room ${second})` })).toBeVisible({ timeout: 15_000 }) // the manager too
  await noSeriousAxe(desk)
  if (process.env.HK_E2E_SHOTS) await card(desk, second).screenshot({ path: `${process.env.HK_E2E_SHOTS}/rush-${info.project.name}.png` })
  await card(desk, second).getByRole('button', { name: `Remove rush (room ${second})` }).click()
  await expect(desk.getByRole('status').filter({ hasText: /\S/ })).toContainText(`Room ${second}: rush removed.`)
  await expect(card(desk, second)).not.toContainText('Rushed', { timeout: 15_000 })
  await expect(card(desk, second).getByRole('button', { name: `Rush this room (${second})` })).toBeVisible()
  await expect.poll(list, { timeout: 15_000 }).toEqual(order)

  // Start: one Dirty less, one Being cleaned more. Finish: Being cleaned as before, one Clean, not checked more.
  await cleaner.getByRole('button', { name: new RegExp(`^Room ${second}\\b`) }).click()
  await cleaner.getByRole('button', { name: 'Start' }).click()
  await expect(cleaner.getByRole('button', { name: 'Finish' })).toBeVisible()
  await expect(card(rooms, second)).toContainText('Vacant · Being cleaned', { timeout: 15_000 })
  expect(await same()).toEqual([before[0] - 1, before[1] + 1, ...before.slice(2)])
  await says('Being cleaned')
  for (const p of [rooms, desk]) {
    await p.locator(chips).filter({ hasText: 'Being cleaned' }).click()
    await expect(card(p, second)).toBeVisible()
    await expect(card(p, first)).toHaveCount(0)
    if (process.env.HK_E2E_SHOTS) await p.screenshot({ path: `${process.env.HK_E2E_SHOTS}/cleaned-${p === desk ? 'desk' : 'manager'}-${info.project.name}.png` })
    await p.locator(chips).filter({ hasText: 'Dirty' }).click()
    await expect(card(p, first)).toBeVisible()
    await expect(card(p, second)).toHaveCount(0)
    await p.locator(chips).first().click()
  }
  for (const box of await cleaner.getByRole('checkbox').all()) await box.check()
  await cleaner.getByRole('button', { name: 'Finish' }).click()
  await expect(card(rooms, second)).toContainText('Vacant · Clean', { timeout: 15_000 })
  expect(await same()).toEqual([before[0] - 1, before[1], before[2] + 1, ...before.slice(3)])
  await says('Clean, not checked')
  const list2 = await (await board.request.get('/api/v1/inspections')).json() as { id: string; number: string }[]
  expect((await board.request.post(`/api/v1/tasks/${list2.find((r) => r.number === second)!.id}/pass`, { data: {} })).status()).toBe(204)
  await says('Ready')
  for (const p of [home, rooms, desk, board, admin, cleaner]) await p.context().close()
})
