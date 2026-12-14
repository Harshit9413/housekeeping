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

test('front desk sets a guest arrival time and sees the room is late', async ({ page }, info) => {
  test.setTimeout(120_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  // ponytail: fails in the 10 minutes before midnight (the time wraps to an hour already past today).
  const time = new Date(Date.now() + 10 * 60_000).toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })

  await logIn(page, 'Front Desk A')
  await card.first().getByText('Set guest arrival time').click()  // the time box is folded away
  await card.first().getByLabel(`Guest arrives at, room ${n}`).fill(time)
  await card.first().getByRole('button', { name: `Save time, guest arrival for room ${n}` }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: guest at ${time} saved. The board updates in a few seconds.`)

  // Not ready and the guest comes in 10 minutes: "Late", and the room joins "Arrivals waiting" (so two cards).
  await expect(card).toHaveCount(2, { timeout: 15_000 })
  await expect(card.first()).toContainText(`Guest at ${time}`)
  await expect(card.first()).toContainText("Late: won't be ready in time")
  await shot(page, info, '1-late')

  await card.first().getByText('Set guest arrival time').click()  // the time box is folded away
  await card.first().getByRole('button', { name: `Clear arrival time, room ${n}` }).click()
  await expect(said(page)).toHaveText(`✓ Room ${n}: arrival time cleared.`)
  await expect(card).toHaveCount(1, { timeout: 15_000 })
  await expect(card).not.toContainText('Guest at')
})
