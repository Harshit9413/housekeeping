import { readFileSync } from 'node:fs'
import { expect, type Page, test } from '@playwright/test'
import { PAGES, slug } from '../../web/src/pages'
import { logIn, noSeriousAxe, openSection } from './helpers'

// [name, the text key of what is wrong, or ""]; test_website_api.py sends the same ones straight to the server.
const NAMES: [string, string][] = JSON.parse(readFileSync('tests/names.json', 'utf8'))
const SAYS: Record<string, string> = {
  nameEmpty: 'Please enter your name', nameShort: 'Name must be at least 2 characters',
  nameLong: 'Name cannot be more than 50 characters', nameHint: 'Please enter a valid name',
}
const day = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10)
const shot = (page: Page, name: string) => page.screenshot({ path: `${process.env.HK_E2E_SHOTS ?? test.info().outputPath('.')}/${name}-${test.info().project.name}.png` })

/** Every box a person types in: how many there are, and the ones without a label, a placeholder or the shared style.
 *  Not the date and time fields (the browser shows its own text) and not the guest numbers, which are never empty. */
const boxes = (page: Page) => page.evaluate(() => {
  const all = [...document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>('textarea, input:not([type=date], [type=time], [type=checkbox], [type=file])')]
    .filter((e) => !e.closest('[class*=counts]'))
  return { n: all.length, bad: all.filter((e) => {
    const style = getComputedStyle(e, '::placeholder')
    return !(e.labels?.length || e.ariaLabel) || !e.placeholder || style.color !== 'rgb(95, 102, 112)' || style.opacity !== '1' || style.fontFamily !== getComputedStyle(e).fontFamily
  }).map((e) => e.outerHTML.slice(0, 200)) }
})
const fits = async (page: Page) => expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)

for (const [what, path, open, topic, example] of [
  ['room', '/hotel/', 'Book Now: Standard Room', undefined, ''],
  ['table', '/hotel/restaurant/', 'Book Your Table', 'table', 'Example: 5 January, 8 PM, 4 people'],
  ['spa', '/hotel/', 'Book Your Experience', 'spa', 'Example: 5 January, 4 PM, 2 people'],
  ['contact', '/hotel/contact/', '', undefined, 'Write your message here'],
] as const) {
  test(`guest form (${what}): the name rule, our own words, placeholders never sent`, async ({ page }) => {
    const sent: Record<string, unknown>[] = []
    await page.route('**/api/v1/website/requests', (r) => { // nothing is saved
      sent.push(r.request().postDataJSON())
      return r.fulfill({ json: { rooms: [], mail: false, total: null, currency: null, token: null } })
    })
    await page.emulateMedia({ reducedMotion: 'reduce' })
    for (const width of [360, 1280]) {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(path)
      if (open) await page.getByRole('main').getByRole('button', { name: open }).first().click()
      const form = open ? page.getByRole('dialog').getByRole('form') : page.getByRole('main').getByRole('form')
      const name = form.getByLabel('Your name'), message = form.getByLabel('Message'), alert = form.getByRole('alert')
      const send = form.getByRole('button', { name: /^Send/ })
      await expect(name).toHaveAttribute('placeholder', 'Enter your full name')
      await expect(form.getByLabel('Email')).toHaveAttribute('placeholder', 'name@example.com')
      if (example) {
        await expect(message).toHaveAttribute('placeholder', example)
        await expect(message).toHaveValue('')
      } else {
        await form.getByLabel('Check-in date').fill(day(60))
        await form.getByLabel('Check-out date').fill(day(62))
        await expect(form.getByText(/^Total|No room/).first()).toBeVisible()
      }
      expect((await boxes(page)).bad).toEqual([])
      await fits(page)
      await shot(page, `${what}-${width}`)

      const refused = async (key: string, typed: string) => {
        await expect(alert, typed).toHaveText(SAYS[key])
        await expect(name).toBeFocused()
        await expect(name).toHaveAccessibleDescription(SAYS[key])
      }
      await send.click() // nothing typed at all: our words, no pop-up of the browser for the email
      await refused('nameEmpty', 'empty form')
      await form.getByLabel('Email').fill('guest@example.test')
      for (const [typed, key] of NAMES.filter(([, key]) => key)) {
        await name.fill(typed)
        await expect(alert).toHaveCount(0) // typing takes the old words away
        await name.press('Enter')
        await refused(key, typed)
      }
      await noSeriousAxe(page)
      await fits(page)
      await shot(page, `${what}-${width}-wrong`)
      expect(sent).toHaveLength(0)
      if (example) { // the name is good now; an empty message is not
        await name.fill('Om')
        await send.click()
        await expect(alert).toHaveText(/^Please add/)
        await expect(message).toBeFocused()
        expect(sent).toHaveLength(0)
        await message.fill('Friday, 7 pm, 4 people')
      }
      const good = NAMES.filter(([, key]) => !key)
      for (const [i, [typed]] of good.entries()) {
        await name.fill(typed)
        if (i < good.length - 1) { // sent once per form; the others only have to pass the check
          await page.route('**/api/v1/website/requests', (r) => { sent.push(r.request().postDataJSON()); return r.fulfill({ status: 429, json: { code: 'TOO_MANY' } }) }, { times: 1 })
        }
        await send.click()
        await expect.poll(() => sent.length, typed).toBe(i + 1)
        if (i < good.length - 1) await expect(alert).toHaveText(/many requests/)
      }
      expect(sent.map((x) => x.name)).toEqual(good.map(([typed]) => typed))
      expect(sent.map((x) => x.topic)).toEqual(good.map(() => topic))
      expect(JSON.stringify(sent)).not.toMatch(/Example|Enter your|Write your|I would like/)
      sent.length = 0
    }
  })
}

test('front desk sees if a message is a table or a spa booking, with the name trimmed', async ({ page, request }, info) => {
  const name = `Topic ${info.project.name}`
  for (const [path, open] of [['/hotel/restaurant/', 'Book Your Table'], ['/hotel/', 'Book Your Experience'], ['/hotel/contact/', '']]) {
    await page.goto(path)
    if (open) await page.getByRole('main').getByRole('button', { name: open }).first().click()
    const form = open ? page.getByRole('dialog').getByRole('form') : page.getByRole('main').getByRole('form')
    await form.getByLabel('Your name').fill(`  ${name}  `)
    await form.getByLabel('Email').fill('guest@example.test')
    await form.getByLabel('Message').fill('Friday, 7 pm, 4 people')
    await form.getByRole('button', { name: 'Send Message' }).click()
    await expect(page.getByText('Thank you. The front desk has your request.')).toBeVisible()
  }
  for (const bad of ['A', 'a'.repeat(51), 'QA123'])
    expect((await request.post('/api/v1/website/requests', { data: { kind: 'message', name: bad, email: 'guest@example.test', message: 'Friday, 7 pm, 4 people' } })).status(), bad).toBe(400)
  await logIn(page, 'Front Desk A')
  await openSection(page, 'Website requests')
  const cards = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name, exact: true }) })
  await expect(cards).toHaveCount(3)
  expect(await cards.getByText(/^(Table booking|Spa booking|Message)$/).allInnerTexts()).toEqual(['Table booking', 'Spa booking', 'Message'])
  await noSeriousAxe(page)
  await cards.first().scrollIntoViewIfNeeded()
  await shot(page, 'topics')
  for (let left = 3; left > 0; left--) {
    await page.getByRole('button', { name: `Done: ${name}` }).first().click()
    await expect(cards).toHaveCount(left - 1)
  }
})

// The rest (a cleaner's linen, a guest's broken thing, a given-back item) needs a room in work: see linen, guest and lostfound.spec.ts.
const STAFF: [string, string, string[]][] = [
  ['Manager A', 'manager', ['Example: 10', 'Example: Black phone charger', 'Example: Lobby', 'Example: Shelf 2', 'Enter current password', 'Enter new password']],
  ['Supervisor A', 'supervisor', ['Search by room or cleaner name', 'Example: 10', 'Example: Black phone charger', 'Enter new password']],
  ['Front Desk A', 'front-desk', ['Search by room number', 'Example: Black phone charger', 'Example: BK-1024', 'Enter new password']],
  ['Admin A', 'admin', ['Example: Luxury Hotel', 'Example: Asia/Kolkata', 'Example: 30', 'Example: 90', 'Example: 1500', 'Example: 2', 'Search by name or email', 'Enter your full name', 'Search by room number', 'Example: 101', 'Example: 1', 'Enter new password']],
]
for (const [person, role, texts] of STAFF) {
  test(`staff forms (${person}): every box has a label and a placeholder`, async ({ page }) => {
    test.setTimeout(120_000)
    await page.goto('/login')
    await expect(page.getByLabel('Password')).toHaveAttribute('placeholder', 'Enter your password')
    await logIn(page, person)
    await expect(page.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()
    const seen = new Set<string>()
    for (const key of PAGES[role]) {
      await page.goto(`/${role}/${slug(key)}`)
      await expect(page.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()
      await expect(page.locator('.skeleton')).toHaveCount(0) // the lists have loaded
      if (role === 'admin' && ['users', 'rooms'].includes(key)) await page.getByRole('main').getByRole('button', { name: key === 'users' ? 'Add user' : 'Add room' }).click() // the form is in a popup
      await expect.poll(async () => (await boxes(page)).bad, key).toEqual([])
      for (const text of await page.locator('[placeholder]').evaluateAll((all) => all.map((e) => (e as HTMLInputElement).placeholder))) seen.add(text)
      for (const width of [360, 1280]) {
        await page.setViewportSize({ width, height: 900 })
        await fits(page)
      }
      if (['profile', 'lost', 'users', 'repairs', 'board'].includes(key)) await shot(page, `${role}-${key}`)
    }
    expect([...seen]).toEqual(expect.arrayContaining(texts))
  })
}

test('log in, sign up and PIN: placeholders, and "Select..." is never a value', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByLabel('Email')).toHaveAttribute('placeholder', 'name@example.com')
  await page.getByRole('button', { name: 'New here? Sign up' }).click()
  await expect(page.getByLabel('Your name')).toHaveAttribute('placeholder', 'Enter your full name')
  await expect(page.getByLabel('Password')).toHaveAttribute('placeholder', 'Create a password')
  expect((await boxes(page)).bad).toEqual([])
  await shot(page, 'signup')

  await page.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [{ user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' }] }))
  await page.goto('/login')
  const list = page.getByRole('combobox', { name: 'Cleaner' })
  await expect(list.locator('option:checked')).toHaveText('Select...')
  await expect(list).toHaveValue('')
  await list.selectOption({ label: 'Cleaner A1' })
  await expect(page.getByLabel('Type your PIN')).toHaveAttribute('placeholder', 'Enter your PIN')
  await shot(page, 'pin')
  await page.unroute('**/api/v1/auth/people')

  await logIn(page, 'Manager A')
  await openSection(page, 'Repairs')
  let posts = 0
  page.on('request', (r) => { if (r.method() === 'POST' && r.url().includes('/damage')) posts++ })
  for (const label of ['Which room?', 'What is wrong?']) await expect(page.getByLabel(label).locator('option:checked')).toHaveText('Select...')
  await page.getByRole('button', { name: 'Send report' }).click()
  await expect(page.getByLabel('Which room?')).toBeFocused()
  expect(posts).toBe(0)
})
