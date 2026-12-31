import { expect, test, type Page } from '@playwright/test'
import { logIn, noSeriousAxe } from './helpers'

// Bugs 64 and 66 to 70: the message box of every staff page, "1 room", and Admin > Readiness rules with its history.
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })
const shot = async (page: Page, name: string) => { if (process.env.HK_E2E_SHOTS) await page.screenshot({ path: `${process.env.HK_E2E_SHOTS}/${name}-${test.info().project.name}.png` }) }

test('rules: a rule goes off only after the question, the history gets one line, the supervisor sees the notice', async ({ page, browser }) => {
  test.setTimeout(120_000)
  page.on('dialog', () => { throw new Error('a browser popup') })
  await logIn(page, 'Admin A')
  await expect(page.getByRole('heading', { name: 'Hello, Admin A' })).toBeVisible()
  await page.goto('/admin/rules')
  const inspect = page.getByRole('switch', { name: 'Supervisor must inspect the room' })
  const ask = page.getByRole('alertdialog', { name: 'Turn off "Supervisor must inspect the room"?' })
  const lines = page.getByRole('listitem').filter({ hasText: /On to Off|Off to On|Not recorded/ })
  await expect(inspect).toHaveAttribute('aria-checked', 'true')
  await expect(inspect).toHaveAccessibleDescription('While this is on, a cleaned room becomes Ready only after a supervisor passes it.')
  await expect(page.getByRole('main')).not.toContainText(/\bR[1-6]\b/)
  await expect(page.getByRole('listitem').filter({ hasText: 'Always on' })).toHaveText([/guest has left/, /Cleaning is done/, /Restock is done/, /no open problem/])
  await expect(lines.last()).toContainText('Not recorded') // the setup's first version
  const before = await lines.count()
  const top = await lines.first().textContent()

  for (const leave of [() => ask.getByRole('button', { name: 'Cancel' }).click(), () => page.keyboard.press('Escape')]) {
    await inspect.click()
    await expect(ask).toContainText('Rooms can become Ready without supervisor inspection. Do you want to continue?')
    await expect(ask.getByRole('button', { name: 'Cancel' })).toBeFocused()
    await noSeriousAxe(page)
    await shot(page, 'rules-ask')
    await leave()
    await expect(ask).toHaveCount(0)
    await expect(inspect).toBeFocused()
    await page.reload()
    await expect(inspect).toHaveAttribute('aria-checked', 'true')
    await expect(lines.first()).toHaveText(top!)
    await expect(lines).toHaveCount(before)
  }

  const sup = await (await browser.newContext({ viewport: page.viewportSize() })).newPage()
  await logIn(sup, 'Supervisor A')
  await expect(sup.getByRole('heading', { name: 'Hello, Supervisor A' })).toBeVisible()
  await sup.goto('/supervisor/inspections')
  await expect(sup.getByRole('heading', { name: 'Rooms to inspect' })).toBeVisible()
  await expect(sup.getByText('The inspection rule is off.')).toHaveCount(0)
  try {
    await inspect.click()
    await ask.getByRole('button', { name: 'Turn off' }).click()
    await expect(inspect).toHaveAttribute('aria-checked', 'false')
    await expect(said(page)).toContainText('"Supervisor must inspect the room" is now off')
    await expect(lines.first()).toContainText('Supervisor must inspect the room: On to Off')
    await expect(lines.first()).toContainText('Admin A')
    await expect(lines).toHaveCount(Math.min(10, before + 1))
    await expect(page.getByText('The inspection rule is off.')).toBeVisible()
    await expect(sup.getByText('The inspection rule is off.')).toBeVisible({ timeout: 15_000 })
    for (const p of [page, sup]) { await noSeriousAxe(p); await shot(p, p === page ? 'rules-off' : 'inspect-off') }
    for (const width of [360, 1280]) {
      await page.setViewportSize({ width, height: 800 })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${width}px`).toBe(true)
      if (process.env.HK_E2E_SHOTS) await page.screenshot({ path: `${process.env.HK_E2E_SHOTS}/rules-${width}.png`, fullPage: true })
    }
  } finally {
    if ((await inspect.getAttribute('aria-checked')) === 'false') await inspect.click() // On needs no question
  }
  await expect(inspect).toHaveAttribute('aria-checked', 'true')
  await expect(ask).toHaveCount(0)
  await expect(lines.first()).toContainText('Supervisor must inspect the room: Off to On')
  await expect(sup.getByText('The inspection rule is off.')).toHaveCount(0, { timeout: 15_000 })
  await sup.context().close()
})

test('message box: top right, X, 5 seconds, waits for mouse and focus, newest only; errors stay; 1 room', async ({ page }) => {
  test.setTimeout(120_000)
  const room = (n: number) => ({ id: `11111111-1111-4111-8111-00000000000${n}`, number: `10${n}`, floor: 1, room_type: 'standard', turned_off: false, occupancy: 'vacant', condition: 'dirty',
    task_status: null, to_inspect: false, guest: false, booked: 0, expected: false, history: false, problem: null, since: null, more: 0, cleaning: 'dirty', needs_cleaner: true, task_id: null, staff_id: null, cleaner: null, rushed: false, late: false })
  let rooms = [room(1), room(2)]
  let fail = false
  await page.route('**/api/v1/admin/rooms', (r) => r.fulfill({ json: rooms }))
  await page.route('**/api/v1/admin/rooms/*', (r) => fail ? r.fulfill({ status: 409, json: { code: 'ROOM_NUMBER_TAKEN' } }) : r.fulfill({ json: {} })) // nothing here changes a real room
  await logIn(page, 'Admin A')
  await expect(page.getByRole('heading', { name: 'Hello, Admin A' })).toBeVisible()
  await page.goto('/admin/rooms')
  const save = async (n: string) => {
    await page.getByRole('button', { name: `Edit room ${n}` }).click()
    await page.getByRole('dialog').getByRole('button', { name: /^(Save|Update)/ }).click()
  }
  const message = said(page)
  await save('101')
  await save('102')
  await expect(message).toHaveText('✓ Room 102 updated') // only the newest
  const box = (await message.locator('p').boundingBox())!, view = page.viewportSize()!
  expect(view.width - box.x - box.width).toBeLessThan(40)
  expect(box.y).toBeLessThan(120)
  await shot(page, 'message')
  await noSeriousAxe(page)
  await message.getByRole('button', { name: 'Close' }).click()
  await expect(message).toHaveCount(0)

  await save('101')
  await expect(message).toBeVisible()
  const t0 = Date.now()
  await expect(message).toHaveCount(0, { timeout: 8_000 })
  expect(Date.now() - t0).toBeGreaterThan(3_500)

  await save('101') // the keyboard is on it: it waits
  await message.getByRole('button', { name: 'Close' }).focus()
  await page.waitForTimeout(6_500)
  await expect(message).toBeVisible()
  await page.getByRole('button', { name: 'Add room' }).focus()
  await expect(message).toHaveCount(0, { timeout: 8_000 })
  if (test.info().project.name === 'desktop') {
    await save('102')
    await message.locator('p').hover()
    await page.waitForTimeout(6_500)
    await expect(message).toBeVisible()
    await page.mouse.move(5, 500)
    await expect(message).toHaveCount(0, { timeout: 8_000 })
  }

  fail = true
  await save('101')
  const err = page.getByRole('alert').filter({ hasText: /\S/ })
  await expect(err).toBeVisible()
  await page.waitForTimeout(6_500)
  await expect(err).toBeVisible() // an error never goes by itself
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click()

  // 0, 1 and 2 rooms
  await page.route('**/api/v1/rooms', (r) => r.fulfill({ json: { rooms, counts: {} } }))
  await page.context().clearCookies()
  await page.evaluate(() => sessionStorage.clear())
  await logIn(page, 'Supervisor A')
  await expect(page.getByRole('heading', { name: 'Hello, Supervisor A' })).toBeVisible()
  for (const [n, words] of [[0, '0 rooms'], [1, '1 room'], [2, '2 rooms']] as const) {
    rooms = [room(1), room(2)].slice(0, n)
    await page.goto('/supervisor/board')
    await expect(page.getByText(words, { exact: true })).toHaveCount(n ? 2 : 1) // the page's total and the floor
  }
})
