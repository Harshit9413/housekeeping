import { expect, test } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Bugs 21 and 22 on the real app: a repair with "Room cannot be sold" closes the room on every screen, with one count;
// and Assign rooms lists the same rooms the Room board calls "No cleaner yet". The rules: tests/test_out_of_service.py.
const ROOM = { desktop: '315', phone: '316' } // own rooms, one per screen size

test('a repair that blocks a room shows on every screen, and both counts match', async ({ page, browser }, info) => {
  test.setTimeout(60_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const stat = async (key: string) => { const box = page.locator(`[data-stat="${key}"] .font-display`); await expect(box).toHaveText(/^\d+$/); return Number(await box.textContent()) }
  const shot = (name: string) => page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? info.outputPath('.')}/${name}-${info.project.name}.png` })
  await logIn(page, 'Manager A')
  const before = await stat('out')
  await openSection(page, 'Open repairs')
  expect(await stat('rep-blocked')).toBe(before)

  const report = async (what: string, blocks: boolean) => {
    await page.getByLabel('Which room?').selectOption({ label: `Room ${n}` })
    await page.getByLabel('What is wrong?').selectOption(what)
    await page.getByRole('checkbox', { name: 'Room cannot be sold' }).setChecked(blocks)
    await page.getByRole('button', { name: 'Send report' }).click()
    await expect(page.getByRole('status').filter({ hasText: `Room ${n}:` })).toBeVisible()
  }
  await report('stain_or_tear', false)
  expect(await stat('rep-blocked')).toBe(before)
  for (const what of ['leak', 'light']) { // two reports on one room: one room not for sale
    await report(what, true)
    await expect(page.locator('[data-stat="rep-blocked"] .font-display')).toHaveText(`${before + 1}`)
  }
  const job = page.getByRole('region', { name: 'Open repairs' }).getByRole('listitem').filter({ hasText: `Room ${n} · Water leak` })
  await expect(job).toContainText('Cleaning status: Clean')
  await noSeriousAxe(page)
  await openSection(page, 'Dashboard')
  await expect(page.locator('[data-stat="out"] .font-display')).toHaveText(`${before + 1}`, { timeout: 2_000 }) // at once, not at the next refresh
  await openSection(page, 'All rooms')
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  await expect(card).toContainText('Out of service')
  await expect(card).toContainText('Cleaning status: Clean')
  await card.scrollIntoViewIfNeeded()
  await shot('allrooms')

  const sup = await (await browser.newContext(info.project.use)).newPage()
  await logIn(sup, 'Supervisor A')
  const tile = sup.locator(`[data-tile="${n}"]`)
  await expect(tile).toContainText('Out of service')
  await expect(tile).not.toContainText('No cleaner yet')

  await openSection(page, 'Open repairs')
  await page.getByRole('button', { name: `Repair done: room ${n}` }).click()
  await expect(page.locator('[data-stat="rep-blocked"] .font-display')).toHaveText(`${before}`)
  await expect(tile).not.toContainText('Out of service', { timeout: 15_000 })
})

test('Assign rooms lists every dirty room without a cleaner, and booked rooms carry a warning', async ({ page }, info) => {
  const sent: Record<string, unknown>[] = []
  await page.route('**/api/v1/tasks/assign', (r) => { sent.push(r.request().postDataJSON()); return r.fulfill({ status: 204 }) })
  await page.route('**/api/v1/rooms', async (r) => { // three of the hotel's rooms, shown as if they were these
    const res = await r.fetch(), body = await res.json()
    const as = { condition: 'dirty', cleaning: 'dirty', needs_cleaner: true, booked: 0, task_id: null, task_status: null, staff_id: null, cleaner: null, dnd: false, refused_service: false, green: false }
    const [a, b, c] = body.rooms
    Object.assign(a, as, { number: 'gfxnb fnnn', floor: 0 })
    Object.assign(b, as, { number: 'Annex', dnd: true })
    Object.assign(c, as, { number: 'Pool house', needs_cleaner: false, condition: 'out_of_service', booked: 2 })
    return r.fulfill({ response: res, json: body })
  })
  await logIn(page, 'Supervisor A')
  await expect(page.locator('[data-tile="gfxnb fnnn"]')).toContainText('No cleaner yet')
  await expect(page.locator('[data-tile="Pool house"]')).toContainText('Out of service')
  await expect(page.locator('[data-tile="Pool house"]')).not.toContainText('No cleaner yet')
  await noSeriousAxe(page)
  await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? info.outputPath('.')}/board-${info.project.name}.png` })
  await openSection(page, 'Assign rooms')
  await expect(page.getByRole('button', { name: /^Room Annex/ })).toBeDisabled() // the guest said "do not disturb"
  await expect(page.getByRole('button', { name: /^Room Pool house/ })).toHaveCount(0)
  await page.getByRole('button', { name: /^Room gfxnb fnnn/ }).click()
  await noSeriousAxe(page)
  await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? info.outputPath('.')}/assign-${info.project.name}.png` })
  await page.getByRole('button', { name: /^Cleaner A1\b/ }).click()
  await page.getByRole('button', { name: 'Give rooms' }).click()
  await expect.poll(() => sent.length).toBe(1)
  expect(sent[0]).toMatchObject({ task_ids: [], room_ids: [expect.any(String)] })
  await openSection(page, 'Change a room')
  await expect(page.getByRole('listitem').filter({ hasText: 'Room Pool house' })).toContainText('2 bookings for this room need attention')
})
