import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Step 2: Do not disturb on the real app, real database and real worker, at desktop and phone size.
// Supervisor: occupied room needs cleaning → a cleaner gets it → the guest says no, cleaner taps Do not disturb →
// the room leaves the cleaner's list → the manager removes the flag → the room is given to a cleaner again.
// Own rooms (occupied in the seed, not used by any other spec), one per screen size.
const ROOM = { desktop: '112', phone: '113' }

const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/dnd-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

async function logOut(page: Page) {
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page.getByRole('heading', { name: /Who are you\?|Log in/ })).toBeFocused()
  await page.evaluate(() => localStorage.clear())
}

test('cleaner sets Do not disturb, manager removes it, room is given out again', async ({ page }, info) => {
  test.setTimeout(180_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const row = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })

  // 1. Supervisor: the occupied room needs cleaning (a stay-over clean).
  await logIn(page, 'Supervisor A')
  await openSection(page, 'Change a room')
  await expect(row).toContainText('Clean')
  await page.getByLabel(`New state for room ${n}`).selectOption('needs_cleaning')
  await page.getByRole('button', { name: `Change room ${n}` }).click()
  await expect(said(page)).toContainText(`Room ${n}`)
  await logOut(page)

  // 2. Manager: which cleaner got it (agent #1 picks the freest one, so read it, never guess).
  await logIn(page, 'Manager A')
  await openSection(page, 'All rooms')
  await expect(row).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 20_000 })
  const cleaner = (await row.textContent())!.match(/Cleaner A\d+/)![0]
  await logOut(page)

  // 3. Cleaner: opens the room, the guest says no → Do not disturb. The room leaves the list.
  await logIn(page, cleaner)
  const card = page.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) })
  await expect(card).toBeVisible({ timeout: 15_000 })
  await card.click()
  await expect(page.getByRole('heading', { name: 'Guest said no?' })).toBeVisible()
  await shot(page, info, '1-cleaner-room')
  await page.getByRole('button', { name: 'Do not disturb' }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: Do not disturb sent to your supervisor.`)
  await expect(page.getByRole('heading', { name: 'My rooms' })).toBeFocused()
  await expect(card).toHaveCount(0, { timeout: 20_000 })  // the worker takes the room back; the list reloads every 10 s
  await shot(page, info, '2-cleaner-after')
  await logOut(page)

  // 4. Manager: sees the flag, removes it; the worker gives the room out again.
  await logIn(page, 'Manager A')
  await openSection(page, 'All rooms')
  const off = page.getByRole('button', { name: `Remove Do not disturb, room ${n}` })
  await expect(off).toBeVisible({ timeout: 15_000 })
  await expect(row).toContainText('Do not disturb')
  await shot(page, info, '3-manager-flag')
  await off.click()
  await expect(said(page)).toContainText(`Room ${n}: Do not disturb removed.`)
  await expect(off).toHaveCount(0, { timeout: 15_000 })
  await expect(row).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 20_000 })
  await shot(page, info, '4-manager-given-again')
})
