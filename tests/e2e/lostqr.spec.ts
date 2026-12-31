import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, logOut, noSeriousAxe, openSection } from './helpers'

// Bugs 72 to 82: Admin > Lost and found, Room QR codes, Checklist, Users, and the guest page behind the QR code.
const part = (page: Page, name: string) => page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name, exact: true }).click()
async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true) // no side scrolling
  await page.screenshot({ path: process.env.HK_E2E_EVIDENCE ? `test-results/evidence/lostqr-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`), fullPage: true })
}

const inDays = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString()
const base = { number: null, place: 'Lobby', category: 'other', valuable: false, storage_place: 'Shelf A', hold_until: inDays(20), status: 'held', return_requested_at: null, has_photo: false, created_at: '2026-12-10T10:00:00Z' }
const ITEMS = [
  { ...base, id: '1', description: 'Gold ring', number: '105', place: null, category: 'jewellery', valuable: true, storage_place: 'Desk safe', hold_until: inDays(6.5), has_photo: true },
  { ...base, id: '2', description: 'Old scarf', category: 'clothing', hold_until: inDays(-2) },
  { ...base, id: '3', description: 'Blue umbrella', created_at: '2026-12-31T20:00:00Z' }, // 1 Jan on the hotel's clock
  { ...base, id: '4', description: 'Phone charger', status: 'returned', return_requested_at: '2026-12-30T09:00:00Z', returned_at: '2026-12-30T10:04:00Z', return_approved_name: 'QA Manager' },
]

test.describe('in a browser far from the hotel', () => {
  test.use({ timezoneId: 'America/New_York', locale: 'de-DE' })
  test('admin lost and found: given back, plain history, search, filters, counts, photo and due dates', async ({ page }, info) => {
    await page.route('**/api/v1/lost-items', (r) => r.fulfill({ json: ITEMS }))
    await page.route('**/api/v1/lost-items/1/photos/item', (r) => r.fulfill({ contentType: 'image/jpeg', body: Buffer.from('/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCgsOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/yQALCAABAAEBAREA/8wABgAQEAX/2gAIAQEAAD8A0s8g/9k=', 'base64') }))
    await page.route('**/api/v1/lost-items/audit**', (r) => r.fulfill({ json: [
      { id: 'c', action: 'lost_item.item_moved', at: '2026-12-30T10:04:00Z', description: 'Gold ring', who: 'Supervisor A', number: '105', before: { storage_place: 'Desk safe' }, after: { storage_place: 'Shelf A', reason: 'Police visit' } },
      { id: 'b', action: 'lost_item.photo_added', at: '2026-12-29T10:04:00Z', description: 'Gold ring', who: null, number: '105', before: null, after: { sha256: 'abc123' } },
      { id: 'a', action: 'lost_item.item_found', at: '2026-12-29T10:00:00Z', description: 'Gold ring', who: 'Cleaner A1', number: '105', before: null,
        after: { hold_until: '2027-01-29T10:00:00Z', valuable: false, category: 'jewellery', storage_place: null, place: null } }] }))
    await logIn(page, 'Admin A')
    await part(page, 'Lost and found')
    const cards = page.getByRole('main').locator('li.card')
    const tab = (name: string) => page.getByRole('group', { name: 'Show items' }).getByRole('button', { name })
    await expect(tab('Kept (3)')).toBeVisible()
    await expect(tab('Given back (1)')).toBeVisible()
    await expect(tab('Disposed (0)')).toBeVisible()
    await expect(cards.filter({ hasText: 'Gold ring' })).toContainText('Due within 7 days')
    await expect(cards.filter({ hasText: 'Gold ring' }).getByRole('img', { name: 'Photo of Gold ring' })).toBeVisible()
    await expect(cards.filter({ hasText: 'Old scarf' })).toContainText('Overdue')
    await expect(cards.filter({ hasText: 'Blue umbrella' })).not.toHaveAttribute('data-due')
    await shot(page, info, '1-admin-kept')

    const search = page.getByLabel('Search by item or room')
    for (const [q, found] of [['ring', 'Gold ring'], ['105', 'Gold ring'], ['room 105', 'Gold ring'], ['UMBR', 'Blue umbrella']]) {
      await search.fill(q)
      await expect(cards).toHaveCount(1)
      await expect(cards).toContainText(found)
    }
    await expect(tab('Given back (0)')).toBeVisible()
    await search.fill('no such thing')
    await expect(page.getByText('No item matches your search and filters.')).toBeVisible()
    await page.getByRole('button', { name: 'Clear search and filters' }).click()
    await page.getByLabel('Kind of item').selectOption('clothing')
    await expect(cards).toHaveText([/Old scarf/])
    await page.getByRole('button', { name: 'Clear search and filters' }).click()
    await page.getByLabel('Valuable').selectOption('yes')
    await expect(cards).toHaveText([/Gold ring/])
    await page.getByRole('button', { name: 'Clear search and filters' }).click()
    await page.getByLabel('Found from').fill('2027-01-01')
    await expect(cards).toHaveText([/Blue umbrella/])
    await page.getByRole('button', { name: 'Clear search and filters' }).click()

    await tab('Given back (1)').click()
    await expect(cards).toContainText('Given back on 30 Dec 2026, 3:34 PM. Approved by QA Manager.')
    await expect(cards).not.toContainText('Waiting for a manager')
    await page.getByText('All changes (latest 200)').click()
    const all = page.locator('details').filter({ hasText: 'All changes' }).first()
    await expect(all).toContainText('Found in Room 105. Keep until 29 Jan 2027. Not valuable.')
    await expect(all).toContainText('Moved from Desk safe to Shelf A. Reason: Police visit')
    await expect(all).toContainText('Moved · Gold ring · Supervisor A · 30 Dec 2026, 3:34 PM')
    await expect(all).not.toContainText(/hold_until|room_id|sha256|abc123|true|false|null|T10:/)
    await shot(page, info, '2-admin-history')
  })
})

test('a valuable item moves with a reason; leaving the safe is asked first', async ({ page }, info) => {
  const item = `Silver watch ${info.project.name} ${Date.now()}`
  const card = page.locator('li.card').filter({ hasText: item })
  await logIn(page, 'Supervisor A')
  await openSection(page, 'Lost and found')
  await page.getByText('Log a found item').click()
  const log = page.locator('form').filter({ has: page.getByRole('button', { name: 'Save item' }) })
  await log.getByLabel('What is it?').fill(item)
  await log.getByLabel('Valuable (kept 90 days)').check()
  await log.getByLabel('Or where (lobby, pool…)').fill('Lobby')
  await log.getByLabel('Where it is kept now').fill('Desk safe')
  await log.getByRole('button', { name: 'Save item' }).click()
  await card.getByLabel(`Move: ${item}`, { exact: true }).click()
  await card.getByLabel(`New storage place for: ${item}`).fill('Shelf B')
  await card.getByRole('button', { name: `Save place: ${item}` }).click()
  await expect(page.getByRole('alertdialog')).toHaveCount(0) // no reason: the form is not sent
  await card.getByLabel(`Why does it move: ${item}`).fill('Guest is coming')
  await card.getByRole('button', { name: `Save place: ${item}` }).click()
  const ask = page.getByRole('alertdialog', { name: 'This valuable item leaves the safe' })
  await expect(ask).toContainText('Desk safe')
  await shot(page, info, '3-leaves-safe')
  await ask.getByRole('button', { name: 'Keep it in the safe' }).click()
  await expect(card).toContainText('Kept at: Desk safe')
  await card.getByRole('button', { name: `Save place: ${item}` }).click()
  await ask.getByRole('button', { name: 'Move it anyway' }).click()
  await expect(ask).toHaveCount(0)
  await expect(card).toContainText('Kept at: Shelf B')
  await logOut(page)
  await logIn(page, 'Admin A')
  await part(page, 'Lost and found')
  await page.getByLabel(`History of: ${item}`).click()
  await expect(card).toContainText('Moved from Desk safe to Shelf B. Reason: Guest is coming')
})

test('room QR codes: find a room, print one or all, and a warning before a new code', async ({ page }, info) => {
  await page.addInitScript(() => { window.print = () => { (window as unknown as { prints: number }).prints = ((window as unknown as { prints?: number }).prints ?? 0) + 1 } })
  await logIn(page, 'Admin A')
  await part(page, 'Room QR codes')
  const cards = page.locator('.qr-sheet > li')
  await expect(cards.first().getByRole('img')).toBeVisible({ timeout: 15_000 })
  const total = await cards.count()
  await expect(cards.first()).toContainText('Demo Hotel A')
  await expect(cards.first()).toContainText('Scan to ask for towels, pillows or to report a problem')
  await expect(page.getByText('The hotel has no phone number yet')).toBeVisible()

  const prints = () => page.evaluate(() => (window as unknown as { prints?: number }).prints ?? 0)
  const onPaper = async () => { await page.emulateMedia({ media: 'print' }); const n = await cards.filter({ visible: true }).count(); await page.emulateMedia({ media: null }); return n }
  await page.getByRole('button', { name: 'Print room 101', exact: true }).click()
  expect([await prints(), await onPaper()]).toEqual([1, 1])
  await page.emulateMedia({ media: 'print' })
  await expect(cards.filter({ visible: true })).toContainText('Room 101')
  await expect(cards.filter({ visible: true }).getByRole('button')).toHaveCount(0) // no buttons on paper
  await page.emulateMedia({ media: null })
  await page.getByRole('button', { name: 'Print all', exact: true }).click()
  expect([await prints(), await onPaper()]).toEqual([2, total])

  await page.getByLabel('Floor').selectOption('2')
  await expect(cards.filter({ hasNotText: 'Room 2' })).toHaveCount(0)
  await page.getByLabel('Search by room number').fill('203')
  await expect(cards).toHaveCount(1)
  await expect(page.getByRole('button', { name: 'Print the 1 room shown' })).toBeVisible()

  const link = page.getByRole('link', { name: 'Open guest page for room 203' })
  const old = (await link.getAttribute('href'))!
  await page.getByRole('button', { name: 'New QR code for room 203' }).click()
  const ask = page.getByRole('alertdialog', { name: 'Make a new QR code for room 203?' })
  await expect(ask).toContainText('The old printed code stops working at once.')
  await shot(page, info, '4-qr-warning')
  await ask.getByRole('button', { name: 'Cancel' }).click()
  await expect(link).toHaveAttribute('href', old) // nothing happened
  await page.getByRole('button', { name: 'New QR code for room 203' }).click()
  await ask.getByRole('button', { name: 'Make new code' }).click()
  const done = page.getByRole('dialog', { name: 'Room 203 has a new QR code' })
  await expect(done).toBeVisible()
  await expect(link).not.toHaveAttribute('href', old)
  await expect(cards.getByRole('img')).toBeVisible()
  await done.getByRole('button', { name: 'Print room 203' }).click()
  await expect(done).toHaveCount(0)
  expect([await prints(), await onPaper()]).toEqual([3, 1])
  await page.getByLabel('Search by room number').fill('')
  await page.getByLabel('Floor').selectOption('')
  await shot(page, info, '5-qr-codes')
})

test('guest page: only an admin sees "Back to QR codes"; the phone is a link that calls', async ({ page, browser }, info) => {
  await logIn(page, 'Admin A')
  await part(page, 'Room QR codes')
  const link = page.getByRole('link', { name: 'Open guest page for room 101' })
  await expect(link).toBeVisible({ timeout: 15_000 })
  const href = (await link.getAttribute('href'))!
  const [tab] = await Promise.all([page.waitForEvent('popup'), link.click()])
  await expect(tab.getByRole('heading', { name: 'Room 101' })).toBeVisible({ timeout: 15_000 })
  await tab.getByRole('link', { name: 'Back to QR codes' }).click()
  await expect(tab.getByRole('heading', { name: 'Room QR codes' })).toBeVisible({ timeout: 15_000 })
  await tab.close()

  const guest = await (await browser.newContext()).newPage() // a guest's own phone: no login
  await guest.route('**/api/v1/guest/room', async (r) => { const res = await r.fetch(); return r.fulfill({ response: res, json: { ...await res.json(), phone: '+91 141 555 0100' } }) })
  for (const address of [href, href.replace('?from=qr', ''), href.replace('from=qr', 'from=qr&admin=true&role=admin')]) {
    const asked = address.includes('from=qr') && guest.waitForResponse('**/api/v1/auth/me')
    await guest.goto('about:blank')
    await guest.goto(address)
    if (asked) expect((await asked).status()).toBe(401) // the server says no
    await expect(guest.getByRole('link', { name: 'Call the front desk: +91 141 555 0100' })).toHaveAttribute('href', 'tel:+911415550100')
    await expect(guest.getByText(/Back to|names/)).toHaveCount(0)
  }
  await shot(guest, info, '6-guest-phone')
  await guest.unrouteAll({ behavior: 'ignoreErrors' })
  await guest.reload()
  await expect(guest.getByRole('heading', { name: 'Room 101' })).toBeVisible()
  await expect(guest.getByRole('link')).toHaveCount(0) // no phone saved: nothing to press

  const manager = await (await browser.newContext()).newPage()
  await logIn(manager, 'Manager A')
  await expect(manager.getByRole('navigation', { name: 'Sections' })).toBeVisible()
  const me = manager.waitForResponse('**/api/v1/auth/me')
  await manager.goto(href)
  expect((await me).status()).toBe(200)
  await expect(manager.getByRole('heading', { name: 'Room 101' })).toBeVisible()
  await expect(manager.getByRole('link', { name: 'Back to QR codes' })).toHaveCount(0)
})

test('checklist is a plain list; Users says why there is one Admin', async ({ page }, info) => {
  await logIn(page, 'Admin A')
  await part(page, 'Checklist')
  const row = page.getByRole('main').getByRole('listitem').first()
  await expect(row).toBeVisible()
  const look = () => row.evaluate((e) => { const c = getComputedStyle(e); return [c.boxShadow, c.transform, c.backgroundColor, c.cursor] })
  const before = await look()
  expect(before[0]).toBe('none')
  await row.hover()
  await page.waitForTimeout(400) // longer than the old card's hover animation
  expect(await look()).toEqual(before)
  await shot(page, info, '7-checklist')
  await part(page, 'Users')
  await expect(page.getByText('A hotel has one Admin, on purpose')).toBeVisible()
})
