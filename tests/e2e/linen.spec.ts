import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { logIn, noSeriousAxe, openSection } from './helpers'

// Linen goes round on the real app: a cleaner collects dirty linen from a room (also when no clean linen is left) →
// the manager marks it washed, and adds new linen. Own room and own linen type, one per screen size.
const ROOM = { desktop: '209', phone: '210' }
const ITEM = { desktop: 'Sheets', phone: 'Bath towels' } // Sheets is the cleaner's first choice: it must work untouched
const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/linen-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

test('linen: cleaner collects dirty → washed, add new', async ({ browser }, info) => {
  test.setTimeout(120_000)
  const size = info.project.name as keyof typeof ROOM
  const [n, item] = [ROOM[size], ITEM[size]]
  const tab = async (person: string) => {
    const page = await (await browser.newContext(info.project.use)).newPage()
    await logIn(page, person)
    return page
  }

  // A guest leaves; the worker gives the room to a cleaner.
  const manager = await tab('Manager A')
  await openSection(manager, 'All rooms')
  const room = manager.getByRole('listitem').filter({ has: manager.getByText(`Room ${n}`, { exact: true }) })
  await room.getByRole('button', { name: `Guest checked out, room ${n}` }).click()
  await room.page().getByRole('button', { name: 'Check out', exact: true }).click()
  await expect(room).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
  const cleanerName = (await room.textContent())!.match(/Cleaner A\d+/)![0]

  const cleaner = await tab(cleanerName)
  await cleaner.getByRole('button', { name: new RegExp(`^Room ${n}\\b`) }).click({ timeout: 15_000 })
  await cleaner.getByText('Report dirty linen collected').click()
  if (item !== 'Sheets') await cleaner.getByLabel('Linen type').selectOption(item)
  await expect(cleaner.getByLabel('Quantity')).toHaveAttribute('placeholder', 'Example: 10')
  await cleaner.getByLabel('Quantity').fill('3')
  const collect = cleaner.getByRole('button', { name: 'Collect dirty' })

  await openSection(manager, 'Linen and laundry')
  const card = manager.getByRole('listitem').filter({ has: manager.getByRole('heading', { name: item, exact: true }) })
  await expect(card).toContainText('Clean: 0 · Dirty: 0')
  await expect(card).toContainText('Too low.')
  // Nothing dirty: the card says so, and Washed cannot be pressed.
  await expect(card).toContainText('Nothing to wash.')
  await expect(card.getByRole('button', { name: `Washed: ${item}` })).toBeDisabled()

  // No clean linen left: the dirty linen still reaches the laundry.
  await collect.click()
  await expect(said(cleaner)).toContainText(`Room ${n}: 3 × ${item} collected as dirty.`)
  await shot(cleaner, info, '1-cleaner')
  await manager.reload()
  await openSection(manager, 'Linen and laundry')
  await expect(card).toContainText('Clean: 0 · Dirty: 3')

  await card.getByLabel(`Quantity: ${item}`).fill('2')
  await card.getByRole('button', { name: `Washed: ${item}` }).click()
  await expect(card).toContainText('Clean: 2 · Dirty: 1')
  await expect(said(manager)).toContainText(`${item}: 2 washed.`)

  await card.getByLabel(`Quantity: ${item}`).fill('100')
  await card.getByRole('button', { name: `Add new: ${item}` }).click()
  await expect(card).toContainText('Clean: 102 · Dirty: 1')
  await expect(card).toContainText('Enough.')

  await shot(manager, info, '2-manager')
})
