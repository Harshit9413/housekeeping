import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { find, hotels, logIn, logOut, logins, noSeriousAxe, openSection } from './helpers'

// P1-T12: log in as each of the 6 roles on the real app with the real seed (D-017), at desktop and phone size.
const ROLES = [
  // role, seeded person, words on screen, may reset a PIN (PERMISSIONS: manager, supervisor, admin)
  { role: 'manager', person: 'Manager A', label: 'Manager', reset: true },
  { role: 'supervisor', person: 'Supervisor A', label: 'Supervisor', reset: true },
  { role: 'front_desk', person: 'Front Desk A', label: 'Front desk', reset: false },
  { role: 'admin', person: 'Admin A', label: 'Admin', reset: true },
  { role: 'staff', person: 'Cleaner A1', label: 'Room attendant', reset: false },
  { role: 'maintenance', person: 'Maintenance A1', label: 'Maintenance', reset: false },
]

for (const r of ROLES) {
  test(`${r.role} logs in, sees only their own screen, and logs out`, async ({ page }, info) => {
    await logIn(page, r.person)

    const home = page.locator(`section[data-role="${r.role}"]`)
    await expect(home.getByRole('heading', { name: `Hello, ${r.person}` })).toBeFocused()
    await expect(home).toContainText('Hotel: Demo Hotel A')
    await expect(home).toContainText(`Role: ${r.label}`)
    await noSeriousAxe(page)
    // Proof screenshots go to test-results/evidence (git ignores it) only when asked (HK_E2E_EVIDENCE=1), so a normal run leaves git clean.
    const shot = process.env.HK_E2E_EVIDENCE ? `test-results/evidence/P1-T12-${r.role}-${info.project.name}.png` : info.outputPath(`${r.role}.png`)
    await page.screenshot({ path: shot, fullPage: true })

    // The role check on the server: only manager, supervisor and admin may reset a PIN.
    // A made-up user id, so an allowed role gets "not found" and nothing changes.
    const res = await page.request.post('/api/v1/auth/pin-reset', { data: { user_id: randomUUID(), new_pin: '123456' } })
    expect(res.status()).toBe(r.reset ? 404 : 403)
    // The message too: a missing route would also give 404 NOT_FOUND, but not this message.
    expect(await res.json()).toMatchObject(r.reset ? { code: 'NOT_FOUND', message: 'User not found.' } : { code: 'FORBIDDEN' })

    await logOut(page)
    const back = find(r.person).login.startsWith('PIN') ? 'Who are you?' : 'Log in'
    await expect(page.getByRole('heading', { name: back })).toBeFocused()
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
  })
}

test('a phone set to hotel A shows hotel A names only', async ({ page }) => {
  // D-032: Hotel B is gone; the hotel walls are proved by the pytest hotel-wall tests (test_rls.py and others).
  const names = logins.filter((l) => l.login.startsWith('PIN')).map((l) => l.person)
  expect(names.length).toBe(10)
  await page.goto(`/?hotel=${hotels['Demo Hotel A']}`)
  await expect(page.getByRole('list').getByRole('button')).toHaveText(names.sort())
  await noSeriousAxe(page)
})

test('/login always opens the email login; the names page only opens from the staff phone link', async ({ page }) => {
  const names = page.getByRole('heading', { name: 'Who are you?' })
  await logIn(page, 'Cleaner A1') // through the phone link
  await expect(page.getByRole('heading', { name: 'Hello, Cleaner A1' })).toBeVisible()
  await logOut(page)
  await expect(names).toBeFocused() // the shared phone is ready for the next cleaner
  await page.reload()
  await expect(names).toBeFocused()
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused() // nothing was remembered
  await expect(page.getByRole('button', { name: 'Back to the list of names' })).toHaveCount(0)
  await logIn(page, 'Manager A')
  await openSection(page, 'All rooms')
  await expect(page.getByRole('button', { name: 'Switch to staff PIN login' })).toHaveCount(0)
  await logOut(page)
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()
})

test('a wrong password and a wrong PIN do not log in', async ({ page }) => {
  await page.goto('/login')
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
