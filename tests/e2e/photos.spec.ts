import { execFileSync } from 'node:child_process'
import { expect, test, type Page, type TestInfo } from '@playwright/test'
import { STACK } from '../../playwright.config'
import { find, logIn, logOut, noSeriousAxe, openSection } from './helpers'

// AI photo check on the real app: Admin turns R2 (photos) on → the cleaner must take 5 photos before Finish →
// agent #3 (fake AI mode: every check passes) writes its advice → the supervisor sees the photos and the AI summary, passes
// → the room is Ready. R2 and the hotel's AI mode are put back at the end, so the other specs see the seed's settings.
const ROOM = { desktop: '203', phone: '204' }
const SLOTS = ['Bed', 'Bathroom', 'Mirror', 'Floor', 'Whole room']

const said = (page: Page) => page.getByRole('status').filter({ hasText: /\S/ })

// No screen sets the hotel's AI mode in the POC (tests/test_photos.py sets it the same way).
const aiMode = (mode: 'ai' | null) =>
  execFileSync('docker', ['exec', `${STACK}-db-1`, 'psql', '-q', '-U', 'hk_admin', '-d', 'housekeeping', '-c',
    `UPDATE hotels SET inspection_mode = ${mode ? `'${mode}'` : 'NULL'} WHERE name = 'Demo Hotel A'`])

async function shot(page: Page, info: TestInfo, name: string) {
  await noSeriousAxe(page)
  const path = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/photos-${name}-${info.project.name}.png` : info.outputPath(`${name}.png`)
  await page.screenshot({ path, fullPage: true })
}

async function setR2(page: Page, on: boolean) {
  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Readiness rules' }).click()
  const r2 = page.getByRole('switch', { name: 'Cleaner must take room photos' })
  await expect(r2).toBeVisible()
  if ((await r2.getAttribute('aria-checked')) !== String(on)) {
    await r2.click()
    if (!on) await page.getByRole('alertdialog').getByRole('button', { name: 'Turn off' }).click()
  }
  await expect(r2).toHaveAttribute('aria-checked', String(on))
  await logOut(page)
}

test('photos: cleaner takes 5 photos → supervisor sees them and the AI summary → ready', async ({ page }, info) => {
  test.setTimeout(180_000)
  const number = ROOM[info.project.name as keyof typeof ROOM]
  const card = page.getByRole('listitem').filter({ has: page.getByText(`Room ${number}`, { exact: true }) })
  aiMode('ai')
  await setR2(page, true)
  try {
    // 1. Manager: checkout → agent #1 gives the room to a cleaner.
    await logIn(page, 'Manager A')
    await openSection(page, 'All rooms')
    await card.getByRole('button', { name: `Guest checked out, room ${number}` }).click()
    await card.page().getByRole('button', { name: 'Check out', exact: true }).click()
    await expect(card).toContainText(/Given to a cleaner · Cleaner A\d+/, { timeout: 15_000 })
    const cleaner = (await card.textContent())!.match(/Cleaner A\d+/)![0]
    await logOut(page)

    // 2. Cleaner: photo buttons are off until Start; Finish is refused until every photo is taken.
    await logIn(page, cleaner)
    await page.getByRole('button', { name: new RegExp(`^Room ${number}\\b`) }).click({ timeout: 15_000 })
    await expect(page.getByRole('heading', { name: `Room ${number}` })).toBeFocused()
    await expect(page.getByText('Press Start, then take the photos.')).toBeVisible()
    await expect(page.getByLabel('Take photo: Bed')).toBeDisabled()
    await page.getByRole('button', { name: 'Start' }).click()
    for (const item of ['Change the bed', 'Clean the bathroom', 'New towels', 'Clean the floor', 'Empty the bin']) await page.getByLabel(item).check()
    await page.getByLabel('Minibar and supplies restocked').check()
    await page.getByRole('button', { name: 'Finish' }).click()
    await expect(page.getByRole('alert').filter({ hasText: 'Take every photo first.' })).toBeVisible()

    for (const [i, slot] of SLOTS.entries()) {
      // A different colour per slot: the API refuses the same picture in two slots (SAME_PHOTO).
      const jpeg = await page.evaluate((hue) => {
        const c = document.createElement('canvas'); c.width = c.height = 8
        const g = c.getContext('2d')!; g.fillStyle = `hsl(${hue},80%,50%)`; g.fillRect(0, 0, 8, 8)
        return c.toDataURL('image/jpeg').split(',')[1]
      }, i * 70)
      await page.getByLabel(`Take photo: ${slot}`).setInputFiles({ name: `${i}.jpg`, mimeType: 'image/jpeg', buffer: Buffer.from(jpeg, 'base64') })
      await expect(page.getByLabel(`Take again: ${slot}`)).toBeAttached() // sent: the tile now offers a retake
    }
    await expect(page.getByText('5 of 5 photos taken')).toBeVisible()
    await expect(page.getByText('Take every photo first.')).toHaveCount(0) // the old warning goes once photos are sent
    await expect(page.getByText('✓ Taken')).toHaveCount(5)
    await shot(page, info, '1-cleaner-photos')
    await page.getByRole('button', { name: 'Finish' }).click()
    await expect(said(page)).toHaveText(`✓ Room ${number} sent for inspection.`)
    await logOut(page)

    // 3. Supervisor: 5 photos, then agent #3's advice (the list refreshes every 10 s); Pass.
    await logIn(page, 'Supervisor A')
    await openSection(page, 'Rooms to inspect')
    // the inspection card (the page also has a room board with the same room)
    const row = page.getByRole('listitem').filter({ has: page.getByText(`Room ${number}`, { exact: true }) }).filter({ hasText: 'Cleaned by' })
    await expect(row.getByRole('img')).toHaveCount(5, { timeout: 15_000 })
    await expect(row.getByRole('link', { name: `Open the Bed photo of room ${number} full size` })).toBeVisible()
    // The front desk logs in on another tab and takes over the shared cookie: this tab's photos must still load.
    const desk = find('Front Desk A')
    expect((await page.request.post('/api/v1/auth/login', { data: { email: desk.login, password: desk.secret } })).status()).toBe(200)
    await page.reload()
    await expect(row.getByRole('img')).toHaveCount(5, { timeout: 15_000 })
    for (const img of await row.getByRole('img').all()) await expect(img).toHaveJSProperty('naturalWidth', 8)
    await expect(row).toContainText('AI summary (advice only, you decide)', { timeout: 25_000 })
    await expect(row).not.toContainText('AI check running') // the waiting line goes once the advice is in
    await expect(row).toContainText('✓ Looks fine')
    await expect(row.getByLabel(`Why does room ${number} pass?`)).toHaveCount(0) // a reason is asked only when the AI found a problem
    await shot(page, info, '2-supervisor-ai')
    await row.getByRole('button', { name: `Pass room ${number}` }).click()
    await expect(said(page)).toContainText(`Room ${number} passed`)
    await logOut(page)

    // 4. Manager: with R2 on, the photos count, so agent #4 makes the room Ready.
    await logIn(page, 'Manager A')
    await openSection(page, 'All rooms')
    await expect(card).toContainText('Vacant · Ready', { timeout: 15_000 })
    await expect(card).toContainText(`Ready · ${cleaner}`)
    await logOut(page)
  } finally {
    await page.evaluate(() => localStorage.clear()).catch(() => {})
    await page.context().clearCookies()
    await setR2(page, false)
    aiMode(null)
  }
})
