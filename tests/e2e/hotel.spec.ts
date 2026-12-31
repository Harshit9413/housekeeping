import { expect, type Page, test } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Scroll through the page: every part arrives, nothing is wider than the screen, every photo loads.
async function seeAll(page: Page) {
  const parts = page.locator('[data-r]')
  for (const part of await parts.all()) {
    await part.scrollIntoViewIfNeeded()
    await part.evaluate((el) => el.scrollIntoView({ block: 'center' }))
    await expect(part).toHaveAttribute('data-on')
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)

  // Every photo really loads.
  for (const img of await page.locator('img').all())
    await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBeGreaterThan(0)
}

const day = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10)

test('hotel website: every part arrives on scroll, booking asks the front desk', async ({ page }, info) => {
  await page.goto('/hotel/')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/Enjoy Your\s*Dream Vacation/)

  // The review is far below the first screen: it waits, then arrives.
  await expect(page.locator('[data-r]').last()).not.toHaveAttribute('data-on')
  await seeAll(page)

  // The backgrounds move for as long as the page is open; stop them so axe reads a still page.
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await page.getByRole('button', { name: 'Book Your Room' }).first().click()
  await expect(search.getByLabel('Check-in date')).toBeFocused()
  await search.getByLabel('Check-in date').fill(day(90))
  await search.getByLabel('Check-out date').fill(day(92))
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  // The answer comes before any name or email. No deluxe room here (admin.spec.ts may have added a regular one).
  const found = page.getByRole('region', { name: 'Rooms for your dates' })
  await expect(found.getByRole('heading')).toBeFocused()
  await expect(found.getByRole('listitem').filter({ hasText: 'Standard Room' })).toContainText(/₹[\d,]+ for 2 nights/)
  await expect(found).toContainText('Free cancellation until')
  const deluxe = found.getByRole('listitem').filter({ hasText: 'Suite Deluxe' })
  await expect(deluxe).toContainText('Sold out')
  await expect(deluxe.getByRole('button')).toHaveCount(0)
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('found.png') })
  await found.getByRole('button', { name: 'Book Now for these dates: Standard Room' }).click()
  await expect(dialog.getByRole('combobox')).toHaveValue('standard')
  await expect(dialog.getByLabel('Check-in date')).toHaveValue(day(90))
  await expect(dialog.getByLabel('Check-out date')).toHaveValue(day(92))
  await page.screenshot({ path: info.outputPath('ask.png') })
  await noSeriousAxe(page)
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await search.getByLabel('Check-out date').fill(day(93)) // other dates: the old answer goes away
  await expect(found).toBeHidden()
  await page.getByRole('button', { name: 'Book Now: Suite Deluxe' }).click()
  await expect(page.locator('html')).toHaveCSS('overflow-y', 'hidden') // the page behind the pop-up stays still
  await expect(dialog.getByRole('combobox')).toHaveValue('deluxe')
  await page.keyboard.press('Escape')
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('hotel.png'), fullPage: true })
})

test('hotel website: Book Your Room shows the search bar and asks for the dates', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  for (const [width, height] of [[360, 740], [892, 800], [1568, 900]]) {
    await page.setViewportSize({ width, height })
    await page.emulateMedia({ reducedMotion: width === 892 ? 'no-preference' : 'reduce' }) // both ways to scroll
    await page.goto('/hotel/')
    await page.evaluate(() => sessionStorage.clear())
    await page.reload()
    const search = page.getByRole('form', { name: 'Find a room' })
    const words = search.getByRole('status').filter({ hasText: 'Select your dates to see available rooms' })
    const [checkIn, checkOut] = [search.getByLabel('Check-in date'), search.getByLabel('Check-out date')]
    const book = page.getByRole('button', { name: 'Book Your Room' }).first()
    const inView = () => search.evaluate((f) => { const b = f.getBoundingClientRect(); return b.top >= 0 && b.bottom <= innerHeight })
    await expect(checkIn).toHaveAttribute('min', /./) // the page has started
    await expect(words).toHaveCount(0)
    for (let i = 0; i < 2; i++) { // again after scrolling away: the same, and the words only once
      await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' }))
      await book.click()
      await expect(words, `${width}`).toHaveCount(1)
      await expect(checkIn).toBeFocused()
      await expect.poll(inView, `${width}`).toBe(true)
    }
    expect((await words.boundingBox())!.y).toBeLessThan((await checkIn.boundingBox())!.y)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
    if (width !== 892) await noSeriousAxe(page)
    await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? test.info().outputPath('.')}/ask-${width}.png` })
    await checkIn.fill(day(90))
    await expect(words).toHaveCount(1) // one date is not enough
    await checkOut.fill(day(92))
    await expect(words).toHaveCount(0)
    await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' }))
    await book.click() // both dates are there: only the search bar
    await expect(checkIn).toBeFocused()
    await expect.poll(inView, `${width}`).toBe(true)
    await expect(words).toHaveCount(0)
  }
  expect(errors).toEqual([])
})

test('hotel website: rooms are Available or Sold out, never "Free"', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  let totals: Record<string, number> = { any: 54000, standard: 54000 }
  await page.route('**/api/v1/website/free?*', (r) => r.fulfill({ json: { currency: 'INR', sample: true, extras: {}, nights: 12, cancel_until: day(58), totals } }))
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' }), found = page.getByRole('region')
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  await search.getByLabel('Check-in date').fill(day(60))
  await search.getByLabel('Check-out date').fill(day(72))
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  const row = (name: string) => found.getByRole('listitem').filter({ hasText: name })
  await expect(row('Standard Room')).toContainText('Available')
  await expect(row('Standard Room')).toContainText('₹54,000 for 12 nights')
  await expect(row('Standard Room').getByRole('button', { name: /^Book Now/ })).toBeVisible()
  for (const name of ['Regular Suite', 'Suite Deluxe']) {
    await expect(row(name)).toContainText('Sold out')
    await expect(row(name)).not.toContainText('₹')
    await expect(row(name).getByRole('button')).toHaveCount(0)
  }
  await expect(found.filter({ hasText: 'Sold out' })).toContainText(/Free cancellation until \d+/)
  expect((await found.filter({ hasText: 'Sold out' }).innerText()).match(/free/gi)).toHaveLength(1) // only the cancellation
  await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? test.info().outputPath('.')}/found-${page.viewportSize()!.width}.png` })
  totals = {}
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(found.getByRole('heading', { name: 'No room is available for these dates' })).toBeVisible()
  await expect(found.getByRole('button', { name: /^Book Now/ })).toHaveCount(0)
})

test('hotel website: more than 2 guests per room is refused, in the search and in the form', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  const found = page.getByRole('region', { name: 'Rooms for your dates' })
  const tooMany = 'Each room is for 2 guests, children included.'
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./) // the page has started: typing before that is lost
  await search.getByLabel('Check-in date').fill(day(90))
  await search.getByLabel('Check-out date').fill(day(92))
  await search.getByLabel('Adults').fill('9')
  await search.getByLabel('Children').fill('9')
  await expect(page.getByRole('alert').filter({ hasText: tooMany })).toBeVisible() // at once
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: tooMany })).toBeVisible()
  await expect(found).toHaveCount(0)
  await noSeriousAxe(page)
  await search.getByLabel('Adults').fill('2')
  await search.getByLabel('Children').fill('0')
  await expect(page.getByRole('alert').filter({ hasText: tooMany })).toHaveCount(0) // gone as soon as it fits
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await found.getByRole('button', { name: 'Book Now for these dates: Standard Room' }).click()
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await dialog.getByLabel('Your name').fill('Fake Guest')
  await dialog.getByLabel('Email').fill('guest@example.test')
  await expect(dialog.getByText(/^Total/)).toBeVisible()
  await dialog.getByLabel('Adults').fill('9')
  await expect(dialog.getByRole('alert')).toContainText(tooMany)
  await expect(dialog.getByText(/^Total/)).toHaveCount(0) // no price for a stay that cannot be booked
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(dialog.getByRole('alert')).toContainText(tooMany)
  await noSeriousAxe(page)
  await dialog.getByLabel('Adults').fill('2')
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await expect(dialog.getByText(/^Total/)).toBeVisible()

  // Three sends in the same moment (faster than any redraw): one request.
  let sends = 0
  await page.route('**/api/v1/website/requests', (r) => { sends++; return r.fulfill({ status: 409, json: { code: 'ALREADY_SENT' } }) })
  await dialog.getByRole('button', { name: 'Send request' }).evaluate((b: HTMLButtonElement) => { b.click(); b.click(); b.click() })
  await expect(dialog.getByRole('alert')).toContainText('We already have this booking')
  expect(sends).toBe(1)
})

for (const timezoneId of ['Pacific/Kiritimati', 'Pacific/Pago_Pago']) // never the same date, so one of them differs from the hotel's
  test(`hotel website: the first date to book is the hotel's today, seen from ${timezoneId}`, async ({ browser }, info) => {
    const context = await browser.newContext({ timezoneId, baseURL: info.project.use.baseURL })
    const page = await context.newPage()
    await page.goto('/hotel/')
    const { today } = await (await page.request.get('/api/v1/website/prices')).json()
    await expect(page.getByRole('form', { name: 'Find a room' }).getByLabel('Check-in date')).toHaveAttribute('min', today)
    await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
    await expect(page.getByRole('dialog').getByLabel('Check-in date')).toHaveAttribute('min', today)
    await context.close()
  })

test('hotel website: one adult may book several rooms, 2 guests per room at most, in the search and in the form', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  let sends = 0 // counted and stopped here
  await page.route('**/api/v1/website/requests', (r) => { sends++; return r.fulfill({ status: 400, json: { code: 'TOO_MANY_GUESTS' } }) })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  const many = 'Each room is for 2 guests, children included.'
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./) // the page has started: typing before that is lost
  for (const form of [search, dialog]) {
    if (form === dialog) {
      await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
      await dialog.getByLabel('Your name').fill('Fake Guest')
      await dialog.getByLabel('Email').fill('guest@example.test')
    }
    await form.getByLabel('Check-in date').fill(day(90))
    await form.getByLabel('Check-out date').fill(day(92))
    const alert = (form === dialog ? dialog : page).getByRole('alert').filter({ hasText: /Each room/ })
    const boxes = ['Rooms', 'Adults', 'Children'].map((name) => form.getByRole('spinbutton', { name }))
    for (const [numbers, says] of [
      ['310', ''], ['910', ''], ['312', ''], ['321', ''], ['110', ''], ['111', ''], ['330', ''], ['333', ''], ['240', ''], ['121', many], ['199', many],
    ] as const) {
      for (const [i, box] of boxes.entries()) await box.fill(numbers[i])
      if (says) await expect(alert, numbers).toContainText(says)
      else await expect(alert, numbers).toHaveCount(0)
      for (const [i, box] of boxes.entries()) await expect(box, numbers).toHaveValue(numbers[i]) // never changed for the guest
      if (form === dialog) await expect(dialog.getByText(/^Total/), numbers).toHaveCount(says ? 0 : 1)
    }
    for (const [i, box] of boxes.entries()) await box.fill('121'[i])
    await form.getByLabel('Children').press('Enter') // Send and Search do nothing while the numbers are wrong
    await expect(alert).toContainText(many)
    await expect(page.getByRole('region', { name: 'Rooms for your dates' })).toHaveCount(0)
  }
  await noSeriousAxe(page)
  expect(sends).toBe(0)
  // The server's own answer (its check does not depend on this page) has words too.
  for (const [i, label] of ['Rooms', 'Adults', 'Children'].entries()) await dialog.getByRole('spinbutton', { name: label }).fill('110'[i])
  await expect(dialog.getByText(/^Total/)).toBeVisible()
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(dialog.getByRole('alert')).toContainText(many)
  expect(sends).toBe(1)
})

test('hotel website: a later check-in moves the check-out, in the search and in the form', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./) // the page has started: typing before that is lost
  for (const form of [search, dialog]) {
    if (form === dialog) await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
    const [checkIn, checkOut] = [form.getByLabel('Check-in date'), form.getByLabel('Check-out date')]
    await checkIn.fill(day(90))
    await checkOut.fill(day(92))
    await checkIn.fill(day(91)) // still before check-out: nothing moves
    await expect(checkOut).toHaveValue(day(92))
    await checkIn.fill(day(92)) // the same day is no stay
    await expect(checkOut).toHaveValue(day(93))
    await checkIn.fill(day(95))
    await expect(checkOut).toHaveValue(day(96))
    await checkIn.fill(day(90)) // earlier again, or a half-typed date is now complete: the check-out the guest chose is back
    await expect(checkOut).toHaveValue(day(92))
  }
})

test('hotel website: the logo opens the home page', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const from of ['rooms', 'contact', 'restaurant']) {
    await page.goto(`/hotel/${from}/`)
    const logo = page.getByRole('link', { name: 'Demo Hotel A', exact: true })
    if (from === 'rooms') { // with the keyboard: the first thing on the page, and you can see where you are
      await page.keyboard.press('Tab')
      await expect(logo).toBeFocused()
      await expect(logo).toHaveCSS('outline-style', 'solid')
      await page.keyboard.press('Enter')
    } else await logo.click()
    await expect(page).toHaveURL(/\/hotel\/?$/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(/Dream Vacation/)
  }
})

const KEPT = 'hk-hotel-search'
type Form = ReturnType<Page['getByRole']>
async function sees(form: Form, [arrive, leave, rooms, adults, children]: string[]) {
  await expect(form.getByLabel('Check-in date')).toHaveValue(arrive)
  await expect(form.getByLabel('Check-out date')).toHaveValue(leave)
  for (const [name, n] of [['Rooms', rooms], ['Adults', adults], ['Children', children]]) await expect(form.getByRole('spinbutton', { name })).toHaveValue(n)
}

test('hotel website: a search is kept after a refresh, Back and on the Rooms page', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) }) // a hydration error is one of these
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  const found = page.getByRole('region', { name: 'Rooms for your dates' })
  const rooms = page.getByRole('navigation').getByRole('link', { name: 'Rooms', exact: true })
  const empty = ['', '', '1', '2', '0']
  const mine = [day(90), day(93), '2', '3', '1']

  await page.goto('/hotel/')
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  await sees(search, empty) // no earlier search
  await search.getByLabel('Check-in date').fill(mine[0])
  await search.getByLabel('Check-out date').fill(mine[1])
  for (const [i, name] of ['Rooms', 'Adults', 'Children'].entries()) await search.getByRole('spinbutton', { name }).fill(mine[i + 2])
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(found.getByRole('heading')).toBeFocused()
  expect(Object.keys(JSON.parse((await page.evaluate((k) => sessionStorage.getItem(k), KEPT))!)).sort()).toEqual(['adults', 'arrive', 'children', 'leave', 'rooms'])

  let asked = page.waitForResponse('**/api/v1/website/free?*') // asked again, never shown from storage
  await page.reload()
  await asked
  await sees(search, mine)
  await expect(found).toContainText('for 3 nights')
  await expect(found.getByRole('heading')).not.toBeFocused() // the page does not jump by itself
  await found.getByRole('button', { name: 'Book Now for these dates: Standard Room' }).click()
  await sees(dialog, mine)
  await page.keyboard.press('Escape')

  await rooms.click()
  await page.getByRole('button', { name: 'Book Now: Regular Suite' }).click()
  await expect(dialog.getByRole('combobox')).toHaveValue('regular')
  await sees(dialog, mine)
  await page.keyboard.press('Escape')
  await page.goBack()
  await sees(search, mine)
  await expect(found).toContainText('for 3 nights')

  // Dates typed on this page win over the saved ones.
  await search.getByLabel('Check-out date').fill(day(95))
  await page.getByRole('button', { name: 'Book Now: Standard Room', exact: true }).click()
  await expect(dialog.getByLabel('Check-out date')).toHaveValue(day(95))
  expect(errors).toEqual([])
})

test('hotel website: a saved search that cannot be booked is thrown away, and the site works without storage', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  const empty = ['', '', '1', '2', '0']
  const good = { arrive: day(90), leave: day(92), rooms: '1', adults: '2', children: '0' }
  let searches = 0
  page.on('request', (r) => { if (r.url().includes('/website/free')) searches++ })
  await page.goto('/hotel/rooms/')
  await expect(page.getByText(/₹[\d,]+ per night/).first()).toBeVisible() // the page has started
  const put = (v: string) => page.evaluate(([k, x]) => sessionStorage.setItem(k, x), [KEPT, v])
  for (const bad of [
    { ...good, arrive: day(-3) }, { ...good, leave: good.arrive }, { ...good, leave: day(80) }, { ...good, leave: day(150) }, { ...good, arrive: '2027-02-31' },
    { ...good, arrive: '' }, { ...good, rooms: '0' }, { ...good, rooms: '10' }, { ...good, adults: '1.5' }, { ...good, children: '9' }, null, 'x',
  ]) {
    await put(JSON.stringify(bad))
    await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
    await sees(dialog, empty)
    expect(await page.evaluate((k) => sessionStorage.getItem(k), KEPT), JSON.stringify(bad)).toBeNull()
    await page.keyboard.press('Escape')
  }
  await put('{damaged')
  await page.goto('/hotel/')
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  await sees(search, empty)
  expect(await page.evaluate((k) => sessionStorage.getItem(k), KEPT)).toBeNull()
  expect(searches).toBe(0)

  await page.addInitScript(() => Object.defineProperty(window, 'sessionStorage', { get() { throw new DOMException('off', 'SecurityError') } }))
  await page.reload()
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  await sees(search, empty)
  await search.getByLabel('Check-in date').fill(good.arrive)
  await search.getByLabel('Check-out date').fill(good.leave)
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Rooms for your dates' })).toBeVisible()
  await page.goto('/hotel/rooms/')
  await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
  await sees(dialog, empty)
})

const PAGES = {
  Rooms: /For Slow Mornings/, Amenities: /Then Rest Again/, Restaurant: /Leave Happy/, Gallery: /Before You Stay/, Contact: /What You Need/,
}

for (const [name, title] of Object.entries(PAGES))
  test(`hotel website: ${name} opens from the menu and works`, async ({ page }, info) => {
    const errors: string[] = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
    await page.goto('/hotel/')
    const menu = page.getByRole('navigation')
    await menu.getByRole('link', { name, exact: true }).click()
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(title)
    await expect(page).toHaveTitle(`${name} | Demo Hotel A`)
    await expect(menu.locator('[aria-current="page"]')).toHaveText(name)
    await expect(page.getByRole('button', { name: /Facebook|Twitter|Instagram/ })).toHaveCount(0)
    await seeAll(page)
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await noSeriousAxe(page)
    await page.screenshot({ path: info.outputPath(`${name}.png`), fullPage: true })

    if (name === 'Gallery') {
      const viewer = page.getByRole('dialog', { name: 'Photo viewer' })
      await page.getByRole('button', { name: /^Open photo/ }).first().click()
      await expect(viewer).toContainText('1 of 12')
      await page.keyboard.press('ArrowLeft')
      await expect(viewer).toContainText('12 of 12')
      await viewer.getByRole('button', { name: 'Next' }).click()
      await expect(viewer).toContainText('1 of 12')
      await noSeriousAxe(page)
      await page.screenshot({ path: info.outputPath('viewer.png') })
      await viewer.getByRole('button', { name: 'Close' }).click()
      await expect(viewer).toBeHidden()
    } else if (name === 'Contact') {
      await page.getByRole('button', { name: 'Send Message' }).click()
      await expect(page.getByLabel('Your name')).toBeFocused() // empty form: the name first
      await expect(page.getByText('Thank you. The front desk has your request.')).toHaveCount(0)
    } else {
      await page.getByRole('main').getByRole('button', { name: /^Book/ }).first().click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await noSeriousAxe(page)
      await page.keyboard.press('Escape')
      await expect(page.getByRole('dialog')).toBeHidden()
    }
    expect(errors).toEqual([])
  })

test('a wrong address shows our own page with status 404, a way home and the staff sign-in', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const path of ['/hotel/abc', '/hotel/rooms/xyz', '/abc', '/admin/abc', '/front-desk/dcfs']) {
    expect((await page.goto(path))!.status(), path).toBe(404)
    await expect(page, path).toHaveURL(path) // no redirect
    await expect(page).toHaveTitle('Page not found | Demo Hotel A')
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(/^Page\s*not found$/)
    await expect(page.locator('nav [aria-current]')).toHaveCount(0)
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
  }
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('404.png') })
  await page.getByRole('link', { name: 'Staff sign-in' }).click()
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()
  await page.goto('/hotel/abc')
  await page.getByRole('main').or(page.getByRole('banner')).first().getByRole('link', { name: 'Home', exact: true }).last().click()
  await expect(page.getByRole('form', { name: 'Find a room' })).toBeVisible()
  await expect(page).toHaveURL(/\/hotel\/?$/)
})

test('hotel website: a guest who lost the link asks for a new one from the menu', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  await page.getByRole('navigation').getByRole('link', { name: 'My Booking' }).click()
  await expect(page).toHaveTitle('My booking | Demo Hotel A')
  await expect(page.locator('nav [aria-current="page"]')).toHaveText('My Booking')
  const form = page.getByRole('form', { name: 'Find my booking' })
  await form.getByRole('button', { name: 'Email Me the Link' }).click()
  await expect(form.getByLabel('Email')).toBeFocused() // empty: the browser asks for it
  await noSeriousAxe(page)
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
  await form.getByLabel('Email').fill('nobody@example.com')
  await form.getByRole('button', { name: 'Email Me the Link' }).click()
  await expect(page.getByText('If there is a coming booking with this address')).toBeFocused()
  await page.screenshot({ path: info.outputPath('find.png') })
  // An old or broken link offers the same way out.
  await page.goto('/hotel/booking/#' + '0'.repeat(32))
  await expect(page.getByRole('alert').filter({ hasText: 'This booking link does not work.' })).toBeVisible()
  await expect(form).toBeVisible()
})

test('hotel website: long prices and long names fit a small phone', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 700 })
  const prices = { currency: 'AED', standard: 100_000, regular: 750_000, deluxe: 1_000_000, pickup: 1, early_checkin: null, free_cancel_days: 2, sample: false }
  await page.route('**/api/v1/website/prices', (r) => r.fulfill({ json: prices }))
  await page.goto('/hotel/rooms/')
  const table = page.getByRole('region', { name: 'Rooms at a Glance' })
  await expect(table).toContainText('1,000,000')
  expect(await table.evaluate((e) => { e.scrollLeft = 9999; return Math.round(e.querySelector('table')!.getBoundingClientRect().right - e.getBoundingClientRect().right) })).toBeLessThanOrEqual(0)
  const name = 'Venkatanarasimharajuvaripeta'.repeat(2)
  await page.route('**/api/v1/website/booking', (r) => r.fulfill({ json: { status: 'booked', name, room_type: null, arrive: '2030-01-01', leave: '2030-01-02', rooms: 1,
    adults: 1, children: 0, room_numbers: ['101'], extras: [], total: 1, currency: 'AED', cancel_until: '2029-12-30', can_cancel: true } }))
  await page.goto('/hotel/booking/#x')
  const title = page.getByRole('heading', { name })
  expect(await title.evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0)
})

test('hotel website: with "less motion" on, nothing is hidden', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const path of ['', ...Object.keys(PAGES).map((p) => `${p.toLowerCase()}/`)]) {
    await page.goto(`/hotel/${path}`)
    const moved = await page.locator('[data-r], [data-r] > *').evaluateAll((els) =>
      els.filter((el) => getComputedStyle(el).transform !== 'none' || getComputedStyle(el).clipPath !== 'none').length)
    expect(moved, path).toBe(0)
  }
})

// The booking form with a price lookup the test controls. Bookings are caught here: nothing is saved.
async function priceForm(page: Page) {
  const quote = (total: number, nights = 2) => ({ currency: 'INR', sample: true, extras: { pickup: 500 }, nights, cancel_until: null, totals: { any: total, standard: total } })
  const lookups: { leave: string; answer: (total: number, nights?: number) => Promise<void>; fail: () => Promise<void> }[] = []
  await page.route('**/api/v1/website/free?*', (r) => new Promise<void>((done) => {
    const once = (f: () => Promise<void>) => f().catch(() => {}).then(done)
    lookups.push({ leave: new URL(r.request().url()).searchParams.get('leave')!, answer: (n, nights) => once(() => r.fulfill({ json: quote(n, nights) })), fail: () => once(() => r.fulfill({ status: 500, json: { code: 'UNKNOWN' } })) })
  }))
  const sent: Record<string, unknown>[] = []
  const server = { changed: false }
  await page.route('**/api/v1/website/requests', (r) => {
    sent.push(r.request().postDataJSON())
    return server.changed ? r.fulfill({ status: 409, json: { code: 'PRICE_CHANGED' } })
      : r.fulfill({ status: 201, json: { rooms: ['101'], mail: false, total: sent.at(-1)!.shown_total, currency: 'INR', token: null } })
  })
  await page.goto('/hotel/')
  await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Your name').fill('Fast Guest')
  await dialog.getByLabel('Email').fill('fast@example.com')
  const send = dialog.getByRole('button', { name: 'Send request' })
  await expect(send).toBeEnabled() // no dates yet: not stuck on "Checking the price…", the fields say what is missing
  await expect(dialog.getByText('Checking the price…')).toHaveCount(0)
  await send.click()
  expect(await dialog.getByLabel('Check-in date').evaluate((i: HTMLInputElement) => i.validity.valueMissing)).toBe(true)
  await dialog.getByLabel('Check-in date').fill(day(80))
  await dialog.getByLabel('Check-out date').fill(day(82))
  return { dialog, send, lookups, sent, server, last: (n: number) => expect.poll(() => lookups.length).toBeGreaterThanOrEqual(n).then(() => lookups.at(-1)!), changed: dialog.getByText('We have just updated the price') }
}

test('hotel website: Send waits while the price loads, then one click books', async ({ page }) => {
  const { dialog, send, sent, last, changed } = await priceForm(page)
  await expect(dialog.getByRole('status').filter({ hasText: 'Checking the price…' })).toBeVisible()
  await expect(send).toBeDisabled()
  await send.evaluate((b: HTMLButtonElement) => b.click())
  await dialog.getByLabel('Email').press('Enter')
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await noSeriousAxe(page)
  await (await last(1)).answer(9000)
  await expect(dialog.getByRole('status').filter({ hasText: 'Total ₹9,000 for 2 nights' })).toBeVisible()
  await expect(dialog.getByText('Checking the price…')).toHaveCount(0)
  await expect(changed).toHaveCount(0)
  expect(sent).toHaveLength(0) // never sent by itself
  await send.click()
  await expect(page.getByRole('dialog', { name: 'Your room is booked' })).toBeVisible()
  expect(sent).toMatchObject([{ shown_total: 9000, shown_currency: 'INR' }])
})

test('hotel website: a price that cannot be loaded says so, and Try again keeps what the guest typed', async ({ page }, info) => {
  const { dialog, send, sent, lookups, last, changed } = await priceForm(page)
  await (await last(1)).fail()
  await expect(dialog.getByRole('alert')).toHaveText('We could not get the price. Please try again.')
  await expect(send).toBeDisabled()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('no-price.png') })
  const before = lookups.length
  await dialog.getByRole('button', { name: 'Try again' }).click()
  await expect(dialog.getByText('Checking the price…')).toBeVisible()
  await expect(dialog.getByRole('alert')).toHaveCount(0)
  await expect(send).toBeFocused()
  await (await last(before + 1)).answer(9000)
  await expect(dialog.getByText('Total ₹9,000 for 2 nights')).toBeVisible()
  await expect(dialog.getByLabel('Your name')).toHaveValue('Fast Guest')
  await expect(dialog.getByLabel('Email')).toHaveValue('fast@example.com')
  await expect(dialog.getByLabel('Check-out date')).toHaveValue(day(82))
  await expect(changed).toHaveCount(0)
  await send.click()
  await expect(page.getByRole('dialog', { name: 'Your room is booked' })).toBeVisible()
  expect(sent).toHaveLength(1)
})

test('hotel website: new dates while the price loads show only the newest total', async ({ page }) => {
  const { dialog, send, lookups, last } = await priceForm(page)
  await last(1)
  const old = [...lookups]
  await dialog.getByLabel('Check-out date').fill(day(83))
  const newest = await last(old.length + 1)
  expect(newest.leave).toBe(day(83))
  for (const l of old) await l.answer(1111) // the old answer comes late
  await expect(dialog.getByText('Checking the price…')).toBeVisible()
  await expect(dialog.getByText(/₹1,111/)).toHaveCount(0)
  await expect(send).toBeDisabled()
  await newest.answer(13500, 3)
  await expect(dialog.getByText('Total ₹13,500 for 3 nights')).toBeVisible()
  await dialog.getByLabel('Check-out date').fill(day(84)) // the total of the old dates goes at once
  await expect(dialog.getByText('Checking the price…')).toBeVisible()
  await expect(dialog.getByText(/₹13,500/)).toHaveCount(0)
  await dialog.getByLabel('Check-out date').fill('') // no date: not stuck, the field says what is missing
  await expect(dialog.getByText('Checking the price…')).toHaveCount(0)
  await expect(send).toBeEnabled()
})

test('hotel website: a price that really changed is shown, checked by the guest, then sent', async ({ page }) => {
  const { dialog, send, sent, server, lookups, last, changed } = await priceForm(page)
  await (await last(1)).answer(9000)
  server.changed = true
  const again = async (total: number) => {
    const before = lookups.length
    await send.click()
    await expect(dialog.getByRole('alert')).toHaveText('We have just updated the price. Please check the total, then send again.')
    await expect(send).toBeDisabled()
    await (await last(before + 1)).answer(total)
    await expect(dialog.getByText(`Total ₹${total.toLocaleString('en')} for 2 nights`)).toBeVisible()
    await expect(changed).toBeVisible() // stays until the guest sends again or edits
  }
  await again(9500)
  await dialog.getByLabel('Your name').fill('Fast Guest Two')
  await expect(changed).toHaveCount(0)
  await again(9800)
  server.changed = false
  await send.click()
  await expect(page.getByRole('dialog', { name: 'Your room is booked' })).toBeVisible()
  expect(sent.map((x) => x.shown_total)).toEqual([9000, 9500, 9800])
})

test('hotel website: - and + change rooms, adults and children in the search and in the booking form', async ({ page }) => {
  const asked: URLSearchParams[] = []
  await page.route('**/api/v1/website/free?*', (r) => {
    const q = new URL(r.request().url()).searchParams
    asked.push(q)
    const total = 9000 * +q.get('rooms')!
    return r.fulfill({ json: { currency: 'INR', sample: true, extras: { pickup: 500 }, nights: 2, cancel_until: null, totals: { any: total, standard: total } } })
  })
  const sent: Record<string, unknown>[] = []
  await page.route('**/api/v1/website/requests', (r) => { // nothing is saved
    sent.push(r.request().postDataJSON())
    return r.fulfill({ json: { rooms: ['101', '102'], mail: false, total: 18000, currency: 'INR', token: null } })
  })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog')
  for (const form of [search, dialog]) {
    if (form === dialog) await page.getByRole('button', { name: 'Book Now: Standard Room', exact: true }).first().click()
    const box = (name: string) => form.getByRole('spinbutton', { name })
    const button = (name: string) => form.getByRole('button', { name, exact: true })
    for (const [name, one, start, min] of [['Rooms', 'room', 1, 1], ['Adults', 'adult', 2, 1], ['Children', 'child', 0, 0]] as const) {
      const more = button(`Add one ${one}`), less = button(`Remove one ${one}`)
      if (name !== 'Rooms') await box('Rooms').fill('9') // room for every guest: here only the limit of each box counts
      await expect(box(name)).toHaveValue(`${start}`)
      await more.click()
      await expect(box(name)).toHaveValue(`${start + 1}`)
      await less.click()
      await expect(box(name)).toHaveValue(`${start}`)
      await box(name).fill('5')
      await expect(box(name)).toHaveValue('5')
      for (const [typed, becomes] of [['20', '9'], ['', `${start}`], ['3.7', '3'], ['-4', `${min}`]]) {
        await box(name).fill(typed)
        await box(name).blur()
        await expect(box(name)).toHaveValue(becomes)
      }
      await expect(less).toBeDisabled()
      await expect(more).toBeEnabled()
      await less.evaluate((b: HTMLButtonElement) => b.click())
      await expect(box(name)).toHaveValue(`${min}`)
      await box(name).fill('8')
      await more.focus()
      await page.keyboard.press('Enter') // to the limit: the focus stays on the button
      await expect(box(name)).toHaveValue('9')
      await expect(more).toBeDisabled()
      await expect(more).toBeFocused()
      await box(name).focus()
      await page.keyboard.press('ArrowDown')
      await expect(box(name)).toHaveValue('8')
      await page.keyboard.press('ArrowUp')
      await expect(box(name)).toHaveValue('9')
      await box(name).fill(`${start}`)
    }
    await box('Rooms').fill('1')
    expect(asked).toHaveLength(0) // nothing was searched or sent by the buttons
    expect(sent).toHaveLength(0)
    await noSeriousAxe(page)
    if (form === dialog) await page.keyboard.press('Escape') // the numbers are as they were: no question
  }

  // The search asks for the numbers on the screen; the booking form starts with them, and its total follows the rooms.
  await search.getByLabel('Check-in date').fill(day(60))
  await search.getByLabel('Check-out date').fill(day(62))
  await search.getByRole('button', { name: 'Add one room' }).click()
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect.poll(() => asked.at(-1)?.get('rooms')).toBe('2')
  await page.locator('section', { has: page.locator('#found') }).getByRole('button', { name: /Standard Room/ }).click()
  await expect(dialog.getByRole('spinbutton', { name: 'Rooms' })).toHaveValue('2')
  await expect(dialog.getByText('Total ₹18,000 for 2 nights')).toBeVisible()
  await dialog.getByRole('button', { name: 'Remove one room' }).click()
  await expect(dialog.getByText('Total ₹9,000 for 2 nights')).toBeVisible()
  await dialog.getByRole('button', { name: 'Add one room' }).click()
  await expect(dialog.getByText('Total ₹18,000 for 2 nights')).toBeVisible()
  await dialog.getByRole('button', { name: 'Add one child' }).click()
  await dialog.getByLabel('Your name').fill('Step Guest')
  await dialog.getByLabel('Email').fill('step@example.com')
  expect(sent).toHaveLength(0)
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect.poll(() => sent.length).toBe(1)
  expect(sent[0]).toMatchObject({ rooms: 2, adults: 2, children: 1, shown_total: 18000 })
})

test('hotel website: full rooms take no more guests with +, and a hint says to add a room', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' }), dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./) // the page has started
  for (const form of [search, dialog]) {
    if (form === dialog) await page.getByRole('button', { name: 'Book Now: Standard Room', exact: true }).first().click()
    const boxes = ['Rooms', 'Adults', 'Children'].map((name) => form.getByRole('spinbutton', { name }))
    const [adult, child] = ['adult', 'child'].map((one) => form.getByRole('button', { name: `Add one ${one}` }))
    const room = form.getByRole('button', { name: 'Add one room' })
    const hint = form.getByRole('status').filter({ hasText: 'Add a room for more guests' })
    const alert = (form === dialog ? dialog : page).getByRole('alert').filter({ hasText: 'Each room is for 2 guests, children included. Please add rooms or choose fewer guests.' })
    const fill = async (n: string) => { for (const [i, box] of boxes.entries()) await box.fill(n[i]) }
    const is = async (n: string, says: { adult: boolean; child: boolean; hint?: boolean; error?: boolean }) => {
      for (const [i, box] of boxes.entries()) await expect(box, n).toHaveValue(n[i])
      for (const [plus, on] of [[adult, says.adult], [child, says.child]] as const) await expect(plus, n).toHaveAttribute('aria-disabled', `${!on}`)
      await expect(hint, n).toHaveCount(says.hint ? 1 : 0)
      await expect(alert, n).toHaveCount(says.error ? 1 : 0)
    }
    const full = { adult: false, child: false, hint: true }, free = { adult: true, child: true }, over = { adult: false, child: false, error: true }

    await is('120', full) // the usual numbers
    for (const plus of [adult, child]) await plus.evaluate((b: HTMLButtonElement) => b.click())
    await is('120', full)
    await noSeriousAxe(page)
    await room.click()
    await is('220', free)
    await child.click()
    await child.focus()
    await page.keyboard.press('Enter') // the last place: the focus stays on the button
    await is('222', full)
    await expect(child).toBeFocused()
    await form.getByRole('button', { name: 'Remove one child' }).click()
    await is('221', free)
    await fill('240')
    await is('240', full)
    await form.getByRole('button', { name: 'Remove one room' }).click()
    await is('140', over)
    await noSeriousAxe(page)
    await room.click()
    await is('240', full)
    await fill('130')
    await is('130', over)
    await fill('310')
    await is('310', free)
    await fill('990')
    await is('990', { adult: false, child: true })
    await fill('999') // every box at its most: no room can be added, so no hint either
    await is('999', { adult: false, child: false })
    await fill('120')
    await boxes[1].fill('') // empty counts as 2
    await expect(adult).toHaveAttribute('aria-disabled', 'true')
    await boxes[1].blur()
    await is('120', full)
  }
})

test('hotel website: the - and + fit on every screen, off the words, and big enough for a finger', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.route('**/api/v1/website/free?*', (r) => r.fulfill({ json: { currency: 'INR', sample: true, extras: { pickup: 1500, early_checkin: 1000 }, nights: 2, cancel_until: day(50), totals: { any: 9000, standard: 9000 } } }))
  for (const width of [360, 768, 892, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    await page.goto('/hotel/')
    const search = page.getByRole('form', { name: 'Find a room' }), dialog = page.getByRole('dialog')
    for (const form of [search, dialog]) {
      if (form === dialog) {
        await page.getByRole('button', { name: 'Book Now: Standard Room', exact: true }).first().click()
        await dialog.getByLabel('Check-in date').fill(day(60))
        await dialog.getByLabel('Check-out date').fill(day(62))
        await expect(dialog.getByText('Total ₹9,000 for 2 nights')).toBeVisible()
      }
      const at = async (l: ReturnType<Page['locator']>) => (await l.boundingBox())!
      const all = []
      for (const [name, one] of [['Rooms', 'room'], ['Adults', 'adult'], ['Children', 'child']]) {
        const label = await at(form.getByText(name, { exact: true })), box = await at(form.getByRole('spinbutton', { name }))
        const less = await at(form.getByRole('button', { name: `Remove one ${one}` })), more = await at(form.getByRole('button', { name: `Add one ${one}` }))
        for (const b of [less, more]) expect(Math.min(b.width, b.height), `${width} ${name}`).toBeGreaterThanOrEqual(44)
        expect(less.x - (label.x + label.width), `${width} ${name} label`).toBeGreaterThanOrEqual(8)
        expect(box.x).toBeGreaterThan(less.x + less.width)
        expect(more.x).toBeGreaterThan(box.x + box.width)
        all.push(label, less, box, more)
      }
      all.push(await at(form.getByRole('button', { name: form === dialog ? 'Send request' : 'Search', exact: true })), await at(form.getByLabel('Check-out date')))
      const outer = await at(form)
      for (const [i, a] of all.entries()) {
        expect(a.x, `${width}`).toBeGreaterThanOrEqual(outer.x)
        expect(a.x + a.width, `${width}`).toBeLessThanOrEqual(outer.x + outer.width + 0.5)
        for (const b of all.slice(i + 1)) expect(a.x + a.width <= b.x + 0.5 || b.x + b.width <= a.x + 0.5 || a.y + a.height <= b.y + 0.5 || b.y + b.height <= a.y + 0.5, `${width}: overlap`).toBe(true)
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${width}`).toBeLessThanOrEqual(0)
      if (form === dialog) expect(await dialog.evaluate((d) => d.scrollWidth - d.clientWidth), `${width}`).toBeLessThanOrEqual(0)
      await form.getByRole('spinbutton', { name: 'Rooms' }).focus()
      const shot = `${process.env.HK_E2E_SHOTS ?? info.outputPath('.')}/${form === dialog ? 'form' : 'search'}-${width}.png`
      if (form === dialog) await page.screenshot({ path: shot })
      else await search.screenshot({ path: shot })
    }
  }
})

test('hotel website: a wrong or empty guest number is put right, also with Enter', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  const found = page.getByRole('region', { name: 'Rooms for your dates' })
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  for (const form of [search, dialog]) {
    const box = (name: string) => form.getByRole('spinbutton', { name })
    if (form === dialog) { // 20 typed in the search does not travel into the form
      await box('Children').waitFor({ state: 'detached' })
      await search.getByRole('spinbutton', { name: 'Children' }).fill('20')
      await page.getByRole('button', { name: 'Book Now: Standard Room', exact: true }).click()
      await expect(box('Children')).toHaveValue('9')
      await box('Children').fill('0')
      await form.getByLabel('Your name').fill('Fake Guest') // nothing else is missing, so Enter stays in the box
      await form.getByLabel('Email').fill('guest@example.test')
    }
    await form.getByLabel('Check-in date').fill(day(90))
    await form.getByLabel('Check-out date').fill(day(92))
    for (const [name, usual] of [['Rooms', '1'], ['Adults', '2'], ['Children', '0']]) {
      await box(name).fill('')
      await expect(box(name)).toHaveValue('') // empty while typing
      await box(name).blur()
      await expect(box(name)).toHaveValue(usual)
      await box(name).fill('20')
      await box(name).press('Enter')
      await expect(box(name)).toHaveValue('9')
      if (form === search && name === 'Rooms') await expect(found.getByRole('heading')).toBeFocused() // 9 rooms for 2 guests is fine: it searches
      else await expect(box(name)).toBeFocused()
      await box(name).fill(usual)
    }
    await expect(form.getByRole('alert')).toHaveCount(0)
  }
  await page.keyboard.press('Escape')
  await page.getByRole('alertdialog').getByRole('button', { name: 'Close form' }).click()
  // Empty, then straight to Search or Enter: 0 children, and the search runs.
  const children = search.getByRole('spinbutton', { name: 'Children' })
  await children.fill('')
  await search.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(found).toBeVisible()
  await expect(children).toHaveValue('0')
  await search.getByLabel('Check-out date').fill(day(93))
  await expect(found).toBeHidden()
  await children.fill('')
  await children.press('Enter')
  await expect(found).toBeVisible()
  await expect(children).toHaveValue('0')
})

test('hotel website: the box closes at once when nothing was typed, and asks first when something was', async ({ page }, info) => {
  test.slow() // every way out of three forms
  await page.emulateMedia({ reducedMotion: 'reduce' })
  let answer = () => {}
  const held = new Promise<void>((r) => { answer = r })
  await page.route('**/api/v1/website/requests', async (r) => { // nothing is saved
    await held
    await r.fulfill({ json: { rooms: ['101'], mail: false, total: 9000, currency: 'INR', token: null } })
  })
  await page.goto('/hotel/')
  const search = page.getByRole('form', { name: 'Find a room' })
  await expect(search.getByLabel('Check-in date')).toHaveAttribute('min', /./)
  await search.getByLabel('Check-in date').fill(day(90)) // filled in for the guest: no change of the form
  await search.getByLabel('Check-out date').fill(day(92))
  await search.getByRole('spinbutton', { name: 'Children' }).fill('0')

  const dialog = page.getByRole('dialog'), ask = page.getByRole('alertdialog', { name: 'Close this form?' })
  const keep = ask.getByRole('button', { name: 'Keep editing' }), leave = ask.getByRole('button', { name: 'Close form' })
  const name = dialog.getByLabel('Your name')
  const { width, height } = page.viewportSize()!
  const tap = (x: number, y: number) => (info.project.use.hasTouch ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
  const escape = () => page.keyboard.press('Escape'), outside = () => tap(3, 3)
  const ways: [string, () => Promise<void>][] = [
    ['outside', outside], ['Escape', escape],
    ['Close', () => dialog.getByRole('button', { name: 'Close', exact: true }).first().click()], ['X', () => dialog.getByRole('button', { name: 'Close', exact: true }).last().click()],
  ]
  for (const button of ['Book Now: Standard Room', 'Book Your Table', 'Book Your Experience']) {
    const opener = page.getByRole('button', { name: button, exact: true })
    for (const [way, close] of ways) {
      const what = `${button}, ${way}`
      await opener.click()
      await expect(name, what).toBeFocused()
      await close() // nothing typed
      await expect(dialog, what).toBeHidden()
      await expect(ask, what).toBeHidden()
      await expect(opener, what).toBeFocused()

      await opener.click()
      await expect(name, what).toHaveValue('')
      await name.fill('Fake Guest')
      await close()
      await expect(ask, what).toContainText('Your details will be lost.')
      await expect(keep, what).toBeFocused()
      await keep.click()
      await expect(ask, what).toBeHidden()
      await expect(name, what).toHaveValue('Fake Guest')
      await close()
      await leave.click()
      await expect(dialog, what).toBeHidden()
      await expect(opener, what).toBeFocused()
    }
  }

  // On the question, Escape and a click outside mean "Keep editing", again and again.
  const book = page.getByRole('button', { name: 'Book Now: Standard Room', exact: true })
  await book.click()
  await name.fill('Fake Guest')
  for (const no of [escape, escape, outside]) {
    await escape()
    await expect(ask).toBeVisible()
    await no()
    await expect(ask).toBeHidden()
    await expect(name).toHaveValue('Fake Guest')
  }
  await escape()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('sure.png') })
  await keep.click()

  // Marking text and letting go outside is no click outside, and neither is the other way round.
  const box = (await name.boundingBox())!
  for (const [from, to] of [[[box.x + 40, box.y + 20], [3, box.y + 20]], [[3, height / 2], [box.x + 40, box.y + 20]]]) {
    await page.mouse.move(from[0], from[1])
    await page.mouse.down()
    await page.mouse.move(to[0], to[1], { steps: 4 })
    await page.mouse.up()
    await expect(ask).toBeHidden()
    await expect(dialog).toBeVisible()
  }
  await name.fill('') // as it was: no change any more
  await outside()
  await expect(dialog).toBeHidden()

  // A number, an extra or another room type is a change too.
  for (const change of [() => dialog.getByRole('button', { name: 'Add one room' }).click(), () => dialog.getByRole('checkbox', { name: /Airport pickup/ }).check(), () => dialog.getByRole('combobox').selectOption('')]) {
    await book.click()
    await expect(dialog.getByText(/^Total/)).toBeVisible()
    await change()
    await escape()
    await leave.click()
    await expect(dialog).toBeHidden()
  }

  // While it is being sent nothing closes the box; after that it closes without a question.
  await book.click()
  await name.fill('Fake Guest')
  await dialog.getByLabel('Email').fill('guest@example.test')
  await expect(dialog.getByText(/^Total/)).toBeVisible()
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(dialog.getByRole('button', { name: 'Close', exact: true }).first()).toBeDisabled()
  for (const close of [outside, escape, escape, () => page.mouse.click(width - 3, height - 3)]) await close()
  for (const b of await dialog.getByRole('button', { name: 'Close', exact: true }).all()) await b.evaluate((e: HTMLButtonElement) => e.click())
  await expect(ask).toBeHidden()
  await expect(dialog).toBeVisible()
  answer()
  await expect(dialog).toContainText('Room 101 is booked for you')
  await outside()
  await expect(dialog).toBeHidden()
  await expect(ask).toBeHidden()
  await book.click()
  await expect(name).toHaveValue('')
  expect(await page.evaluate(() => JSON.stringify([{ ...localStorage }, { ...sessionStorage }, location.href]))).not.toMatch(/Fake|guest@/)
})

test('hotel website: a message needs a few details; a refused one sends nothing and keeps what was typed', async ({ page }, info) => {
  const sent: Record<string, unknown>[] = []
  await page.route('**/api/v1/website/requests', (r) => { // nothing is saved
    sent.push(r.request().postDataJSON())
    return r.fulfill({ json: { rooms: [], mail: false, total: null, currency: null, token: null } })
  })
  const more = 'Please add a few more details to your message.'
  for (const [path, open, hint] of [
    ['/hotel/contact/', '', more],
    ['/hotel/restaurant/', 'Book Your Table', 'Please add the day, the time and the number of people.'],
    ['/hotel/', 'Book Your Experience', 'Please add the day and the time.'],
  ]) {
    sent.length = 0
    await page.goto(path)
    if (open) await page.getByRole('main').getByRole('button', { name: open }).first().click()
    const form = open ? page.getByRole('dialog') : page.getByRole('main').getByRole('form')
    const box = form.getByLabel('Message'), send = form.getByRole('button', { name: 'Send Message' }), alert = form.getByRole('alert')
    await expect(box).toHaveValue('') // only an example is shown
    await form.getByLabel('Email').fill('fast@example.com')
    for (const name of ['12345 @@', '999']) {
      await form.getByLabel('Your name').fill(name)
      await send.click()
      await expect(form.getByLabel('Your name')).toBeFocused()
    }
    await form.getByLabel('Your name').fill('राहुल')
    for (const bad of ['', '.', ' '.repeat(10), '.'.repeat(10)]) {
      await box.fill(bad)
      await expect(alert).toHaveCount(0) // typing takes the old message away
      await send.click()
      await expect(alert).toHaveText(hint)
      await expect(box).toBeFocused()
      await expect(box).toHaveAccessibleDescription(hint)
      await expect(box).toHaveValue(bad)
      await expect(form.getByLabel('Email')).toHaveValue('fast@example.com')
    }
    await noSeriousAxe(page)
    await page.screenshot({ path: info.outputPath(`message${path.replaceAll('/', '-')}.png`) })
    await expect(page.getByText('Thank you. The front desk has your request.')).toHaveCount(0)
    expect(sent).toHaveLength(0)
    const good = open ? 'Friday, 7 pm, 4 people' : 'Do you have parking?'
    await box.fill(good)
    await send.click()
    await expect(page.getByText('Thank you. The front desk has your request.')).toBeVisible()
    expect(sent.map((x) => x.message)).toEqual([good])
  }
})

test('hotel website: the message form has no price and never waits for one', async ({ page }) => {
  let lookups = 0
  await page.route('**/api/v1/website/free?*', () => { lookups++ }) // never answered
  await page.route('**/api/v1/website/requests', (r) => r.fulfill({ status: 201, json: { rooms: [], mail: false, total: null, currency: null, token: null } }))
  await page.goto('/hotel/contact/')
  const form = page.getByRole('form')
  await form.getByLabel('Your name').fill('Fast Guest')
  await form.getByLabel('Email').fill('fast@example.com')
  await form.getByLabel('Message').fill('Is there parking?')
  const send = form.getByRole('button')
  await expect(send).toBeEnabled()
  await expect(form.getByText('Checking the price…')).toHaveCount(0)
  await send.click()
  await expect(form).toHaveCount(0)
  await expect(page.getByRole('alert').filter({ hasText: /\S/ })).toHaveCount(0)
  expect(lookups).toBe(0)
})

test('hotel website: price and extras before booking, then the guest cancels with the private link', async ({ page }, info) => {
  const guest = `Web Canceller ${info.project.name}`
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/hotel/')
  await page.getByRole('button', { name: 'Book Now: Standard Room' }).click()
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await dialog.getByLabel('Your name').fill(guest)
  await dialog.getByLabel('Email').fill('canceller@example.com')
  await dialog.getByLabel('Check-in date').fill(day(70))
  await dialog.getByLabel('Check-out date').fill(day(72))
  const total = dialog.getByText(/^Total ₹[\d,]+ for 2 nights$/)
  await expect(total).toBeVisible()
  const amount = async () => +(await total.textContent())!.match(/₹([\d,]+)/)![1].replaceAll(',', '')
  const roomOnly = await amount()
  const pickup = dialog.getByLabel(/^Airport pickup/)
  await pickup.check()
  await expect(total).not.toContainText(`₹${roomOnly.toLocaleString('en')} `)
  const sum = await amount()
  expect(sum).toBeGreaterThan(roomOnly)
  await expect(dialog.getByText(/^Free cancellation until \d+ \w+ \d{4}\.$/)).toBeVisible()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('price.png') })
  // The price changes while the form is open: nothing is booked until the guest has seen the new one.
  await page.route('**/api/v1/website/requests', (r) => r.fulfill({ status: 409, json: { code: 'PRICE_CHANGED' } }), { times: 1 })
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(dialog.getByRole('alert')).toContainText('Please check the total')
  await expect(total).toBeVisible()
  await dialog.getByRole('button', { name: 'Send request' }).click()

  const done = page.getByRole('dialog', { name: 'Your room is booked' }) // the title says what happened, not "Ask for a room"
  await expect(done).not.toContainText('We pick an available room')
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('booked.png') })
  await done.getByRole('link', { name: 'See or cancel your booking' }).click()
  await expect(page).toHaveTitle('My booking | Demo Hotel A')
  await expect(page.getByRole('heading', { name: `${guest}, your room is booked` })).toBeVisible()
  await expect(page.getByRole('main')).toContainText('Airport pickup')
  await expect(page.getByRole('main')).toContainText(`₹${sum.toLocaleString('en')}`) // the server's price is the price shown before
  await noSeriousAxe(page)
  await page.getByRole('button', { name: 'Cancel Booking' }).click()
  await page.getByRole('button', { name: 'Keep my booking' }).click() // nothing happens without a clear yes
  await expect(page.getByRole('button', { name: 'Cancel Booking' })).toBeFocused()
  await page.getByRole('button', { name: 'Cancel Booking' }).click()
  await noSeriousAxe(page)
  await page.getByRole('button', { name: 'Yes, Cancel It' }).click()
  await expect(page.getByText('Done. The front desk knows')).toBeFocused()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'This booking is cancelled' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Cancel Booking' })).toHaveCount(0)
  await page.goto('/hotel/booking/#wrong')
  await expect(page.getByText('This booking link does not work.')).toBeVisible()

  await logIn(page, 'Front Desk A')
  await openSection(page, 'Website requests')
  const card = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: guest, exact: true }) })
  await expect(card).toContainText(/Cancelled by the guest\. Room \d+ was given back\./)
  await noSeriousAxe(page)
  await page.getByRole('button', { name: `Done: ${guest}` }).click()
  await expect(card).toHaveCount(0)
})

test('hotel website: a room request and a message reach the front desk', async ({ page }, info) => {
  const guest = `Web Guest ${info.project.name}`
  const booker = `Web Booker ${info.project.name}`
  const writer = `Web Writer ${info.project.name}`
  const thanks = page.getByText('Thank you. The front desk has your request.')

  const [arrive, leave] = [day(60), day(62)] // the website takes bookings up to a year ahead

  await page.goto('/hotel/')
  await page.getByRole('button', { name: 'Book Now: Suite Deluxe' }).click()
  const dialog = page.getByRole('dialog', { name: 'Ask for a room' })
  await dialog.getByLabel('Your name').fill(guest)
  await dialog.getByLabel('Email').fill('guest@example.com')
  await dialog.getByLabel('Check-in date').fill(arrive)
  await dialog.getByLabel('Check-out date').fill(leave)
  // Wrong input stays in the form (names: forms.spec.ts): two emails in one box, a stay over 30 nights.
  const valid = (label: string) => dialog.getByLabel(label).evaluate((e: HTMLInputElement) => e.validity.valid)
  for (const [label, bad, good] of [['Email', 'a@b.test,c@d.test', 'guest@example.com'], ['Check-out date', day(120), leave]]) {
    await dialog.getByLabel(label).fill(bad)
    expect(await valid(label), `${label}: ${bad}`).toBe(false)
    await dialog.getByLabel(label).fill(good)
    expect(await valid(label), `${label}: ${good}`).toBe(true)
  }
  // The demo hotel has no deluxe room: the website says so and the front desk gets the request.
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(page.getByRole('dialog', { name: 'We have your request' })).toContainText('nothing is booked yet')
  await expect(page.getByText('Your room is booked')).toHaveCount(0)
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: 'Book Now: Suite Deluxe' }).click()
  await dialog.getByRole('combobox').selectOption('standard')
  await dialog.getByLabel('Your name').fill(booker)
  await dialog.getByLabel('Email').fill('booker@example.com')
  await dialog.getByLabel('Check-in date').fill(arrive)
  await dialog.getByLabel('Check-out date').fill(leave)
  await dialog.getByRole('button', { name: 'Send request' }).click()
  const booked = page.getByText(/Room \d+ is booked for you\. Your booking number is BK-\d+\. The total is ₹[\d,]+\. We are sending you a short email\./)
  await expect(booked).toBeVisible()
  const room = (await booked.textContent())!.match(/Room (\d+)/)![1]

  await page.goto('/hotel/contact/')
  await page.getByLabel('Your name').fill(writer)
  await page.getByLabel('Email').fill('writer@example.com')
  await page.getByLabel('Message').fill('Is there parking?')
  await page.getByRole('button', { name: 'Send Message' }).click()
  await expect(thanks).toBeVisible()

  await logIn(page, 'Front Desk A')
  await openSection(page, 'Website requests')
  const card = (name: string) =>
    page.getByRole('listitem').filter({ has: page.getByRole('heading', { name, exact: true }) })
  await expect(card(guest)).toContainText('Room request: Suite Deluxe')
  await expect(card(guest)).toContainText('No free room found')
  await expect(card(booker)).toContainText(`Booked: room ${room}`)
  await expect(card(booker)).toContainText('Email sent to the guest.')
  await expect(card(writer)).toContainText('Is there parking?')
  await expect(card(writer)).toContainText('Email sent to the guest, but not to the hotel.') // the test hotel has no address yet
  await expect(card(booker)).toContainText(/Booking number: BK-\d+/)
  await noSeriousAxe(page)
  await card(guest).scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('frontdesk.png') })
  for (const name of [guest, booker, writer]) {
    await page.getByRole('button', { name: `Done: ${name}` }).click()
    await expect(page.getByRole('button', { name: `Done: ${name}` })).toHaveCount(0)
  }
  // A booked stay stays in reach: the front desk can cancel it when the guest asks.
  await page.getByRole('button', { name: `Cancel booking: ${booker}` }).click()
  await noSeriousAxe(page)
  await page.getByRole('button', { name: 'Yes, Cancel It' }).click()
  await expect(page.getByText(`Booking of ${booker} cancelled.`)).toBeVisible()
  await expect(card(booker)).toHaveCount(0)
})

// The admin's contact details: the footer of every page and the Contact page show them, and an empty one is left out.
test('the guest website shows the hotel name and only the contact details that are filled in', async ({ page }) => {
  await page.goto('/hotel/contact/')
  await expect(page).toHaveTitle('Contact | Demo Hotel A')
  await expect(page.locator('footer')).toContainText('Demo Hotel A.')
  await expect(page.getByText('Front desk email')).toHaveCount(0)
  await page.route('**/api/v1/website/hotel', (r) => r.fulfill({ json: { name: 'Test Palace', phone: '+91 141 555 0100', address: null, email: 'desk@example.test', check_in: '14:00', check_out: null } }))
  await page.goto('/hotel/contact/')
  await expect(page).toHaveTitle('Contact | Test Palace')
  for (const place of [page.getByRole('main'), page.locator('footer')]) {
    await expect(place.getByRole('link', { name: '+91 141 555 0100' })).toHaveAttribute('href', 'tel:+911415550100')
    await expect(place.getByRole('link', { name: 'desk@example.test' })).toHaveAttribute('href', 'mailto:desk@example.test')
    await expect(place.locator('dt')).toHaveText(['Phone', 'Front desk email', 'Check-in from'])
    await expect(place.locator('dd').last()).toHaveText('2:00 PM')
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  if (process.env.HK_E2E_EVIDENCE) await page.screenshot({ path: `test-results/evidence/contact-${test.info().project.name}.png`, fullPage: true })
})

test('a stay that is too close to cancel says so in the link of the pop-up', async ({ page }) => {
  await page.route('**/api/v1/website/requests', (r) => r.fulfill({ json: { rooms: ['101'], mail: true, total: 4500, currency: 'INR', token: 'a'.repeat(32), booking_number: 'BK-1001', can_cancel: false } }))
  await page.goto('/hotel/rooms/')
  await page.getByRole('button', { name: /Book/ }).first().click()
  const box = page.getByRole('dialog')
  await box.getByLabel('Your name').fill('Fake Guest')
  await box.getByLabel('Email').fill('guest@example.test')
  await box.getByLabel('Check-in date').fill(day(1))
  await box.getByLabel('Check-out date').fill(day(2))
  await expect(box.getByText(/^Total/)).toBeVisible()
  await box.getByRole('button', { name: 'Send request' }).click()
  await expect(box.getByRole('status')).toContainText('Your booking number is BK-1001.')
  await expect(box.getByRole('link', { name: 'See your booking', exact: true })).toBeVisible()
  await expect(box.getByRole('link', { name: /cancel/ })).toHaveCount(0)
})

test('booking page: cancelling is only named when it is possible', async ({ page }) => {
  let can = false
  await page.route('**/api/v1/website/booking', (r) => r.fulfill({ json: { status: 'booked', name: 'Fake Guest', room_type: 'standard', arrive: day(1), leave: day(2), rooms: 1, adults: 2, children: 0,
    room_numbers: ['109'], extras: [], total: 4500, currency: 'INR', cancel_until: can ? day(1) : day(-1), can_cancel: can, booking_number: 'BK-1001' } }))
  await page.goto(`/hotel/booking/#${'a'.repeat(32)}`)
  await expect(page.getByRole('heading', { name: 'Fake Guest, your room is booked' })).toBeVisible()
  const words = (await page.locator('body').innerText()).match(/[^.\n]*cancel[^.\n]*/gi)
  expect(words).toEqual(['Your stay is too close to cancel online'])
  await page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? test.info().outputPath('.')}/late-${test.info().project.name}.png` })
  can = true
  await page.reload()
  await expect(page.getByRole('button', { name: 'Cancel Booking' })).toBeVisible()
  await expect(page.getByText(/^Free cancellation until/)).toBeVisible()
})
