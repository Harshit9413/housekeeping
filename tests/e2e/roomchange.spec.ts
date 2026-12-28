import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Step 3: the supervisor changes one room on the real app, real database and real worker, at desktop and phone size.
// Out of order → Back in service (Dirty, a cleaning task). No choice can make a room Clean, Inspected or Ready.
// Own rooms (not 101/102 of cleaning.spec or 110/111 of frontdesk.spec), one per screen size.
const ROOM = { desktop: '115', phone: '116' }

const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/roomchange-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

test('supervisor puts a room out of order and back in service', async ({ page }, info) => {
  test.setTimeout(120_000)
  const n = ROOM[info.project.name as keyof typeof ROOM]
  const row = page.getByRole('listitem').filter({ has: page.getByText(`Room ${n}`, { exact: true }) })
  const pick = page.getByLabel(`New state for room ${n}`)
  const go = page.getByRole('button', { name: `Change room ${n}` })

  await logIn(page, 'Supervisor A')
  await openSection(page, 'Change a room')
  await expect(page.getByRole('heading', { name: 'Change a room' })).toBeVisible()
  await expect(row).toContainText('Clean')
  // Only safe choices: never Clean, Inspected or Ready.
  await expect(pick.getByRole('option')).toHaveText(['Needs cleaning', 'Out of order', 'Out of service'])
  await pick.selectOption('out_of_order')
  await shot(page, info, '1-before')
  await go.click()
  await expect(said(page)).toContainText(`Room ${n}: Out of order`)
  await expect(row).toContainText('Out of order', { timeout: 15_000 })
  await expect(pick.getByRole('option')).toHaveText(['Back in service (needs cleaning)', 'Out of service'])
  await shot(page, info, '2-out-of-order')

  await go.click() // the first choice: Back in service
  await expect(row).toContainText('Dirty', { timeout: 15_000 })
  await expect(pick.getByRole('option')).toHaveText(['Out of order', 'Out of service']) // it has a cleaning task now
  await shot(page, info, '3-back-in-service')
})
