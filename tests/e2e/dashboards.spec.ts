import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// The three dashboards on the real app: manager numbers → supervisor gives rooms from the board and from the
// assign page → the cleaner sees them. Two own rooms per screen size.
const ROOMS = { desktop: ['105', '106'], phone: ['107', '108'] }

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  // No side scrolling.
  expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(0)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/dashboards-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

test('dashboards: manager numbers → supervisor gives rooms → cleaner sees them', async ({ browser }, info) => {
  test.setTimeout(120_000)
  const [first, second] = ROOMS[info.project.name as keyof typeof ROOMS]
  const tab = async (person: string) => {
    const page = await (await browser.newContext(info.project.use)).newPage()
    await logIn(page, person)
    return page
  }

  // 1. Manager: the dashboard opens first; its link opens the room list, where two guests check out.
  const manager = await tab('Manager A')
  await expect(manager.locator('[data-stat="stay"]')).toContainText(/\d+/)
  await expect(manager.locator('[data-stage]')).toHaveCount(6)
  await manager.locator('[data-stat="stay"]').getByRole('button').click()
  await expect(manager.getByRole('heading', { name: 'All rooms' })).toBeVisible()
  await manager.getByRole('button', { name: /^All \d/ }).click() // a guest who checks out leaves the "staying on" list
  for (const n of [first, second]) {
    const card = manager.getByRole('listitem').filter({ has: manager.getByText(`Room ${n}`, { exact: true }) })
    await card.getByRole('button', { name: `Guest checked out, room ${n}` }).click()
    await card.page().getByRole('button', { name: 'Check out', exact: true }).click()
    await expect(card).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 20_000 })
  }
  await openSection(manager, 'Dashboard')
  await expect(manager.locator('[data-stage="dirty"]')).toContainText(/[1-9]/)
  await shot(manager, info, '1-manager')

  // 2. Supervisor: the room board opens first; pick a room and give it to someone else.
  const supervisor = await tab('Supervisor A')
  const tile = supervisor.locator(`[data-tile="${first}"]`)
  await expect(tile).toContainText(first, { timeout: 15_000 })
  await shot(supervisor, info, '2-board')
  await supervisor.getByRole('button', { name: 'Assign staff' }).click()
  const bar = supervisor.getByRole('group', { name: 'Assign staff' })
  await expect(bar.getByRole('button', { name: 'Give rooms' })).toBeDisabled()
  await tile.getByRole('button').click()
  await expect(bar).toContainText('1 room selected')
  await bar.getByLabel('Give to').selectOption({ index: 1 })
  const name = (await bar.getByLabel('Give to').locator('option').nth(1).textContent())!.match(/Cleaner A\d+/)![0]
  await shot(supervisor, info, '3-pick')
  await bar.getByRole('button', { name: 'Give rooms' }).click()
  await expect(supervisor.getByText(`1 room given to ${name}.`)).toBeVisible()

  // 3. The assign page: pick the second room, pick the same person, give.
  await openSection(supervisor, 'Assign rooms')
  await supervisor.getByRole('button', { name: new RegExp(`\\b${second}\\b`) }).click()
  await supervisor.getByRole('button', { name: new RegExp(`${name}\\b`) }).last().click()
  await shot(supervisor, info, '4-assign')
  await supervisor.getByRole('button', { name: 'Give rooms' }).click()
  await expect(supervisor.getByText(`1 room given to ${name}.`)).toBeVisible()

  // 4. That cleaner has both rooms.
  const cleaner = await tab(name)
  for (const n of [first, second]) await expect(cleaner.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) })).toBeVisible({ timeout: 15_000 })
  await shot(cleaner, info, '5-cleaner')
})

test('the four list pages show their numbers and fit the screen', async ({ page }, info) => {
  await logIn(page, 'Manager A')
  for (const name of ['Guest requests', 'Open repairs', 'Lost and found', 'Linen and laundry']) {
    await openSection(page, name)
    await expect(page.getByRole('heading', { name }).first()).toBeVisible()
    await expect(page.locator('[data-stat]')).toHaveCount(4)
    for (const stat of await page.locator('[data-stat]').all()) await expect(stat).toContainText(/\d/)
    await shot(page, info, `page-${name.split(' ')[0].toLowerCase()}`)
  }
})

// Bug 34: each card's link shows exactly the rooms the card counts, also when there are none; refresh and Back keep it.
test('dashboard cards open the rooms they count', async ({ page }, info) => {
  // 2 staying on, 0 leaving, 1 coming; the rest is empty
  let stays = ['occupied', 'occupied', 'arrival_today']
  await page.route('**/api/v1/rooms', async (r) => {
    const real = await (await r.fetch()).json()
    await r.fulfill({ json: { ...real, rooms: real.rooms.map((x: object, i: number) => ({ ...x, occupancy: stays[i] ?? 'vacant' })) } })
  })
  await logIn(page, 'Manager A')
  const cards = page.getByRole('main').getByRole('listitem').filter({ has: page.getByText(/^Room \d+$/) })
  const chips = page.getByRole('group', { name: 'Show rooms' })
  for (const [key, show, label, n, none] of [['stay', 'occupied', 'Guests staying on', 2, ''], ['departures', 'due_out', 'Check-outs left', 0, 'No check-outs left today'], ['arrivals', 'arrival_today', 'Check-ins today', 1, '']] as const) {
    await openSection(page, 'Dashboard')
    const card = page.locator(`[data-stat="${key}"]`)
    await expect(card).toContainText(`${label}${n}`)
    await card.getByRole('button').click()
    for (const again of [async () => {}, () => page.reload(), async () => { await openSection(page, 'Lost and found'); await page.goBack() }]) {
      await again()
      await expect(page).toHaveURL(new RegExp(`/manager/rooms/?\\?show=${show}$`))
      await expect(chips.locator('[aria-pressed="true"]')).toHaveText(`${label} (${n})`)
      await expect(cards).toHaveCount(n)
      if (none) await expect(page.getByText(none)).toBeVisible()
    }
    await shot(page, info, `5-${key}`)
  }
  stays = ['arrival_today', 'arrival_today', 'arrival_today'] // the 10-second update
  await expect(cards).toHaveCount(3, { timeout: 15_000 })
  await expect(chips.locator('[aria-pressed="true"]')).toHaveText('Check-ins today (3)')
  await chips.getByRole('button', { name: /Dirty|Clean/ }).first().click()
  await expect(page).toHaveURL(/show=(dirty|clean)$/)
  await expect(chips.getByRole('button', { name: /Check-ins today/ })).toHaveCount(0)
  await chips.getByRole('button', { name: /^All \d/ }).click()
  await expect(page).toHaveURL(/\/manager\/rooms\/?$/)
  await expect(cards.nth(3)).toBeVisible()
  await page.goto('/manager/rooms/?show=castle') // nonsense in the address = all rooms
  await expect(chips.locator('[aria-pressed="true"]')).toHaveText(/^All/)
})
