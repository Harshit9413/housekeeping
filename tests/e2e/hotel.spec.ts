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

test('hotel website: with "less motion" on, nothing is hidden', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const path of ['', ...Object.keys(PAGES).map((p) => `${p.toLowerCase()}/`)]) {
    await page.goto(`/hotel/${path}`)
    const moved = await page.locator('[data-r], [data-r] > *').evaluateAll((els) =>
      els.filter((el) => getComputedStyle(el).transform !== 'none' || getComputedStyle(el).clipPath !== 'none').length)
    expect(moved, path).toBe(0)
  }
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
  for (const [label, bad, good] of [['Your name', '   ', guest], ['Email', 'a@b.test,c@d.test', 'guest@example.com'], ['Check-out date', day(120), leave]]) {
    await dialog.getByLabel(label).fill(bad)
    expect(await valid(label), `${label}: ${bad}`).toBe(false)
    await dialog.getByLabel(label).fill(good)
    expect(await valid(label), `${label}: ${good}`).toBe(true)
  }
  // The demo hotel has no deluxe room: the website says so and the front desk gets the request.
  await dialog.getByRole('button', { name: 'Send request' }).click()
  await expect(page.getByText('nothing is booked yet')).toBeVisible()
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: 'Book Now: Suite Deluxe' }).click()
  await dialog.getByRole('combobox').selectOption('standard')
  await dialog.getByLabel('Your name').fill(booker)
  await dialog.getByLabel('Email').fill('booker@example.com')
  await dialog.getByLabel('Check-in date').fill(arrive)
  await dialog.getByLabel('Check-out date').fill(leave)
  await dialog.getByRole('button', { name: 'Send request' }).click()
  const booked = page.getByText(/Room \d+ is booked for you\. We are sending you a short email\./)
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
    await expect(card(name)).toHaveCount(0)
  }
})
