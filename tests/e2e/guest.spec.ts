import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe } from './helpers'

// Guest requests by QR code, on the real app at desktop and phone size.
// Admin reads the room's QR link → a guest (no login) asks for 2 towels, a second tap says "already asked" →
// the supervisor sees who got it → that cleaner taps Done → the front desk list is empty →
// the guest taps "Something is broken" → the supervisor's Open repairs shows the room → the manager taps Repair done →
// the guest skips today's cleaning (green option), then asks for it after all.
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/guest-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

async function logOut(page: Page) {
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page.getByRole('heading', { name: /Who are you\?|Log in/ })).toBeFocused()
  await page.evaluate(() => localStorage.clear())
}

// Own rooms (occupied in the seed, not used by any other spec), one per screen size.
const ROOM = { desktop: '207', phone: '208' }

test('guest QR: towels go to a cleaner who closes them; something broken shows on open repairs', async ({ page }, info) => {
  test.setTimeout(180_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]

  // 1. Admin: the room's QR code and its Open guest page link.
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Room QR codes' }).click()
  const link = page.getByRole('link', { name: `Open guest page for room ${n}`, exact: true })
  await expect(page.getByRole('img', { name: `QR code for room ${n}`, exact: true })).toBeVisible({ timeout: 15_000 })
  const href = (await link.getAttribute('href'))!
  expect(href).toMatch(/^\/guest\/#[0-9a-f]{32}$/)
  await shot(page, info, '1-admin-qr')
  await logOut(page)

  // 2. Guest: no login. 2 towels, then the same again is refused (the database stops double taps).
  await page.goto(href)
  await expect(page.getByRole('heading', { name: `Room ${n}` })).toBeVisible({ timeout: 15_000 })
  await page.getByRole('button', { name: '2', exact: true }).click()
  await page.getByRole('button', { name: 'Towels', exact: true }).click()
  await expect(said(page)).toContainText('Sent. Usually within 30 minutes.')
  await expect(page.getByRole('listitem').filter({ hasText: 'Towels × 2' })).toBeVisible()
  await page.getByRole('button', { name: 'Towels', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'You already asked for this. It is on its way.' })).toBeVisible()
  await shot(page, info, '2-guest-sent')

  // 3. Supervisor: who got it (agent #1's rules pick; read it, never guess).
  await logIn(page, 'Supervisor A')
  const req = page.getByRole('region', { name: 'Guest requests' }).getByRole('listitem').filter({ hasText: `Room ${n} · Towels × 2` })
  await expect(req).toContainText(/Given to Cleaner A\d+/, { timeout: 15_000 })
  const cleaner = (await req.textContent())!.match(/Cleaner A\d+/)![0]
  await logOut(page)

  // 4. That cleaner: the request is at the top of the phone; Done closes it.
  await logIn(page, cleaner)
  const done = page.getByRole('button', { name: `Done: room ${n}, Towels × 2` })
  await expect(done).toBeVisible({ timeout: 15_000 })
  await shot(page, info, '3-cleaner-request')
  await done.click()
  await expect(said(page)).toContainText(`Room ${n}: request done.`)
  await logOut(page)

  // 5. Front desk: nothing open (every request in this run is closed by now).
  await logIn(page, 'Front Desk A')
  await expect(page.getByText('No open guest requests.')).toBeVisible({ timeout: 15_000 })
  await logOut(page)

  // 6. Guest: something is broken → a repair, not a cleaner task.
  await page.goto(href)
  await page.getByRole('button', { name: 'Something is broken', exact: true }).click()
  await expect(said(page)).toContainText('Sent. Our repair team will take a look.')

  // 7. Supervisor: the room is on Open repairs.
  await logIn(page, 'Supervisor A')
  const rep = page.getByRole('region', { name: 'Open repairs' }).getByRole('listitem').filter({ hasText: `Room ${n}` })
  await expect(rep).toContainText('Other', { timeout: 15_000 })
  await expect(rep).not.toContainText('Room cannot be sold')
  await shot(page, info, '4-supervisor-repairs')
  await expect(rep.getByRole('button')).toHaveCount(0)  // only the manager closes repairs
  await logOut(page)

  // 8. Manager: Repair done → the room leaves Open repairs.
  await logIn(page, 'Manager A')
  const fix = page.getByRole('button', { name: `Repair done: room ${n}`, exact: true })
  await expect(fix).toBeVisible({ timeout: 15_000 })
  await fix.click()
  await expect(said(page)).toContainText(`Room ${n}: repair done.`)
  await expect(fix).toHaveCount(0, { timeout: 15_000 })
  await shot(page, info, '5-manager-repair-done')

  await logOut(page)

  // 9. Guest: green option on (the worker holds the room's cleaning), then off again.
  await page.goto(href)
  await page.getByRole('button', { name: 'Skip cleaning today' }).click()
  await expect(said(page)).toContainText('Thank you! We will not clean your room today.')
  await expect(async () => {
    await page.reload()
    await expect(page.getByRole('heading', { name: /Cleaning skipped today/ })).toBeVisible({ timeout: 2_000 })
  }).toPass({ timeout: 20_000 })
  await shot(page, info, '6-guest-green')
  await page.getByRole('button', { name: 'Clean my room after all' }).click()
  await expect(said(page)).toContainText('OK. Your room will be cleaned today.')
})
