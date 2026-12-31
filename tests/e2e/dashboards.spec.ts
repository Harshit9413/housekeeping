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
  for (const n of [first, second]) {
    const card = manager.getByRole('listitem').filter({ has: manager.getByText(`Room ${n}`, { exact: true }) })
    await card.getByRole('button', { name: `Guest checked out, room ${n}` }).click()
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
