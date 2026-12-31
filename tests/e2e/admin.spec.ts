import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe } from './helpers'

// Admin setup screen on the real app, at desktop and phone size. Each screen size uses its own new user and room.
// The readiness-rule switches are only looked at here (photos.spec flips R2 and puts it back; pytest tests/test_admin.py flips them).
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/admin-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

// The one-time secret: check its shape without printing it, then hide it before any screenshot.
async function seeSecretOnce(page: Page, shape: RegExp) {
  const box = page.getByTestId('secret')
  await expect(box).toBeVisible()
  expect(shape.test((await box.locator('.font-mono').textContent()) ?? '')).toBe(true)
  await box.getByRole('button', { name: 'I wrote it down. Hide it' }).click()
  await expect(box).toHaveCount(0)
}

test('admin sets up the hotel, users, rooms, and sees rules and checklist', async ({ page }, info) => {
  test.setTimeout(120_000)
  const p = info.project.name
  const part = (name: string) => page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name })

  await logIn(page, 'Admin A')
  // Hotel: saved values load into the form; saving them again works.
  await expect(page.getByRole('heading', { name: 'Hotel', exact: true })).toBeVisible()
  await expect(page.getByLabel('Hotel name')).toHaveValue('Demo Hotel A')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(said(page)).toHaveText('✓ Saved.')
  await shot(page, info, '1-hotel')

  // Website prices: samples until saved; the website then shows the saved ones.
  await part('Website prices').click()
  await expect(page.getByLabel('Standard Room, per night')).not.toHaveValue('')
  await page.getByLabel('Standard Room, per night').fill('5200')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByLabel('Standard Room, per night')).toHaveValue('5200')
  await expect(page.getByText('These are sample prices.')).toHaveCount(0)
  await shot(page, info, '1-website')
  const list = await page.request.get('/api/v1/website/prices')
  expect(await list.json()).toMatchObject({ standard: 5200, sample: false })

  // Users: add a phone user (PIN shown once), turn off, change the role, new PIN.
  // Added as Maintenance and turned off before becoming a Cleaner, so agent #1 never gives them a room
  // that cleaning.spec or frontdesk.spec expects a "Cleaner A…" to get.
  await part('Users').click()
  await expect(part('Users')).toHaveAttribute('aria-pressed', 'true')
  const helper = `Helper ${p}`
  const row = (name: string) => page.getByRole('row').filter({ has: page.getByText(name, { exact: true }) })
  const popup = page.getByRole('dialog')
  const addUser = page.getByRole('main').getByRole('button', { name: 'Add user' }).first()
  await addUser.click()
  await expect(popup.getByLabel('Name', { exact: true })).toBeFocused()
  await expect(popup.getByLabel('Role').locator('option')).toHaveText(['Select role', 'Cleaner', 'Maintenance', 'Manager', 'Supervisor', 'Front desk']) // one admin per hotel
  await popup.getByLabel('Name', { exact: true }).fill(helper)
  await popup.getByRole('button', { name: 'Add user' }).click()
  expect(await popup.getByLabel('Role').evaluate((e: HTMLSelectElement) => e.value === '' && e.validity.valueMissing)).toBe(true) // nothing is chosen for you
  await popup.getByLabel('Name', { exact: true }).fill(helper)
  await popup.getByLabel('Role').selectOption('maintenance')
  await expect(popup.getByText('No email needed.', { exact: false })).toBeVisible()
  await noSeriousAxe(page)
  await popup.getByRole('button', { name: 'Add user' }).click()
  await expect(page.getByTestId('secret')).toContainText('PIN:')
  await noSeriousAxe(page)
  await seeSecretOnce(page, /^\d{6}$/)
  await expect(said(page)).toContainText(`✓ ${helper} added`)
  const user = row(helper)
  await expect(user).toContainText('PIN login')
  await user.getByRole('button', { name: `Turn off ${helper}` }).click()
  await expect(said(page)).toContainText(`✓ ${helper} turned off`)
  await expect(user.getByText('Off', { exact: true })).toBeVisible()
  // Only phone roles in a phone user's role list.
  await user.getByRole('button', { name: `Edit ${helper}` }).click()
  await expect(popup.getByLabel('Role').locator('option')).toHaveText(['Cleaner', 'Maintenance'])
  await popup.getByLabel('Role').selectOption('staff')
  await popup.getByRole('button', { name: 'Save' }).click()
  await expect(said(page)).toContainText(`✓ ${helper} updated`)
  await expect(popup).toHaveCount(0)
  await expect(user.getByRole('cell', { name: 'Cleaner', exact: true })).toBeVisible()
  await expect(user.getByText('Off', { exact: true })).toBeVisible()
  await user.getByRole('button', { name: `New PIN for ${helper}` }).click()
  await seeSecretOnce(page, /^\d{6}$/)
  await expect(said(page)).toContainText(`✓ New PIN made for ${helper}`)

  // A web user needs an email; the password is shown once.
  const desk = `Desk ${p}`
  await addUser.click()
  await popup.getByLabel('Name', { exact: true }).fill(desk)
  await popup.getByLabel('Role').selectOption('front_desk')
  await popup.getByLabel('Email').fill(`desk-${p}@example.test`)
  await popup.getByRole('button', { name: 'Add user' }).click()
  await expect(page.getByTestId('secret')).toContainText(`Email: desk-${p}@example.test. Password:`)
  await seeSecretOnce(page, /^\S{12,}$/)
  await expect(row(desk)).toContainText(`desk-${p}@example.test`)
  await row(desk).getByRole('button', { name: `Edit ${desk}` }).click()
  await expect(popup.getByLabel('Role').locator('option')).toHaveText(['Manager', 'Supervisor', 'Front desk'])
  await page.keyboard.press('Escape')
  await expect(popup).toHaveCount(0)
  await expect(row(desk).getByRole('button', { name: `Edit ${desk}` })).toBeFocused()
  // The admin's own role is fixed and the admin cannot be deleted.
  await expect(row('Admin A').getByRole('button', { name: 'Delete Admin A' })).toHaveCount(0)
  await row('Admin A').getByRole('button', { name: 'Edit Admin A' }).click()
  await expect(popup.getByRole('combobox')).toHaveCount(0)
  await expect(popup).toContainText('Role: Admin')
  await popup.getByRole('button', { name: 'Cancel' }).click()
  await shot(page, info, '2-users')
  // Delete asks first, in the website's own popup. Cancel and Escape change nothing.
  page.on('dialog', () => { throw new Error('a browser popup') })
  const del = row(desk).getByRole('button', { name: `Delete ${desk}` })
  const sure = page.getByRole('alertdialog', { name: `Delete ${desk}?` })
  for (const leave of [() => sure.getByRole('button', { name: 'Cancel' }).click(), () => page.keyboard.press('Escape'), () => page.keyboard.press('Enter')]) {
    await del.click()
    await expect(sure).toContainText('This cannot be undone.')
    await expect(sure.getByRole('button', { name: 'Cancel' })).toBeFocused()
    await leave()
    await expect(sure).toHaveCount(0)
    await expect(del).toBeFocused()
    expect((await (await page.request.get('/api/v1/admin/users')).json()).some((u: { display_name: string }) => u.display_name === desk)).toBe(true)
  }
  await del.click()
  await noSeriousAxe(page)
  await sure.getByRole('button', { name: 'Delete' }).click()
  await expect(said(page)).toContainText(`✓ ${desk} deleted`)
  await expect(row(desk)).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Users' })).toBeFocused()

  // Rooms: add, then change the type. A taken number is refused. The rest is in rooms.spec.ts.
  await part('Rooms').click()
  const number = p === 'desktop' ? '901' : '902'
  await page.getByRole('button', { name: 'Add room' }).click()
  const roomBox = page.getByRole('dialog')
  // Only digits, 4 at most, go in.
  await roomBox.getByLabel('Room number').pressSequentially(`ugy${number}`)
  await roomBox.getByLabel('Room number').fill('12054') // pasted: refused whole, never cut to 1205
  await expect(roomBox.getByLabel('Room number')).toHaveValue(number)
  await roomBox.getByLabel('Floor').fill('9')
  await roomBox.getByLabel('Room type').selectOption('standard')
  await roomBox.getByRole('button', { name: 'Add room' }).click()
  await expect(said(page)).toContainText(`✓ Room ${number} added`)
  const room = page.getByRole('listitem').filter({ has: page.getByText(`Room ${number}`, { exact: true }) })
  await expect(room).toContainText('Standard Room · Vacant')
  await expect(room).toContainText('Dirty')
  await room.getByRole('button', { name: `Edit room ${number}` }).click()
  await expect(roomBox.getByRole('heading', { name: `Edit room ${number}` })).toBeVisible()
  await expect(roomBox.getByLabel('Room number')).toHaveValue(number)
  await roomBox.getByLabel('Room type').selectOption('regular')
  await roomBox.getByRole('button', { name: 'Update room' }).click()
  await expect(room).toContainText('Regular Suite')
  await room.getByRole('button', { name: `Edit room ${number}` }).click()
  await roomBox.getByLabel('Room number').fill('101')
  await roomBox.getByLabel('Floor').fill('1')
  await roomBox.getByRole('button', { name: 'Update room' }).click()
  await expect(roomBox.getByRole('alert')).toContainText('This hotel already has a room with this number.')
  await roomBox.getByRole('button', { name: 'Cancel' }).click()
  await expect(roomBox).toHaveCount(0)
  await shot(page, info, '3-rooms')

  // Rules: R2 (photos) off and R3 (inspection) on, as the seed made them (photos.spec turns R2 on and off: a new version each time).
  await part('Readiness rules').click()
  await expect(page.getByText(/^Rules version \d+$/)).toBeVisible()
  await expect(page.getByRole('switch', { name: 'Turn R2 on' })).toHaveAttribute('aria-checked', 'false')
  await expect(page.getByRole('switch', { name: 'Turn R3 off' })).toHaveAttribute('aria-checked', 'true')
  await shot(page, info, '4-rules')

  // Checklist: view only, five Must do items and one Optional.
  await part('Checklist').click()
  await expect(page.getByRole('main').getByRole('listitem')).toHaveCount(6)
  await expect(page.getByRole('main').getByText('Optional')).toHaveCount(1)
  await shot(page, info, '5-checklist')
})

// Bugs 41 to 43: the time zone list, the PMS words and the days fields.
test('hotel settings: time zone is found by city or country, and days have limits', async ({ page }, info) => {
  await logIn(page, 'Admin A')
  const zone = page.getByRole('combobox', { name: 'Time zone' })
  const list = page.getByRole('listbox', { name: 'Time zone' })
  await expect(zone).toHaveValue('Asia/Kolkata')
  await expect(page.getByText('India, UTC+05:30 now')).toBeVisible()
  const sent: Record<string, unknown>[] = []
  await page.route('**/api/v1/admin/hotel', (r) => { if (r.request().method() === 'POST') sent.push(r.request().postDataJSON()); return r.continue() })
  const save = page.getByRole('button', { name: 'Save' })
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 740 })
    await zone.click()
    await expect(list.getByRole('option', { selected: true })).toContainText('Asia/Kolkata') // opens at the saved one
    const [f, l] = [(await zone.boundingBox())!, (await list.boundingBox())!]
    expect(l.y).toBeGreaterThanOrEqual(f.y + f.height) // below the field, so never over the banner or the tabs
    expect([Math.round(l.x), Math.round(l.width)]).toEqual([Math.round(f.x), Math.round(f.width)])
    expect(l.y + l.height).toBeLessThanOrEqual(740)
    expect(l.height).toBeLessThanOrEqual(260)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await zone.fill('s')
    expect(await list.getByRole('option').count()).toBeGreaterThan(20)
    await zone.fill('India')
    await expect(list.getByRole('option').first()).toHaveText('Asia/KolkataIndiaUTC+05:30') // before Indiana in the USA
    await noSeriousAxe(page)
    if (process.env.HK_E2E_EVIDENCE) await page.screenshot({ path: `test-results/evidence/admin-zone-${width}-${info.project.name}.png` })
    await zone.press('Escape')
    await expect(list).toHaveCount(0)
    await expect(zone).toHaveValue('Asia/Kolkata')
  }
  await zone.fill('Atlantis')
  await expect(list).toContainText('No time zone found')
  await save.click()
  expect(await zone.evaluate((e: HTMLInputElement) => e.validationMessage)).toBe('Pick a time zone from the list.')
  expect(sent).toEqual([])
  await zone.fill('kolkata')
  await zone.press('ArrowDown')
  await zone.press('ArrowUp')
  await zone.press('Enter')
  await expect(zone).toHaveValue('Asia/Kolkata')
  expect(sent).toEqual([]) // Enter in the list picks, it does not save

  await expect(page.getByLabel('Room status sent to hotel software (PMS) when a room is ready')).toBeVisible()
  await expect(page.getByText('No PMS connected. This setting is not used now.')).toBeVisible()
  await expect(page.getByText('Empty = hotel policy: 30 days. Valuable items are always kept at least 90 days.')).toBeVisible()
  for (const [label, good] of [['Keep photos for (days)', '90'], ['Keep lost items for (days)', '']]) {
    const days = page.getByLabel(label)
    for (const bad of ['0', '-1', '1.5', '3651']) {
      await days.fill(bad)
      await save.click()
      expect(await days.evaluate((e: HTMLInputElement) => e.validity.valid), `${label} ${bad}`).toBe(false)
    }
    await days.fill(good)
  }
  expect(sent).toEqual([])
  await save.click()
  await expect(said(page)).toHaveText('✓ Saved.')
  expect(sent[0]).toMatchObject({ time_zone: 'Asia/Kolkata', photo_keep_days: 90, lost_item_hold_days: null })
})

// Bugs 44 to 46: extras on and off, the currency and the free cancellation days. Puts everything back at the end.
test('website prices: an extra goes off and on with its old price, and the currency warns', async ({ page }, info) => {
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Website prices' }).click()
  const pickup = page.getByRole('switch', { name: 'Offer airport pickup' })
  const price = page.getByLabel('Airport pickup, price per booking')
  const save = page.getByRole('button', { name: 'Save' })
  const onSite = async () => (await (await page.request.get('/api/v1/website/prices')).json()).pickup
  await expect(pickup).toBeChecked()
  await expect(price).toHaveValue('1500')
  await expect(price.locator('xpath=../..')).toContainText('₹1,500')
  await price.fill('')
  await save.click()
  expect(await price.evaluate((e: HTMLInputElement) => e.validity.valueMissing)).toBe(true) // On needs a price
  await price.fill('1500')
  await pickup.click()
  await expect(price).toHaveCount(0)
  await save.click()
  await expect(said(page)).toHaveText('✓ Saved.')
  expect(await onSite()).toBeNull()
  await page.reload()
  await expect(pickup).not.toBeChecked()
  await pickup.click()
  await expect(price).toHaveValue('1500') // the old price is back
  await save.click()
  await expect(said(page)).toHaveText('✓ Saved.')
  expect(await onSite()).toBe(1500)

  const currency = page.getByLabel('Currency')
  await expect(currency.locator('option')).toHaveText(['INR (₹) - Indian Rupee', 'USD ($) - US Dollar', 'EUR (€) - Euro', 'GBP (£) - British Pound', 'AED (AED) - United Arab Emirates Dirham'])
  await currency.selectOption('USD')
  await expect(page.getByText('Prices are not converted. Please check every price.')).toBeVisible()
  await expect(page.getByText('Saved.')).toHaveCount(0) // not saved yet
  await expect(price).toHaveValue('1500')
  await expect(page.getByText('Guests see: $1,500')).toBeVisible()

  const days = page.getByLabel('Free cancellation until (days before check-in)')
  for (const [n, text] of [['1', '1 = guest can cancel online up to 1 day before check-in'], ['2', '2 = guest can cancel online up to 2 days before check-in']]) {
    await days.fill(n)
    await expect(page.getByText(text)).toBeVisible()
  }
  await noSeriousAxe(page)
  if (process.env.HK_E2E_EVIDENCE) await page.screenshot({ path: `test-results/evidence/admin-prices-${info.project.name}.png`, fullPage: true })
  for (const bad of ['', '0', '-1', '1.5', '61']) {
    await days.fill(bad)
    await save.click()
    expect(await days.evaluate((e: HTMLInputElement) => e.validity.valid), bad).toBe(false)
  }
  await currency.selectOption('INR')
  await expect(page.getByText('Prices are not converted.', { exact: false })).toHaveCount(0)
})

type FakeUser = { id: string; display_name: string; role: string; email: string | null; is_active: boolean; has_pin: boolean; locked: boolean; waiting: boolean; you: boolean; has_work: boolean }
const uuid = (n: number) => `11111111-1111-4111-8111-${String(n).padStart(12, '0')}`
const fake = (n: number, display_name: string, role: string, more: Partial<FakeUser> = {}): FakeUser =>
  ({ id: uuid(n), display_name, role, email: ['staff', 'maintenance'].includes(role) ? null : `u${n}@example.test`, is_active: true, has_pin: false, locked: false, waiting: false, you: false, has_work: false, ...more })
const openUsers = async (page: Page, users: FakeUser[], sent: string[]) => {
  await page.route('**/api/v1/admin/users', (r) => r.fulfill({ json: users }))
  // nothing in these tests may change a real user
  await page.route(/\/api\/v1\/admin\/users\/.+/, (r) => { sent.push(r.request().url().replace(/.*users/, '') + r.request().postData()); return r.fulfill({ json: {} }) })
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Users', exact: true }).click()
}

test('users: your own row, a role before Approve, and no delete with work history', async ({ page }, info) => {
  const sent: string[] = []
  await openUsers(page, [fake(1, 'Admin A', 'admin', { you: true, has_work: true }), fake(2, 'Cleaner A1', 'staff', { has_work: true }), fake(3, 'Supervisor A', 'supervisor', { has_work: true }),
    fake(4, 'Cleaner A2', 'staff'), fake(5, 'Maintenance A1', 'maintenance'), fake(6, 'Front Desk A', 'front_desk'), fake(7, 'New Person', 'front_desk', { waiting: true, is_active: false })], sent)
  const row = (name: string) => page.getByRole('row').filter({ has: page.getByText(name, { exact: true }) })

  // Work history: the same for a cleaner and a supervisor.
  for (const name of ['Cleaner A1', 'Supervisor A']) {
    const del = row(name).getByRole('button', { name: `Delete ${name}` })
    await expect(del).toHaveText('Delete') // short to see, the full text for screen readers
    await expect(del).toBeDisabled()
    await expect(del).toHaveAccessibleDescription('Has work history. Turn off instead.')
    await expect(row(name)).toContainText('Has work history. Turn off instead.')
    await del.dispatchEvent('click')
    await expect(page.getByRole('alertdialog')).toHaveCount(0)
  }
  for (const name of ['Cleaner A2', 'Maintenance A1', 'Front Desk A']) await expect(row(name).getByRole('button', { name: `Delete ${name}` })).toBeEnabled()

  // Your own row.
  const mine = row('You')
  await expect(mine).toHaveCount(1)
  await expect(mine).toContainText('Admin A')
  await expect(mine.getByRole('button')).toHaveText(['Edit', 'New password'])
  await shot(page, info, 'users-table')

  // Waiting: no role, no Approve.
  await page.getByRole('button', { name: 'Unapproved 1' }).click()
  const [role, approve] = [page.getByLabel('Role of New Person'), page.getByRole('button', { name: 'Approve New Person' })]
  await expect(role.locator('option:checked')).toHaveText('Select role')
  await expect(approve).toHaveText('Approve')
  await expect(approve).toBeDisabled()
  await role.focus()
  await page.keyboard.press('Enter')
  expect(sent).toEqual([])
  await shot(page, info, 'users-waiting')
  await role.selectOption('supervisor')
  await approve.click()
  await expect(said(page)).toContainText('✓ New Person approved.')
  expect(sent).toEqual([`/${uuid(7)}{"role":"supervisor","is_active":true}`])
  await page.getByRole('button', { name: 'Decline New Person' }).click()
  await expect(said(page)).toContainText('✓ New Person declined')
  expect(sent[1]).toBe(`/${uuid(7)}/delete{}`)

  await page.getByRole('button', { name: /^Approved/ }).click()
  await mine.getByRole('button', { name: 'New password for Admin A' }).click() // Profile: it asks for the current password
  await expect(page.getByLabel('Current password')).toBeVisible()
  await expect(page).toHaveURL('/admin/profile')
  expect(sent.length).toBe(2)
})

test('users: tab, role, search and pages work together; a message is always seen', async ({ page }) => {
  test.setTimeout(90_000)
  const sent: string[] = []
  const users = [fake(1, 'Admin A', 'admin', { you: true }), ...Array.from({ length: 28 }, (_, i) => fake(10 + i, `Cleaner ${String(i + 1).padStart(2, '0')}`, 'staff')),
    fake(50, 'Asha Rao', 'front_desk'), fake(51, 'Ravi', 'front_desk', { email: 'asha.ravi@example.test' }), fake(52, 'Asha Manager', 'manager', { is_active: false }),
    fake(60, 'Asha New', 'front_desk', { waiting: true, is_active: false }), fake(61, 'Other New', 'front_desk', { waiting: true, is_active: false })]
  await openUsers(page, users, sent)
  const names = () => page.getByRole('row').locator('td:first-child > span:first-child').allTextContents()
  const role = page.getByRole('combobox', { name: 'Role', exact: true })
  const search = page.getByRole('searchbox', { name: 'Search' })
  await expect(page.getByRole('button', { name: 'Approved 32', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('button', { name: 'Unapproved 2', exact: true })).toBeVisible()
  await expect(role.locator('option')).toHaveText(['All roles', 'Admin', 'Manager', 'Supervisor', 'Front desk', 'Cleaner', 'Maintenance'])
  expect(await names()).toHaveLength(25)
  await expect(page.getByText('Page 1 of 2')).toBeVisible()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByText('Page 2 of 2')).toBeVisible()
  expect(await names()).toHaveLength(7)

  // A message is on the screen wherever you are on the page, and in a live region.
  await page.getByRole('button', { name: 'Previous', exact: true }).click()
  const last = page.getByRole('button', { name: 'Turn off Cleaner 24' })
  await last.scrollIntoViewIfNeeded()
  await last.click()
  await expect(said(page)).toContainText('✓ Cleaner 24 turned off')
  await expect(said(page).locator('p')).toBeInViewport({ ratio: 1 })
  await page.evaluate(() => scrollTo(0, 0))
  await expect(said(page).locator('p')).toBeInViewport({ ratio: 1 })
  await said(page).getByRole('button', { name: 'Close' }).click()
  await expect(said(page)).toHaveCount(0)

  await search.fill(' ASHA ') // name or email, capitals do not matter
  await expect.poll(names).toEqual(['Asha Rao', 'Ravi', 'Asha Manager'])
  await role.selectOption('front_desk')
  await expect.poll(names).toEqual(['Asha Rao', 'Ravi'])
  await expect(page.getByText('2 users', { exact: true })).toBeVisible()
  await expect(page).toHaveURL('/admin/users?role=front_desk') // never the searched name
  await page.getByRole('button', { name: 'Unapproved 2', exact: true }).click()
  await expect(page.getByText('Asha New')).toBeVisible() // people who wait have no role yet
  await expect(page.getByText('Other New')).toHaveCount(0)
  await search.fill('nobody like this')
  await expect(page.getByText('No users found')).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByText('Other New')).toBeVisible()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Unapproved 2', exact: true })).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'Approved 32', exact: true }).click()
  await expect(role).toHaveValue('front_desk')
  await page.reload()
  await expect(role).toHaveValue('front_desk')
  await expect.poll(names).toEqual(['Asha Rao', 'Ravi'])
  await role.selectOption('supervisor')
  await expect(page.getByText('No users found')).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page).toHaveURL('/admin/users')

  for (const width of [360, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${width}px`).toBe(true)
    await noSeriousAxe(page)
    if (process.env.HK_E2E_SHOTS) await page.screenshot({ path: `${process.env.HK_E2E_SHOTS}/users-${width}.png` })
  }
  await page.setViewportSize({ width: 360, height: 640 })
  await page.getByRole('main').getByRole('button', { name: 'Add user' }).click()
  await expect(page.getByRole('dialog')).toBeInViewport({ ratio: 1 })
  if (process.env.HK_E2E_SHOTS) await page.screenshot({ path: `${process.env.HK_E2E_SHOTS}/users-add-360.png` })
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: 'Delete Cleaner 01' }).click()
  if (process.env.HK_E2E_SHOTS) await page.screenshot({ path: `${process.env.HK_E2E_SHOTS}/users-delete-360.png` })
  expect(sent.length).toBe(1)
})
