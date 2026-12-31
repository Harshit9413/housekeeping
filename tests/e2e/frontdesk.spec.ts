import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, logOut, noSeriousAxe, openSection } from './helpers'

// Front desk on the real app, real database and real worker, at desktop and phone size.
// Manager presses "Guest checked out" → the agents give the room to a cleaner → the front desk sees the room's state
// (never the cleaner's name) and presses "Rush this room". Own rooms (not 101/102 of cleaning.spec), one per screen size.
const ROOM = { desktop: { number: '110', reason: 'VIP arrival' }, phone: { number: '111', reason: 'Early arrival' } }

const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  // Proof screenshots go to test-results/evidence (git ignores it) only when asked, like cleaning.spec.
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/frontdesk-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

test('front desk sees the room board and rushes a room', async ({ page }, info) => {
  test.setTimeout(120_000)
  const room = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${room.number}`, { exact: true }) })

  // 1. Manager: guest checked out, the worker gives the room to a cleaner.
  await logIn(page, 'Manager A')
  await openSection(page, 'All rooms')
  await card.getByRole('button', { name: `Guest checked out, room ${room.number}` }).click()
  await card.page().getByRole('button', { name: 'Check out', exact: true }).click()
  await expect(card).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  await logOut(page)
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()

  // 2. Front desk: the board, no arrivals in the demo data, the room's state but no cleaner name.
  await logIn(page, 'Front Desk A')
  await expect(page.getByRole('heading', { name: 'Arrivals waiting' })).toBeVisible()
  await expect(page.getByText('No arriving guest is waiting for a room.')).toBeVisible()
  await expect(card).toContainText('Given to a cleaner')
  await expect(card).toContainText(/Ready in about \d+ minutes/)
  await expect(page.getByRole('main')).not.toContainText(/Cleaner A\d/) // the front desk never sees who cleans
  await expect(page.getByRole('listitem').filter({ has: page.getByText('Room 101', { exact: true }) })).toContainText('VIP')
  const rush = card.getByRole('button', { name: `Rush this room (${room.number})` })
  await expect(rush).toBeVisible()
  // A room with no open task has nothing to rush.
  await expect(page.getByRole('listitem').filter({ has: page.getByText('Room 103', { exact: true }) }).getByRole('button', { name: /Rush/ })).toHaveCount(0)
  await shot(page, info, '1-board')

  // Search keeps only the matching room; a quiet room opens its arrival time box from the bell.
  const search = page.getByLabel('Find a room number')
  await search.fill('103')
  await expect(card).toHaveCount(0)
  const quiet = page.getByRole('listitem').filter({ has: page.getByText('Room 103', { exact: true }) })
  await quiet.locator('summary').click()
  await expect(quiet.getByLabel('Guest arrives at, room 103', { exact: true })).toBeVisible()
  await search.fill('')
  await expect(card).toBeVisible()

  // 3. Rush it: the reason is a pick list (no guest data). The room moves up and shows "Rushed".
  await page.getByLabel('Reason for a rush').selectOption({ label: room.reason })
  await rush.click()
  await expect(said(page)).toHaveText(`✓ Room ${room.number} rushed. It moves to the top of the cleaner's list.`)
  await expect(page.locator(':focus')).toHaveCount(1) // the keyboard's place is not lost
  await expect(card).toContainText('Rushed', { timeout: 15_000 })
  await expect(rush).toHaveCount(0) // rushed once is enough
  await shot(page, info, '2-rushed')
})
