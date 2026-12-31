import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// One repair, start to end, on the real app: the cleaner reports a water leak → a free maintenance
// person gets it (or it waits); the manager makes sure it is Maintenance A1 → Start, photo,
// Fixed → the AI summary (fake mode) and the photo go to the supervisor, who says "Not fixed" → fixed again → "Good work" → the daily report.
// Own rooms, one per screen size.
const ROOM = { desktop: '211', phone: '212' }
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/repairs-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

test('a leak goes cleaner → manager → maintenance → supervisor → report', async ({ browser }, info) => {
  test.setTimeout(180_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const job = `room ${n}, Water leak`
  const tab = async (person: string) => {
    const page = await (await browser.newContext(info.project.use)).newPage()
    await logIn(page, person)
    return page
  }

  // 1. A guest leaves; the worker gives the room to a cleaner.
  const manager = await tab('Manager A')
  await openSection(manager, 'All rooms')
  const card = manager.getByRole('listitem').filter({ has: manager.getByText(`Room ${n}`, { exact: true }) })
  await card.getByRole('button', { name: `Guest checked out, room ${n}` }).click()
  await card.page().getByRole('button', { name: 'Check out', exact: true }).click()
  await expect(card).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  const cleanerName = (await card.textContent())!.match(/Cleaner A\d+/)![0]

  // 2. The cleaner opens the room and reports the leak.
  const cleaner = await tab(cleanerName)
  await cleaner.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) }).click({ timeout: 15_000 })
  await cleaner.getByText('Report a problem in this room').click()
  await cleaner.getByRole('button', { name: 'Water leak' }).click()
  await shot(cleaner, info, '1-cleaner-report')
  await cleaner.getByRole('button', { name: 'Send to the manager' }).click()
  await expect(said(cleaner)).toContainText(`Room ${n}: Water leak reported.`)

  // 3. The manager sees who reported it and who got it. Other tests' repairs may keep both people busy, or give it to
  // someone else: then the manager gives it to Maintenance A1 by hand. Who gets it: tests/test_repairs_api.py.
  await openSection(manager, 'Open repairs')
  const open = manager.getByRole('region', { name: 'Open repairs' }).getByRole('listitem').filter({ hasText: `Room ${n}` })
  await expect(open).toContainText(/Given to Maintenance A\d, not started|New: nobody has it yet/, { timeout: 15_000 })
  await expect(open).toContainText(`Reported by ${cleanerName}`)
  const pick = manager.getByLabel(`Maintenance person for ${job}`)
  await pick.selectOption(await pick.getByRole('option', { name: /^Maintenance A1 / }).getAttribute('value'))
  await shot(manager, info, '2-manager-assign')
  if (!(await open.textContent())!.includes('Given to Maintenance A1,')) {
    await manager.getByRole('button', { name: `Assign ${job}` }).click()
    await expect(said(manager).filter({ hasText: `Room ${n}: given to Maintenance A1.` })).toBeVisible()
  }
  await expect(open).toContainText('Given to Maintenance A1, not started')

  // 4. Maintenance: Start, a photo, then Fixed (off until the photo is there); the job leaves the list.
  const fixer = await tab('Maintenance A1')
  const fix = async () => {
    await fixer.getByRole('button', { name: `Start: ${job}` }).click({ timeout: 15_000 })
    await expect(open).toContainText('Maintenance A1 is fixing it now', { timeout: 15_000 })
    const done = fixer.getByRole('button', { name: `Fixed: ${job}` })
    await expect(done).toHaveAttribute('aria-disabled', 'true')
    await shot(fixer, info, '3-maintenance-no-photo')
    const jpeg = await fixer.evaluate(() => {
      const c = document.createElement('canvas'); c.width = 64; c.height = 48
      const g = c.getContext('2d')!; g.fillStyle = 'teal'; g.fillRect(0, 0, 64, 48)
      return c.toDataURL('image/jpeg').split(',')[1]
    })
    await fixer.getByLabel(`Take photo: ${job}`).setInputFiles({ name: 'fixed.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(jpeg, 'base64') })
    await expect(fixer.getByLabel(`Take again: ${job}`)).toBeAttached()
    await expect(said(fixer)).toContainText(`Room ${n}: photo saved. Now press Fixed.`)
    await expect(done).toHaveAttribute('aria-disabled', 'false')
    await shot(fixer, info, '3-maintenance')
    await done.click()
    await expect(said(fixer)).toContainText(`Room ${n}: fixed. The supervisor will check it.`)
    await expect(fixer.getByRole('button', { name: job })).toHaveCount(0)
  }
  await fix()

  // 5. The supervisor checks, with the photo and the AI summary: not fixed → back to the same person; fixed again → good work.
  const supervisor = await tab('Supervisor A')
  let down = true // the photo cannot load at first; the page must try again by itself
  await supervisor.route('**/api/v1/photos/*', (r) => down ? r.fulfill({ status: 500, body: 'Internal Server Error' }) : r.continue())
  await openSection(supervisor, 'Open repairs')
  const toCheck = supervisor.getByRole('region', { name: 'Fixed: please check' }).getByRole('listitem').filter({ hasText: `Room ${n}` })
  await expect(toCheck).toContainText(`Reported by ${cleanerName}`, { timeout: 15_000 })
  await expect(toCheck.getByRole('img', { name: /Repair/ })).toHaveJSProperty('naturalWidth', 0)
  down = false
  await expect(toCheck.getByRole('img', { name: /Repair/ })).toHaveJSProperty('naturalWidth', 64, { timeout: 15_000 })
  await expect(toCheck).toContainText('AI summary (advice only, you decide)', { timeout: 30_000 })
  await expect(toCheck).toContainText('Looks fixed')
  await supervisor.getByRole('button', { name: `Not fixed: ${job}` }).click({ timeout: 15_000 })
  await expect(said(supervisor).filter({ hasText: `Room ${n}: sent back to Maintenance A1.` })).toBeVisible()
  await expect(open).toContainText('Sent back: not fixed yet', { timeout: 15_000 })
  await fix()
  const good = supervisor.getByRole('button', { name: `Good work: ${job}` })
  await expect(good).toBeVisible({ timeout: 15_000 })
  await expect(toCheck).toContainText('Looks fixed', { timeout: 30_000 })
  await shot(supervisor, info, '4-supervisor-check')
  await good.click()
  await expect(said(supervisor).filter({ hasText: `Room ${n}: good work saved for Maintenance A1.` })).toBeVisible()
  await expect(good).toHaveCount(0)

  // 6. The report counts it: at least this one good work and one sent back.
  await openSection(manager, 'Daily report')
  const row = manager.getByRole('region', { name: 'Per maintenance person' }).getByRole('row', { name: /Maintenance A1/ })
  await expect(row.getByRole('cell').nth(-2)).toHaveText(/^[1-9]/)
  await expect(row.getByRole('cell').last()).toHaveText(/^[1-9]/)
  await shot(manager, info, '5-report')
})
