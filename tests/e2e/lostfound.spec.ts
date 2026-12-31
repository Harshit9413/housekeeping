import { expect, test, type Locator, type Page, type TestInfo } from '@playwright/test'
import { logIn, logOut, noSeriousAxe, openSection } from './helpers'

// Step 4: Lost and found and the Daily report on the real app, at desktop and phone size.
// Front desk logs an item → a guest reports it lost → the match is shown → return asked (ID checked) →
// supervisor sees it but cannot approve → manager rejects (item stays kept) → desk asks again → manager approves → Given back.
// Also: a cleaner logs an item from a room, and a manager's own return request is approved by the admin, never by that manager.
// Two messages can show at once (the save form keeps its own), so each check names its text.
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/lostfound-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

async function askReturn(page: Page, item: string, scope: Locator) {
  await scope.getByLabel(`Give back to a guest: ${item}`).click()
  await expect(scope.getByLabel(`Guest booking reference, for: ${item}`)).toHaveAttribute('placeholder', 'Example: BK-1024')
  await scope.getByLabel(`Guest booking reference, for: ${item}`).fill('BK-4471')
  await scope.getByLabel(`I checked the guest's ID, for: ${item}`).check()
  await scope.getByRole('button', { name: `Ask manager to approve the return of: ${item}` }).click()
  await expect(said(page).filter({ hasText: 'Return asked. A manager must approve it.' })).toBeVisible()
}

test('found item: match, return asked, manager rejects, asked again, manager approves', async ({ page }, info) => {
  test.setTimeout(240_000)
  const item = `Blue umbrella ${info.project.name} ${Date.now()}`
  const card = page.getByRole('listitem').filter({ hasText: item }).filter({ hasText: 'Keep until' }) // the kept list, not the match list
  const approve = page.getByRole('button', { name: `Approve return of: ${item}` })
  const reject = page.getByRole('button', { name: `Reject return of: ${item}` })

  // 1. Front desk: log the item, then a guest reports it lost and the match shows up.
  await logIn(page, 'Front Desk A')
  await openSection(page, 'Lost and found')
  await page.getByText('Log a found item').click()
  const log = page.locator('form').filter({ has: page.getByRole('button', { name: 'Save item' }) })
  await log.getByLabel('What is it?').fill(item)
  await log.getByLabel('Kind of item').selectOption({ label: 'Other' })
  await log.getByLabel('Or where (lobby, pool…)').fill('Lobby')
  await log.getByLabel('Where it is kept now').fill('Desk safe')
  await log.getByRole('button', { name: 'Save item' }).click()
  await expect(said(page).filter({ hasText: 'Item saved. Keep it until' })).toBeVisible()
  await expect(card).toContainText('Found in: Lobby')
  await expect(card).toContainText('Kept at: Desk safe')

  await page.getByText('A guest lost something').click()
  const report = page.locator('form').filter({ has: page.getByRole('button', { name: 'Find matching items' }) })
  await report.getByLabel('What is it?').fill(item)
  await report.getByLabel('Kind of item').selectOption({ label: 'Other' })
  await report.getByLabel('Guest booking reference').fill('BK-4471')
  await report.getByRole('button', { name: 'Find matching items' }).click()
  const matches = page.getByRole('region', { name: 'Possible matches' })
  await expect(matches.getByRole('listitem').filter({ hasText: item })).toContainText('points')
  await page.getByText('Guest loss reports').click()
  await expect(page.getByRole('button', { name: `Close report: ${item}` })).toBeVisible() // the report waits in the staff list
  await shot(page, info, '1-desk-match')
  await askReturn(page, item, matches)
  await expect(card).toContainText('Return asked for guest BK-4471')
  await expect(approve).toHaveCount(0) // the desk asks; only a manager approves
  await expect(reject).toHaveCount(0)
  await logOut(page)

  // 2. Supervisor: sees the item and the Daily report, but no Approve or Reject, and no guest name.
  await logIn(page, 'Supervisor A')
  await openSection(page, 'Lost and found')
  await expect(card).toContainText('Return asked for guest —', { timeout: 15_000 })
  await expect(approve).toHaveCount(0)
  await expect(reject).toHaveCount(0)
  await openSection(page, 'Daily report')
  await expect(page.getByRole('heading', { name: 'Daily report' })).toBeVisible()
  await logOut(page)

  // 3. Manager: rejects. The item stays kept, both buttons go, the return can be asked again.
  await logIn(page, 'Manager A')
  await openSection(page, 'Lost and found')
  await expect(reject).toBeVisible({ timeout: 15_000 })
  await expect(approve).toBeVisible()
  await shot(page, info, '2-manager-asked')
  await reject.click()
  await expect(said(page).filter({ hasText: 'Return rejected. The item is still kept; the front desk can ask again.' })).toBeVisible()
  await expect(reject).toHaveCount(0)
  await expect(approve).toHaveCount(0)
  await expect(card).not.toContainText('Return asked')
  await expect(card.getByLabel(`Give back to a guest: ${item}`)).toBeVisible()
  await logOut(page)

  // 4. Front desk asks again (from the kept list this time). The reject put the guest's report back on the open list.
  await logIn(page, 'Front Desk A')
  await openSection(page, 'Lost and found')
  await expect(card).toBeVisible({ timeout: 15_000 })
  await page.getByText('Guest loss reports').click()
  await expect(page.getByRole('button', { name: `Close report: ${item}` })).toBeVisible()
  await askReturn(page, item, card)
  await logOut(page)

  // 5. Manager approves: the item leaves the kept list and shows under "Given back".
  await logIn(page, 'Manager A')
  await openSection(page, 'Lost and found')
  await expect(approve).toBeVisible({ timeout: 15_000 })
  await approve.click()
  await expect(said(page).filter({ hasText: 'Return approved. The item is given back.' })).toBeVisible()
  await expect(card).toHaveCount(0)
  await page.getByRole('button', { name: 'Given back' }).click()
  await expect(page.getByRole('listitem').filter({ hasText: item })).toBeVisible()
  await expect(page.getByRole('listitem').filter({ hasText: item }).locator('dl > div')).toHaveText(['Guest booking reference: BK-4471', /^Given back on: .*\d/, 'Return asked by: Front Desk A', 'Approved by: Manager A'])
  await shot(page, info, '3-manager-given-back')
  await logOut(page)

  // 6. Admin: views the record and its history (who did what), never the booking reference, no buttons to act.
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Lost and found' }).click()
  await page.getByRole('button', { name: 'Given back' }).click()
  const rec = page.getByRole('listitem').filter({ hasText: item }).filter({ has: page.getByLabel(`History of: ${item}`) })
  await rec.getByLabel(`History of: ${item}`).click()
  for (const step of ['Found', 'Return asked', 'Return rejected', 'Given back']) await expect(rec.getByText(step, { exact: true }).first()).toBeVisible()
  await expect(rec).toContainText('Manager A')
  await expect(page.getByText('BK-4471')).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Approve return|Reject return/ })).toHaveCount(0)
  await page.getByText('All changes (latest 200)').click()
  await expect(page.getByText(item).nth(1)).toBeVisible() // the item's rows in the hotel-wide history too
  await shot(page, info, '5-admin-history')
})

test('daily report: numbers with their formula, per cleaner, another day', async ({ page }, info) => {
  await logIn(page, 'Manager A')
  await openSection(page, 'Daily report')
  await expect(page.getByRole('heading', { name: 'Daily report' })).toBeVisible({ timeout: 15_000 })
  await expect(page.getByText('Lost items found')).toBeVisible()
  await expect(page.getByText(/^How: /).first()).toBeVisible() // every number shows how it is counted
  await expect(page.getByText(/^Times in /)).toBeVisible()
  await expect(page.getByLabel('Day', { exact: true })).not.toHaveValue('')
  await shot(page, info, '4-report-today')
  await page.getByLabel('Day', { exact: true }).fill('2020-01-01')
  await expect(page.getByText('No cleaning finished on this day.')).toBeVisible()
  await expect(page.getByRole('definition').filter({ hasText: /^(0|—)$/ }).first()).toBeVisible()
})

for (const person of ['Manager A', 'Supervisor A']) test(`daily report: a future day shows one message and asks nothing (${person})`, async ({ page }, info) => {
  const asked: string[] = []
  let today = '' // set below: the hotel's clock passes midnight
  await page.route('**/api/v1/reports/**', async (r) => {
    asked.push(r.request().url())
    const res = await r.fetch(), body = await res.json()
    if (today) for (const d of [body].flat()) d.today = today
    await r.fulfill({ response: res, json: body })
  })
  await page.clock.install()
  await logIn(page, person)
  await openSection(page, 'Daily report')
  const field = page.getByLabel('Day', { exact: true }), message = page.getByText('Choose today or an earlier date.'), week = page.getByRole('heading', { name: 'Last 7 days' })
  await expect(field).toBeEnabled({ timeout: 15_000 })
  const now = await field.inputValue()
  const day = (n: number) => new Date(Date.parse(now) + n * 86_400_000).toISOString().slice(0, 10)
  await expect(field).toHaveAttribute('max', now)
  await field.fill(day(-1))
  await expect.poll(() => asked.filter((u) => u.endsWith(day(-1))).length).toBe(2) // the day and its week
  for (const d of [day(1), '2027-02-10', '2099-12-31']) {
    await field.fill(d)
    await expect(message).toHaveCount(1)
    await expect(field).toHaveAccessibleDescription(/Choose today or an earlier date/)
    await expect(page.locator('main').getByRole('alert')).toHaveCount(1)
    await expect(page.getByText('not in the right form')).toHaveCount(0)
    await expect(week).toHaveCount(0)
    expect(asked.filter((u) => u.includes(d))).toEqual([])
  }
  await noSeriousAxe(page)
  await shot(page, info, `future-day-${person.replace(' ', '-')}`)
  await field.fill('') // empty: today again
  await expect(field).toHaveValue(now)
  await expect(message).toHaveCount(0)
  await expect(week).toBeVisible()
  // Midnight passes while tomorrow is typed: the next refresh knows the new day and the field allows it.
  await field.fill(day(1))
  await expect(message).toHaveCount(1)
  today = day(1)
  await page.route(`**/api/v1/reports/**date=${today}`, (r) => r.fallback({ url: r.request().url().replace(today, now) })) // the real server's day has not changed
  await page.clock.fastForward(61_000)
  await expect(message).toHaveCount(0)
  await expect(field).toHaveAttribute('max', today)
  await expect(week).toBeVisible()
  await page.unrouteAll({ behavior: 'ignoreErrors' }) // a refresh may still be running
})

// Own rooms (occupied in the seed, not used by any other spec), one per screen size.
const ROOM = { desktop: '205', phone: '206' }

test('cleaner logs a found item from the room: the room is filled in', async ({ page }, info) => {
  test.setTimeout(180_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const row = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  await logIn(page, 'Supervisor A')
  await openSection(page, 'Change a room')
  await page.getByLabel(`New state for room ${n}`).selectOption('needs_cleaning')
  await page.getByRole('button', { name: `Change room ${n}` }).click()
  await expect(said(page)).toContainText(`Room ${n}`)
  await logOut(page)
  await logIn(page, 'Manager A') // which cleaner got it (agent #1 picks; read it, never guess)
  await openSection(page, 'All rooms')
  await expect(row).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 20_000 })
  const cleaner = (await row.textContent())!.match(/Cleaner A\d+/)![0]
  await logOut(page)
  await logIn(page, cleaner)
  const room = page.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) })
  await expect(room).toBeVisible({ timeout: 15_000 })
  await room.click()
  await page.getByText('Found an item').click()
  await expect(page.getByLabel('Or where (lobby, pool…)')).toHaveCount(0)
  await page.getByLabel('What is it?').fill(`Phone charger, room ${n}`)
  await page.getByRole('button', { name: 'Save item' }).click()
  await expect(said(page)).toContainText('Item saved. Keep it until')
  await shot(page, info, '6-cleaner-found')
})

test('one-manager hotel: the manager asks a return, cannot approve it, the admin approves', async ({ page }, info) => {
  test.setTimeout(120_000)
  const item = `Red scarf ${info.project.name} ${Date.now()}`
  const card = page.getByRole('listitem').filter({ hasText: item })
  const approve = page.getByRole('button', { name: `Approve return of: ${item}` })
  await logIn(page, 'Manager A')
  await openSection(page, 'Lost and found')
  await page.getByText('Log a found item').click()
  const log = page.locator('form').filter({ has: page.getByRole('button', { name: 'Save item' }) })
  await log.getByLabel('What is it?').fill(item)
  await log.getByLabel('Or where (lobby, pool…)').fill('Pool')
  await log.getByRole('button', { name: 'Save item' }).click()
  await expect(card).toBeVisible()
  await askReturn(page, item, card)
  await expect(card).toContainText('another manager or an admin must approve it')
  await expect(approve).toHaveCount(0) // two people: never your own request
  await expect(page.getByRole('button', { name: `Reject return of: ${item}` })).toBeVisible()
  await logOut(page)
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Lost and found' }).click()
  await approve.click()
  await expect(said(page).filter({ hasText: 'Return approved. The item is given back.' })).toBeVisible()
  await expect(approve).toHaveCount(0)
  await shot(page, info, '7-admin-approves-manager')
})
