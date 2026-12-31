import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe } from './helpers'

// Bugs 55 to 63, Admin > Rooms, on the real app. Each screen size uses its own room numbers and deletes the rooms it made.
test.describe.configure({ timeout: 90_000 }) // long tests: several pages, and messages watched for 5 seconds and more
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })
const card = (page: Page, number: string) => page.locator(`[data-room="${number}"]`)
const popup = (page: Page) => page.getByRole('dialog').or(page.getByRole('alertdialog')) // a form, or a question

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  if (process.env.HK_E2E_EVIDENCE) await page.screenshot({ path: `test-results/evidence/rooms-${name}-${info.project.name}.png` })
}
async function open(page: Page) {
  await logIn(page, 'Admin A')
  await page.goto('/admin/rooms')
  await expect(page.locator('[data-room]').first()).toBeVisible()
}
async function add(page: Page, number: string, floor: string) {
  await page.getByRole('button', { name: 'Add room' }).click()
  await popup(page).getByLabel('Room number').fill(number)
  await popup(page).getByLabel('Floor').fill(floor)
  await popup(page).getByLabel('Room type').selectOption('deluxe')
  await popup(page).getByRole('button', { name: 'Add room' }).click()
}
async function remove(page: Page, number: string) {
  await card(page, number).getByRole('button', { name: `Delete room ${number}` }).click()
  await popup(page).getByRole('button', { name: `Delete room ${number}` }).click()
  await expect(said(page)).toContainText(`✓ Room ${number} was deleted.`)
  await expect(card(page, number)).toHaveCount(0)
}

test('the list: count, floors in order, labels in words, search and filters together', async ({ page }, info) => {
  await open(page)
  const n = await page.locator('[data-room]').count()
  await expect(page.getByRole('heading', { name: `Rooms (${n})`, exact: true })).toBeVisible()
  const seen = await page.locator('[data-room]').evaluateAll((all) => all.map((e) => Number((e as HTMLElement).dataset.room)))
  expect(seen).toEqual([...seen].sort((a, b) => a - b)) // the seed's rooms all fit their floor
  for (const text of await page.locator('[data-room] > div:first-child > span').allTextContents()) expect(text).toMatch(/Dirty|Being cleaned|Clean|Ready|Out of service|Turned off/)

  // The same word as on the Supervisor's Room board (stage() in ui.tsx), for every room
  const label = (await card(page, '101').locator('div > span').first().textContent())!.replace(/^\P{L}+/u, '').trim()
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.evaluate(() => scrollTo(0, 0))
    await shot(page, info, `list-${width}`)
  }
  await page.getByLabel('Search by room number').fill('10')
  await page.getByLabel(/^Floor/).selectOption('1')
  const some = await page.locator('[data-room]').count()
  expect(some).toBeGreaterThan(0)
  expect(some).toBeLessThan(n)
  await expect(page.getByText(`Showing ${some} of ${n} rooms`)).toBeVisible()
  await page.getByLabel('Search by room number').fill('101')
  await page.getByLabel('Status').selectOption({ label: label === 'Clean, not checked' ? 'Clean' : label })
  await expect(page.locator('[data-room]')).toHaveCount(1)
  await page.getByLabel('Status').selectOption('Turned off')
  await expect(page.getByText('No room matches your search and filters.')).toBeVisible()
  await expect(page.locator('[data-room]')).toHaveCount(0)
  await page.getByRole('button', { name: 'Clear search and filters' }).click()
  await expect(page.locator('[data-room]')).toHaveCount(n)
})

test('add: nothing is chosen for you, a wrong floor is asked about, and an unused room can be deleted', async ({ page }, info) => {
  const [big, odd] = info.project.name === 'desktop' ? ['1001', '754'] : ['1002', '755']
  await open(page)
  await page.getByRole('button', { name: 'Add room' }).click()
  const form = popup(page)
  await expect(form.getByLabel('Floor')).toHaveValue('')
  await expect(form.getByLabel('Room type').locator('option:checked')).toHaveText('Select room type')
  await expect(form.getByText('A new room starts Vacant and Dirty.', { exact: false })).toBeVisible()
  await form.getByLabel('Room number').fill(odd)
  await form.getByRole('button', { name: 'Add room' }).click()
  expect(await form.getByLabel('Floor').evaluate((e: HTMLInputElement) => e.validity.valueMissing)).toBe(true)
  await form.getByLabel('Floor').fill('0')
  await form.getByRole('button', { name: 'Add room' }).click()
  expect(await form.getByLabel('Room type').evaluate((e: HTMLSelectElement) => e.validity.valueMissing)).toBe(true)
  await form.getByLabel('Room type').selectOption('deluxe')
  await form.getByRole('button', { name: 'Add room' }).click()
  await expect(form.getByRole('alert')).toContainText(`Room ${odd} is usually on Floor 7. Save on Floor 0?`)
  await expect(card(page, odd)).toHaveCount(0) // not saved yet
  await form.getByRole('button', { name: 'Change', exact: true }).click()
  await expect(form.getByRole('alert')).toHaveCount(0)
  await form.getByRole('button', { name: 'Add room' }).click()
  await shot(page, info, 'floor-question')
  await form.getByRole('button', { name: 'Save anyway' }).click()
  await expect(said(page)).toContainText(`✓ Room ${odd} added`)
  await expect(page.getByRole('heading', { name: 'Ground floor' })).toBeVisible()
  await add(page, big, '10') // fits: no question
  await expect(said(page)).toContainText(`✓ Room ${big} added`)

  await card(page, odd).getByRole('button', { name: `Edit room ${odd}` }).click()
  await expect(form.getByLabel('Room number')).toHaveValue(odd)
  await expect(form.getByText('A new room starts', { exact: false })).toHaveCount(0)
  await expect(form.getByRole('button', { name: 'Update room' })).toBeVisible()
  await form.getByRole('button', { name: 'Update room' }).click() // still on the odd floor: asks again
  await form.getByRole('button', { name: 'Save anyway' }).click()
  // The message: top right, also far down the page, read by screen readers, with an X, gone after 5 seconds
  const message = said(page).filter({ hasText: `✓ Room ${odd} updated` })
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight))
  await expect(message).toBeInViewport()
  const at = (await message.boundingBox())!
  expect(at.y).toBeLessThan(120)
  expect(at.x + at.width).toBeGreaterThan(page.viewportSize()!.width - 30)
  await shot(page, info, 'message')
  await page.mouse.move(1, 400)
  await expect(message).toHaveCount(0, { timeout: 7_000 })
  await card(page, big).getByRole('button', { name: `Edit room ${big}` }).click()
  await form.getByRole('button', { name: 'Update room' }).click() // 1001 on Floor 10: no question
  await expect(said(page)).toContainText(`✓ Room ${big} updated`)
  await said(page).getByRole('button', { name: 'Close' }).click()
  await expect(said(page)).toHaveCount(0)
  await card(page, odd).getByRole('button', { name: `Edit room ${odd}` }).click()
  await page.keyboard.press('Escape')
  await expect(form).toHaveCount(0)
  await expect(card(page, odd).getByRole('button', { name: `Edit room ${odd}` })).toBeFocused()
  await page.getByRole('button', { name: 'Add room' }).click()
  await expect(form.getByLabel('Room number')).toHaveValue('') // Edit's text is not in Add
  await form.getByRole('button', { name: 'Cancel' }).click()
  await remove(page, odd)
  await remove(page, big)
})

test('why a room is out of service: open, waiting for the check, or not recorded', async ({ page }, info) => {
  await logIn(page, 'Admin A')
  await page.route('**/api/v1/admin/rooms', async (q) => { // the server's part is in tests/test_admin_rooms.py
    const res = await q.fetch()
    const list = await res.json()
    const out = { condition: 'out_of_service', since: '24 Dec', waiting: false, more: 0 }
    Object.assign(list[0], out, { problem: 'light', waiting: true })
    Object.assign(list[1], out, { problem: 'broken_furniture', more: 1 })
    Object.assign(list[2], out, { problem: null, since: null })
    return q.fulfill({ json: list })
  })
  await page.goto('/admin/rooms')
  const cards = page.locator('[data-room]')
  await expect(cards.nth(0)).toContainText('Out of service: Light not working, since 24 Dec, waiting for check')
  await expect(cards.nth(1)).toContainText('Out of service: Broken furniture, since 24 Dec +1 more')
  await expect(cards.nth(2)).toContainText('Out of service: Reason not recorded')
  await cards.nth(0).scrollIntoViewIfNeeded()
  await shot(page, info, 'reasons')
})

test('turn off hides a room from the website and the staff; a room in use says why not', async ({ page, browser }, info) => {
  const number = info.project.name === 'desktop' ? '1101' : '1102'
  await open(page)
  await add(page, number, '11')
  await expect(said(page)).toContainText(`✓ Room ${number} added`)
  const sup = await (await browser.newContext()).newPage()
  await logIn(sup, 'Supervisor A')
  await sup.goto('/supervisor/board')
  await expect(sup.locator(`[data-tile="${number}"]`)).toBeVisible()
  await card(page, number).getByRole('button', { name: `Turn off room ${number}` }).click()
  await shot(page, info, 'turn-off')
  await popup(page).getByRole('button', { name: 'Turn off room' }).click()
  await expect(said(page)).toContainText(`✓ Room ${number} is turned off.`)
  await expect(card(page, number)).toContainText('Turned off')
  for (const path of ['/supervisor/board', '/supervisor/assign']) {
    await sup.goto(path)
    await expect(sup.getByRole('heading', { name: path.endsWith('board') ? 'Room board' : 'Assign rooms' }).first()).toBeVisible()
    await expect(sup.locator('.skeleton')).toHaveCount(0)
    await expect(sup.getByText(new RegExp(`\\b${number}\\b`))).toHaveCount(0)
  }
  // An error stays until it is closed
  await page.route('**/switch', (q) => q.fulfill({ status: 409, json: { code: 'TRY_AGAIN' } }), { times: 1 })
  await card(page, number).getByRole('button', { name: `Turn on room ${number}` }).click()
  const error = page.getByRole('alert').filter({ hasText: '⚠' })
  await expect(error).toBeVisible()
  await page.waitForTimeout(6_000)
  await expect(error).toBeVisible()
  await error.getByRole('button', { name: 'Close' }).click()
  await expect(error).toHaveCount(0)
  await card(page, number).getByRole('button', { name: `Turn on room ${number}` }).click()
  await expect(said(page)).toContainText(`✓ Room ${number} is on again.`)
  await sup.goto('/supervisor/board')
  await expect(sup.locator(`[data-tile="${number}"]`)).toBeVisible()
  await sup.context().close()

  // A room with a guest, one with a future booking, one with history
  const rooms: { number: string; guest: boolean; history: boolean; expected: boolean; booked: number }[] = await page.evaluate(async () =>
    (await fetch('/api/v1/admin/rooms', { headers: { 'X-HK-Session': sessionStorage.getItem('hk_tab_token') ?? '' } })).json())
  const guest = rooms.find((r) => r.guest)!
  await card(page, guest.number).getByRole('button', { name: `Turn off room ${guest.number}` }).click()
  await expect(popup(page)).toContainText('A guest is in this room.')
  await expect(popup(page).getByRole('button')).toHaveText(['Cancel'])
  await popup(page).getByRole('button', { name: 'Cancel' }).click()

  const day = (n: number) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10)
  const from = info.project.name === 'desktop' ? 200 : 210
  const sent = await page.request.post('/api/v1/website/requests', { data: { kind: 'room', name: 'Fake Guest', email: `rooms-${info.project.name}@example.test`, room_type: null, arrive: day(from), leave: day(from + 2), rooms: 1, adults: 1, children: 0, extras: [] } })
  const [booked] = (await sent.json()).rooms
  await page.reload()
  await card(page, booked).getByRole('button', { name: `Turn off room ${booked}` }).click()
  await expect(popup(page)).toContainText(/A guest is in this room|This room has \d+ future booking/)
  await popup(page).getByRole('button', { name: 'Cancel' }).click()
  await card(page, booked).getByRole('button', { name: `Delete room ${booked}` }).click()
  await expect(popup(page)).toContainText('Has history. Turn off instead.')
  await popup(page).getByRole('button', { name: 'Cancel' }).click()
  await remove(page, number)
})
