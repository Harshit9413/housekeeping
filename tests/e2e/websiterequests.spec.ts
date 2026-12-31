import { expect, test } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Bug 24: a booking shows the same details before and after Done. The lists are answered here, so no booking is made;
// that the server keeps the details is tested in tests/test_checkin.py.
const stay = {
  kind: 'room', email: 'guest@example.test', room_type: 'standard', arrive: '2027-02-10', leave: '2027-02-11', rooms: 1, adults: 2, children: 0,
  room_numbers: ['102'], mail: 'sent', extras: [] as string[] | null, total: 4500 as number | null, currency: 'INR' as string | null, cancelled_at: null, checked_in_at: null as string | null, due_in: false, not_ready: null,
}
const BOOKINGS = [
  { ...stay, id: '1', name: 'Plain Guest' },
  { ...stay, id: '2', name: 'Extras Guest', extras: ['pickup', 'early_checkin'], total: 7000, due_in: true },
  { ...stay, id: '3', name: 'Group Guest', room_type: 'deluxe', rooms: 3, adults: 5, children: 1, room_numbers: ['314', '315', '316'], total: 144000 },
  { ...stay, id: '4', name: 'Old Guest', extras: null, total: null, currency: null },
]
const SAYS: Record<string, string[]> = {
  'Plain Guest': ['Room request: Standard Room', 'Rooms: 1 · Adults: 2 · Children: 0', 'Total: ₹4,500', 'Booked: room 102', 'Email sent to the guest.'],
  'Extras Guest': ['Total: ₹7,000', 'Asked for: Airport pickup, Early check-in. Please confirm with the guest.'],
  'Group Guest': ['Room request: Suite Deluxe', 'Rooms: 3 · Adults: 5 · Children: 1', 'Total: ₹144,000', 'Booked: room 314, 315, 316'],
  'Old Guest': ['Room request: Standard Room', 'Rooms: 1 · Adults: 2 · Children: 0', 'Total: Not recorded', 'Extras: Not recorded'],
}

test('front desk: Booked stays shows everything the request showed', async ({ page }, info) => {
  const done = new Set<string>()
  let here: string | null = null
  await page.route('**/api/v1/website/requests**', (r) => {
    const url = new URL(r.request().url()), [, id, what] = url.pathname.match(/requests\/(\w+)\/(\w+)$/) ?? []
    if (what === 'done') done.add(id)
    if (what === 'checkin') here = id
    if (id) return r.fulfill({ status: 204 })
    const all = BOOKINGS.map((b) => (b.id === here ? { ...b, due_in: false, checked_in_at: '2027-02-10T10:00:00Z' } : b))
    return r.fulfill({ json: all.filter((b) => done.has(b.id) === (url.searchParams.get('booked') === 'true')) })
  })
  await logIn(page, 'Front Desk A')
  await openSection(page, 'Website requests')
  const card = (name: string) => page.getByRole('listitem').filter({ has: page.getByRole('heading', { name, exact: true }) })
  const same = async () => {
    for (const [name, lines] of Object.entries(SAYS)) for (const line of lines) await expect(card(name).getByText(line, { exact: true }), name).toBeVisible()
    for (const name of ['Plain Guest', 'Group Guest', 'Old Guest']) await expect(card(name)).not.toContainText('Asked for')
    await expect(page.getByText('Not recorded')).toHaveCount(2)
  }
  await same()
  for (const { name } of BOOKINGS) await page.getByRole('button', { name: `Done: ${name}` }).click()
  await expect(page.getByRole('heading', { name: 'Booked stays' })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Done/ })).toHaveCount(0)
  await same()
  await expect(page.getByRole('button', { name: /^Cancel booking/ })).toHaveCount(4)
  await page.getByRole('button', { name: 'Check in: Extras Guest' }).click()
  await card('Extras Guest').getByRole('button', { name: 'Check in', exact: true }).click()
  await expect(card('Extras Guest')).toContainText('Checked in. The guest is here.')
  await same()
  await expect(page.getByRole('button', { name: /^Cancel booking/ })).toHaveCount(3)
  await noSeriousAxe(page)
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
  await page.getByRole('heading', { name: 'Booked stays' }).scrollIntoViewIfNeeded()
  await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? info.outputPath('.')}/stays-${info.project.name}.png`, fullPage: true })
})
