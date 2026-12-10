import { randomUUID } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import type { Login } from './stack'

// P1-T12: log in as each of the 6 roles on the real app with the real seed (D-017), at desktop and phone size.
const logins: Login[] = JSON.parse(process.env.HK_E2E_LOGINS ?? '[]')
const hotels: Record<string, string> = JSON.parse(process.env.HK_E2E_HOTELS ?? '{}')
const find = (person: string) => logins.find((l) => l.person === person)!
// No logins means every test below would test nothing: fail loudly instead (run through `make e2e`, not by hand).
if (logins.length !== 20 || Object.keys(hotels).length !== 2) throw new Error('no seed logins: run `make e2e` (tests/e2e/stack.ts)')
const userId = (person: string) => find(person).login.replace('PIN, user id ', '')

const ROLES = [
  // role, seeded person, words on screen, may reset a PIN (PERMISSIONS: manager, supervisor, admin)
  { role: 'manager', person: 'Manager A', label: 'Manager', reset: true },
  { role: 'supervisor', person: 'Supervisor A', label: 'Supervisor', reset: true },
  { role: 'front_desk', person: 'Front Desk A', label: 'Front desk', reset: false },
  { role: 'admin', person: 'Admin A', label: 'Admin', reset: true },
  { role: 'staff', person: 'Cleaner A1', label: 'Room attendant', reset: false },
  { role: 'maintenance', person: 'Maintenance A1', label: 'Maintenance', reset: false },
]

// axe on every screen: serious or critical fails the test (TEST_PLAN, testing-playwright rule 5).
// The tags switch on the WCAG 2.2 AA rule (target-size), which axe leaves off by default.
const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']
async function noSeriousAxe(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze()
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => v.id)).toEqual([])
}

async function logIn(page: Page, person: string) {
  const { login, secret } = find(person)
  if (login.startsWith('PIN')) {
    await page.goto(`/?hotel=${hotels['Demo Hotel A']}`) // the shared-phone setup link
    await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused() // ISS-015: focus lands on the new title
    await noSeriousAxe(page)
    await page.getByRole('button', { name: person, exact: true }).click()
    await expect(page.getByRole('heading', { name: person })).toBeFocused()
    await noSeriousAxe(page) // the PIN pad, before any digit (a full PIN turns the keys off and axe skips them)
    for (const digit of secret) await page.getByRole('button', { name: digit, exact: true }).click()
    expect((await page.getByLabel('Type your PIN').inputValue()).length).toBe(6) // only the length: a value check would print the PIN on failure
  } else {
    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()
    await noSeriousAxe(page)
    await page.getByLabel('Email').fill(login)
    await page.getByLabel('Password').fill(secret)
  }
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}

for (const r of ROLES) {
  test(`${r.role} logs in, sees only their own screen, and logs out`, async ({ page }, info) => {
    await logIn(page, r.person)

    const home = page.locator(`section[data-role="${r.role}"]`)
    await expect(home.getByRole('heading', { name: `Hello, ${r.person}` })).toBeFocused()
    await expect(home).toContainText('Hotel: Demo Hotel A')
    await expect(home).toContainText(`Role: ${r.label}`)
    await noSeriousAxe(page)
    // Proof screenshots go to docs/evidence only when asked (HK_E2E_EVIDENCE=1), so a normal run leaves git clean.
    const shot = process.env.HK_E2E_EVIDENCE ? `docs/evidence/phase-1/P1-T12-${r.role}-${info.project.name}.png` : info.outputPath(`${r.role}.png`)
    await page.screenshot({ path: shot, fullPage: true })

    // The role check on the server: only manager, supervisor and admin may reset a PIN.
    // A made-up user id, so an allowed role gets "not found" and nothing changes.
    const res = await page.request.post('/api/v1/auth/pin-reset', { data: { user_id: randomUUID(), new_pin: '123456' } })
    expect(res.status()).toBe(r.reset ? 404 : 403)
    // The message too: a missing route would also give 404 NOT_FOUND, but not this message.
    expect(await res.json()).toMatchObject(r.reset ? { code: 'NOT_FOUND', message: 'User not found.' } : { code: 'FORBIDDEN' })

    await page.getByRole('button', { name: 'Log out' }).click()
    const back = find(r.person).login.startsWith('PIN') ? 'Who are you?' : 'Log in'
    await expect(page.getByRole('heading', { name: back })).toBeFocused()
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
  })
}

test('a phone set to hotel A shows only hotel A names, hotel B only hotel B names', async ({ page }) => {
  const names = (hotel: string) => logins.filter((l) => l.hotel === hotel && l.login.startsWith('PIN')).map((l) => l.person)
  for (const [hotel, other] of [['Demo Hotel A', 'Demo Hotel B'], ['Demo Hotel B', 'Demo Hotel A']]) {
    expect(names(hotel).length).toBeGreaterThan(0)
    await page.goto(`/?hotel=${hotels[hotel]}`)
    const list = page.getByRole('list')
    await expect(list.getByRole('button')).toHaveText(names(hotel).sort())
    for (const n of names(other)) await expect(page.getByRole('button', { name: n, exact: true })).toHaveCount(0)
    await noSeriousAxe(page)
  }
})

test('a hotel B manager cannot reset a hotel A PIN', async ({ page }) => {
  await logIn(page, 'Manager B')
  await expect(page.getByRole('heading', { name: 'Hello, Manager B' })).toBeFocused()
  const res = await page.request.post('/api/v1/auth/pin-reset', { data: { user_id: userId('Cleaner A1'), new_pin: '123456' } })
  expect(res.status()).toBe(404) // API_SPEC: another hotel's record is "not found", never "forbidden"
  expect(await res.json()).toMatchObject({ code: 'NOT_FOUND', message: 'User not found.' })
  await page.getByRole('button', { name: 'Log out' }).click()

  // Nothing changed: Cleaner A1 still logs in with the old PIN.
  await logIn(page, 'Cleaner A1')
  await expect(page.getByRole('heading', { name: 'Hello, Cleaner A1' })).toBeFocused()
})

test('a wrong password and a wrong PIN do not log in', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Email').fill(find('Manager A').login)
  await page.getByLabel('Password').fill('not-the-password')
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page.getByText('Wrong email or password')).toBeVisible()
  await noSeriousAxe(page)

  await page.goto(`/?hotel=${hotels['Demo Hotel A']}`)
  await page.getByRole('button', { name: 'Cleaner A2', exact: true }).click()
  const wrong = find('Cleaner A2').secret === '000000' ? '111111' : '000000'
  await page.getByLabel('Type your PIN').fill(wrong)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page.getByText('Wrong PIN. Try again.')).toBeVisible()
  await expect(page.getByLabel('Type your PIN')).toBeFocused() // ISS-016: the cursor is back in the PIN box
  await expect(page.getByLabel('Type your PIN')).toHaveValue('') // and the wrong PIN is cleared
  await noSeriousAxe(page)
  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
})
