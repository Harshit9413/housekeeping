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
  await expect(deluxe).toContainText('Not free')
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
    await expect(page).toHaveTitle(`${name} | Luxury Hotel`)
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
      await expect(page.getByLabel('Your name')).toBeFocused() // empty form: the browser asks for the name first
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
    await expect(page).toHaveTitle('Page not found | Luxury Hotel')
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
  await expect(page).toHaveTitle('My booking | Luxury Hotel')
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
  await expect(done).not.toContainText('We pick a free room')
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('booked.png') })
  await done.getByRole('link', { name: 'See or cancel your booking' }).click()
  await expect(page).toHaveTitle('My booking | Luxury Hotel')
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
  // Wrong input stays in the form: only spaces, two emails in one box, a stay over 30 nights.
  const valid = (label: string) => dialog.getByLabel(label).evaluate((e: HTMLInputElement) => e.validity.valid)
  for (const [label, bad, good] of [['Your name', '   ', guest], ['Your name', 'QA Test 12345 @@', "Anne-Marie O'Neil"], ['Your name', '@@@', 'प्रिया शर्मा'], ['Your name', 'John5', 'José Núñez'], ['Your name', 'John_Doe', guest], ['Email', 'a@b.test,c@d.test', 'guest@example.com'], ['Check-out date', day(120), leave]]) {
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
  const booked = page.getByText(/Room \d+ is booked for you\. The total is ₹[\d,]+\. We are sending you a short email\./)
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
