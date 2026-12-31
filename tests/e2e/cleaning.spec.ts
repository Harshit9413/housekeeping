import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, logOut, noSeriousAxe, openSection } from './helpers'

// P3-T13: the whole cleaning loop on the real app, real database and real worker, at desktop and phone size.
// Manager presses "Guest checked out" → the agents give the room to a cleaner → the cleaner does E-01 and E-02 →
// the supervisor fails it once (back to the same cleaner), then passes it → the manager sees it Ready (Vacant · Ready).
// Each screen size uses its own room, so the two runs never touch the same room.
const ROOM = { desktop: { number: '101', flag: 'VIP', reason: 'VIP' }, phone: { number: '102', flag: 'Early arrival', reason: 'early arrival' } }

// The message box (role status). The update bar keeps an empty one on every page, so skip empty ones.
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  // Proof screenshots go to test-results/evidence (git ignores it) only when asked (HK_E2E_EVIDENCE=1), so a normal run leaves git clean.
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/P3-T13-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

async function cleanRoom(page: Page, info: TestInfo, cleaner: string, room: (typeof ROOM)['desktop'], round: string) {
  await logIn(page, cleaner)
  await expect(page.getByRole('heading', { name: `Hello, ${cleaner}` })).toBeFocused()
  // E-01 My rooms: the room, its cleaning type, its flag and why it comes first.
  const card = page.getByRole('button', { name: new RegExp(`^Room ${room.number}\\b`) })
  await expect(card).toBeVisible({ timeout: 15_000 }) // the list refreshes every 10 s
  await expect(card).toContainText('Departure clean')
  await expect(card).toContainText(room.flag)
  await expect(card).toContainText(`Why first: ${room.reason}`)
  // Step 1: the first room is shown as "Next room", with a count of rooms done today.
  await expect(page.getByRole('heading', { name: 'Next room' })).toBeVisible()
  await expect(page.getByText(/^\d+ of \d+ rooms? done today$/)).toBeVisible()
  await shot(page, info, `${round}-E01-my-rooms`)

  // E-02 Room / checklist: ticks are off until Start.
  await card.click()
  await expect(page.getByRole('heading', { name: `Room ${room.number}` })).toBeFocused()
  await expect(page.getByLabel('Change the bed')).toBeDisabled()
  await shot(page, info, `${round}-E02-before-start`)
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.getByRole('button', { name: 'Finish' })).toBeVisible()

  // Finish is refused while a Must do item is open (the server checks, not only the screen).
  await page.getByLabel('Change the bed').check()
  await page.getByLabel('Clean the bathroom').check()
  await page.getByRole('button', { name: 'Finish' }).click()
  // filter: Next.js adds its own empty role="alert" (the route announcer), so pick ours by its text.
  await expect(page.getByRole('alert').filter({ hasText: 'Tick every Must do item' })).toBeVisible()
  await shot(page, info, `${round}-E02-finish-refused`)

  for (const item of ['New towels', 'Clean the floor', 'Empty the bin']) await page.getByLabel(item).check()
  await page.getByLabel('Minibar and supplies restocked').check()
  if (round === '3') await page.getByRole('button', { name: 'One more Water' }).click() // the guest drank a water
  await page.getByRole('button', { name: 'Finish' }).click()
  await expect(said(page)).toHaveText(`✓ Room ${room.number} sent for inspection.`)
  await expect(page.getByRole('heading', { name: 'My rooms' })).toBeFocused()
  await expect(page.getByText(/^[1-9]\d* of \d+ rooms? done today$/)).toBeVisible() // the finished room counts
  await shot(page, info, `${round}-E01-after-finish`)
  await logOut(page)
}

async function inspect(page: Page, info: TestInfo, room: (typeof ROOM)['desktop'], pass: boolean, round: string) {
  await logIn(page, 'Supervisor A')
  await openSection(page, 'Rooms to inspect')
  const button = page.getByRole('button', { name: `${pass ? 'Pass' : 'Fail'} room ${room.number}` })
  await expect(button).toBeVisible({ timeout: 15_000 })
  await shot(page, info, `${round}-supervisor-list`)
  // The Room board says "Clean, not checked" for exactly the rooms in this list; a clean room with a guest in it is "Clean".
  const listed = await page.getByRole('button', { name: /^Fail room / }).count()
  await openSection(page, 'Room board')
  await expect(page.locator(`[data-tile="${room.number}"]`)).toContainText('Clean, not checked')
  await expect(page.locator('[data-tile]').filter({ hasText: 'Clean, not checked' })).toHaveCount(listed)
  await expect(page.locator('[data-tile][title^="Occupied"]').filter({ hasText: 'Clean, not checked' })).toHaveCount(0)
  await expect(page.locator('[data-tile][title^="Occupied"]').filter({ hasText: /Clean$|Clean(?!,)/ }).first()).toBeVisible()
  const legend = page.getByRole('list', { name: 'Colours' }).getByRole('listitem')
  await expect(legend.filter({ hasText: 'Clean, not checked' })).toHaveText(new RegExp(`Clean, not checked ${listed}$`))
  await shot(page, info, `${round}-supervisor-board`)
  await openSection(page, 'Rooms to inspect')
  await button.click()
  await expect(said(page)).toContainText(`Room ${room.number} ${pass ? 'passed' : 'failed'}`)
  await expect(page.locator(':focus')).toHaveCount(1) // ISS-045: the keyboard's place is not lost
  await expect(button).toHaveCount(0)
  await logOut(page)
}

test('checkout → clean → fail → clean again → pass → ready', async ({ page }, info) => {
  test.setTimeout(180_000)
  const room = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${room.number}`, { exact: true }) })

  // 1. Manager: all rooms with counts, then "Guest checked out".
  await logIn(page, 'Manager A')
  const stage = async (s: string) => { const n = page.locator(`[data-stage="${s}"] b`); await expect(n).toHaveText(/^\d+$/); return Number(await n.textContent()) }
  const steps = await Promise.all(['dirty', 'progress', 'check', 'clean', 'ready', 'out'].map(stage))
  await expect(page.locator('[data-stage="check"]')).toContainText('Clean, not checked')
  expect(steps[3]).toBeGreaterThan(0) // clean rooms with a guest have their own line
  await shot(page, info, '0-manager-dashboard')
  await openSection(page, 'All rooms')
  await expect(page.getByRole('heading', { name: 'All rooms' })).toBeVisible()
  await expect(page.getByRole('group', { name: 'Show rooms' }).getByRole('button', { name: `All ${steps.reduce((a, b) => a + b)}` })).toBeVisible() // every room is counted once
  await expect(page.getByRole('heading', { name: 'Floor 1', exact: true })).toBeVisible()
  await expect(page.getByText(/Ready for arriving guests: \d+ of \d+ rooms?/)).toBeVisible()
  await expect(card).toContainText('Occupied · Clean')
  await shot(page, info, '1-manager-before')
  await card.getByRole('button', { name: `Guest checked out, room ${room.number}` }).click()
  await card.page().getByRole('button', { name: 'Check out', exact: true }).click()
  await expect(said(page)).toContainText(`Room ${room.number} checked out`)
  await expect(page.locator(':focus')).toHaveCount(1) // ISS-045: the keyboard's place is not lost
  // The worker runs agent #2 (priority) then agent #1 (gives it to a cleaner).
  await expect(card).toContainText(/Vacant · Dirty/, { timeout: 15_000 })
  await expect(card).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  const cleaner = (await card.textContent())!.match(/Cleaner A\d+/)![0]
  // Filter buttons: "Clean" hides our now-dirty room, "All" brings it back.
  const show = page.getByRole('group', { name: 'Show rooms' })
  await show.getByRole('button', { name: /^Clean \d+$/ }).click()
  await expect(show.getByRole('button', { name: /^Clean \d+$/ })).toHaveAttribute('aria-pressed', 'true')
  await expect(card).toHaveCount(0)
  await show.getByRole('button', { name: /^All \d+$/ }).click()
  await expect(card).toContainText('Vacant · Dirty')
  await shot(page, info, '2-manager-assigned')
  await logOut(page)

  // 2. The cleaner cleans; the supervisor fails it; it comes back to the same cleaner; clean again; pass.
  await cleanRoom(page, info, cleaner, room, '3')
  await inspect(page, info, room, false, '4')
  await cleanRoom(page, info, cleaner, room, '5')
  await inspect(page, info, room, true, '6')

  // Front desk: the water the cleaner logged, marked "guest has left" (a departure); Charged takes it off the list.
  await logIn(page, 'Front Desk A')
  await openSection(page, 'Minibar to charge')
  const charge = page.getByRole('button', { name: `Room ${room.number}, Water × 1: charged`, exact: true })
  await expect(charge).toBeVisible({ timeout: 15_000 })
  await expect(page.getByRole('listitem').filter({ has: charge })).toContainText('Guest has left')
  await charge.click()
  await expect(said(page)).toContainText(`Room ${room.number}: marked as charged.`)
  await expect(charge).toHaveCount(0)
  await logOut(page)

  // 3. Manager: the room is Ready (agent #4 decided; nobody pressed a "ready" button).
  await logIn(page, 'Manager A')
  await openSection(page, 'All rooms')
  // Agent #4 set the task to Ready; the card shows it with the cleaner who did it.
  await expect(card).toContainText('Vacant · Ready', { timeout: 15_000 })
  await expect(card).toContainText(`Ready · ${cleaner}`)
  await expect(card).not.toContainText(/Not ready|Given to a cleaner|Being cleaned|Waiting for inspection/)
  await expect(card.getByRole('button')).toHaveCount(0) // a vacant room has no checkout button
  await shot(page, info, '7-manager-ready')
})
