import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe } from './helpers'

// Late rooms: the front desk saves the time a guest arrives; a room that won't be ready by then says "Late".
// Own rooms (not used by other specs), one per screen size. The time is cleared at the end so other specs see no arrivals.
const ROOM = { desktop: '114', phone: '117' }
test.use({ timezoneId: 'Asia/Kolkata' }) // the demo hotel's time zone (db/seed.py)

const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/late-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

/** What the page shows for 15:34: 3:34 PM (web/src/dates.ts). */
const shows = (hm: string) => `${Number(hm.slice(0, 2)) % 12 || 12}${hm.slice(2)} ${Number(hm.slice(0, 2)) < 12 ? 'AM' : 'PM'}`

test('front desk sets a guest arrival time and sees the room is late', async ({ page }, info) => {
  test.setTimeout(120_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  // ponytail: fails in the 10 minutes before midnight (the time wraps to an hour already past today).
  const time = new Date(Date.now() + 10 * 60_000).toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })

  await logIn(page, 'Front Desk A')
  await card.locator('summary').click()  // the time box is folded away
  await card.getByLabel(`Guest arrives at, room ${n}`).fill(time)
  await card.getByRole('button', { name: `Save time, guest arrival for room ${n}` }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: guest at ${shows(time)} saved. The board updates in a few seconds.`)

  // Not ready and the guest comes in 10 minutes: "Late", and the room moves up to "Arrivals waiting" (one card, not two).
  await expect(card).toContainText(`Guest at ${shows(time)}`, { timeout: 15_000 })
  await expect(card).toHaveCount(1)
  await expect(card).toContainText("Late: won't be ready in time")
  await shot(page, info, '1-late')

  await card.locator('summary').click()  // the time box is folded away
  await card.getByRole('button', { name: `Clear arrival time, room ${n}` }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: arrival time cleared.`)
  await expect(card).not.toContainText('Guest at', { timeout: 15_000 })
  await expect(card).toHaveCount(1)
})

test('a time that has passed today: a warning first, then it can be saved for tomorrow', async ({ page }, info) => {
  test.setTimeout(120_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  const hhmm = (min: number) => new Date(Date.now() + min * 60_000).toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })
  const [passed, later] = [hhmm(-2), hhmm(30)]
  test.skip(passed > later, 'the half hour around midnight: tests/test_tasks_api.py checks that with a set clock')

  await logIn(page, 'Front Desk A')
  await card.locator('summary').click()
  const box = card.getByLabel(`Guest arrives at, room ${n}`)
  const save = card.getByRole('button', { name: `Save time, guest arrival for room ${n}` })
  const warning = card.getByRole('alert')
  await box.fill(passed)
  await save.click()
  await expect(warning).toContainText('This time has already passed today. Is the guest arriving tomorrow?')
  await shot(page, info, '2-passed')
  await warning.getByRole('button', { name: 'Change time' }).click()
  await expect(warning).toHaveCount(0)
  await expect(box).toBeFocused()
  await expect(card).not.toContainText('Guest at') // nothing saved yet
  await box.fill(later)
  await save.click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: guest at ${shows(later)} saved. The board updates in a few seconds.`)
  await expect(card).toContainText(`Guest at ${shows(later)}`, { timeout: 15_000 })

  await card.locator('summary').click()
  await box.fill(passed)
  await save.click()
  await warning.getByRole('button', { name: 'Save for tomorrow' }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: guest tomorrow at ${shows(passed)} saved. The board updates in a few seconds.`)
  await expect(card).toContainText(`Guest tomorrow at ${shows(passed)}`, { timeout: 15_000 })
  await expect(card).not.toContainText('Late')
  await shot(page, info, '3-tomorrow')

  await card.getByRole('button', { name: `Clear arrival time, room ${n}` }).click()
  await expect(card).not.toContainText('Guest tomorrow', { timeout: 15_000 })
})
