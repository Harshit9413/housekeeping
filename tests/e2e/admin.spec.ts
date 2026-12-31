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
  // Added as Maintenance and turned off before becoming a Room attendant, so agent #1 never gives them a room
  // that cleaning.spec or frontdesk.spec expects a "Cleaner A…" to get.
  await part('Users').click()
  await expect(part('Users')).toHaveAttribute('aria-pressed', 'true')
  const helper = `Helper ${p}`
  await page.getByLabel('Name', { exact: true }).fill(helper)
  await page.getByLabel(/^Role(?! of)/).selectOption('maintenance')
  await expect(page.getByText('No email needed.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Add user' }).click()
  await expect(page.getByTestId('secret')).toContainText('PIN:')
  await seeSecretOnce(page, /^\d{6}$/)
  const user = page.getByRole('listitem').filter({ has: page.getByText(helper, { exact: true }) })
  await expect(user).toContainText('Logs in with a PIN · On')
  await user.getByRole('button', { name: `Turn off ${helper}` }).click()
  await expect(user).toContainText('Off (cannot log in)')
  // Only phone roles in a phone user's role list.
  await expect(user.getByLabel(`Role of ${helper}`).locator('option')).toHaveText(['Room attendant', 'Maintenance'])
  await user.getByLabel(`Role of ${helper}`).selectOption('staff')
  await expect(said(page)).toHaveText('✓ Saved.')
  await expect(user.getByLabel(`Role of ${helper}`)).toHaveValue('staff')
  await expect(user).toContainText('Off (cannot log in)')
  await user.getByRole('button', { name: `New PIN for ${helper}` }).click()
  await expect(said(page)).toHaveText(`✓ New PIN made for ${helper}.`)
  await seeSecretOnce(page, /^\d{6}$/)

  // A web user needs an email; the password is shown once.
  await page.getByLabel('Name', { exact: true }).fill(`Desk ${p}`)
  await page.getByLabel(/^Role(?! of)/).selectOption('front_desk')
  await page.getByLabel('Email').fill(`desk-${p}@example.test`)
  await page.getByRole('button', { name: 'Add user' }).click()
  await expect(page.getByTestId('secret')).toContainText(`Email: desk-${p}@example.test. Password:`)
  await seeSecretOnce(page, /^\S{12,}$/)
  await expect(page.getByRole('listitem').filter({ has: page.getByText(`Desk ${p}`, { exact: true }) })).toContainText(`desk-${p}@example.test · On`)
  // One admin per hotel: no list offers Admin.
  await expect(page.getByLabel(/^Role(?! of)/).locator('option')).toHaveText(['Room attendant', 'Maintenance', 'Manager', 'Supervisor', 'Front desk'])
  await expect(page.getByLabel(`Role of Desk ${p}`).locator('option')).toHaveText(['Manager', 'Supervisor', 'Front desk'])
  // The admin's own role is fixed and the admin cannot be deleted.
  await expect(page.getByRole('listitem').filter({ has: page.getByText('Admin A', { exact: true }) })).toContainText('Role: Admin')
  await expect(page.getByLabel('Role of Admin A')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Delete Admin A' })).toHaveCount(0)
  await shot(page, info, '2-users')
  // Delete asks first: No keeps the person, Yes removes them.
  const del = page.getByRole('button', { name: `Delete Desk ${p}` })
  page.once('dialog', (d) => d.dismiss())
  await del.click()
  await expect(del).toBeVisible()
  page.once('dialog', (d) => d.accept())
  await del.click()
  await expect(said(page)).toHaveText(`✓ Desk ${p} was deleted.`)
  await expect(page.getByText(`Desk ${p}`, { exact: true })).toHaveCount(0)

  // Rooms: add, then change the type. A taken number is refused.
  await part('Rooms').click()
  const number = p === 'desktop' ? '901' : '902'
  // Only digits, 3 at most, go in. Floor 26 is not sent.
  await page.getByLabel('Room number').pressSequentially(`ugy${number}5`)
  await expect(page.getByLabel('Room number')).toHaveValue(number)
  await page.getByLabel('Room number').fill('1205') // pasted: refused whole, never cut to 120
  await expect(page.getByLabel('Room number')).toHaveValue(number)
  await page.getByLabel('Floor').fill('26')
  await page.getByRole('button', { name: 'Save' }).click()
  expect(await page.getByLabel('Floor').evaluate((e: HTMLInputElement) => e.validity.rangeOverflow)).toBe(true)
  await expect(page.getByText(`Room ${number}`, { exact: true })).toHaveCount(0)
  await page.getByLabel('Floor').fill('9')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(said(page)).toHaveText(`✓ Room ${number} saved.`)
  const room = page.getByRole('listitem').filter({ has: page.getByText(`Room ${number}`, { exact: true }) })
  await expect(room).toContainText('Floor 9 · Standard Room')
  await expect(room).toContainText('Vacant · Dirty')
  await room.getByRole('button', { name: `Change room ${number}` }).click()
  await expect(page.getByRole('heading', { name: `Change room ${number}` })).toBeVisible()
  // The form is far above this card: Change must bring it into view, ready to type.
  await expect(page.getByLabel('Room number')).toBeFocused()
  await expect(page.getByLabel('Room number')).toBeInViewport()
  await expect(page.getByLabel('Room number')).toHaveValue(number)
  await expect(page.getByLabel('Room type').locator('option')).toHaveText(['Standard Room', 'Regular Suite', 'Suite Deluxe'])
  await page.getByLabel('Room type').selectOption('regular')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(room).toContainText('Floor 9 · Regular Suite')
  await page.getByLabel('Room number').fill('101')
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'This hotel already has a room with this number.' })).toBeVisible()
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
