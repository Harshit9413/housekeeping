import { expect, test } from '@playwright/test'
import { logOut, noSeriousAxe } from './helpers'

// The names screen (HK_NO_LOGIN). The test stack has it off, so the answers are faked here; tests/test_auth.py checks the real ones.
test('names screen: choose a name, then log in with a PIN or a password', async ({ page }, info) => {
  const me = { user_id: 'u2', display_name: 'Admin A', role: 'admin', hotel_id: 'h', hotel_name: 'Demo Hotel A', language: 'en' }
  const user = { id: 'u1', display_name: 'Cleaner A1', role: 'staff', email: null, is_active: true, has_pin: true, locked: false, waiting: false, you: false, has_work: false }
  await page.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [
    { user_id: 'u2', display_name: 'Admin A', role: 'admin' }, { user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' },
    { user_id: 'u3', display_name: 'Maintenance A1', role: 'maintenance' }] }))
  await page.route('**/api/v1/auth/pin-login', (r) => r.fulfill({ json: me }))
  let on = false // the faked login: without it the real server says "not logged in" and the app leaves the page, as it should
  page.on('response', (r) => { const p = new URL(r.url()).pathname; if (/auth\/(pin-)?login$/.test(p)) on = true; if (p.endsWith('/auth/logout')) on = false })
  await page.route('**/api/v1/auth/me', (r) => on ? r.fulfill({ json: me }) : r.fulfill({ status: 401, json: { code: 'NOT_LOGGED_IN' } }))
  await page.route('**/api/v1/auth/login', (r) => r.fulfill({ json: me }))
  await page.route('**/api/v1/auth/logout', (r) => r.fulfill({ status: 204 }))
  await page.route('**/api/v1/admin/users', (r) => r.fulfill({ json: [user] }))

  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
  await expect(page.getByLabel('Password')).toHaveCount(0)
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('pick.png'), fullPage: true })

  // Cleaners and maintenance are in lists: choosing a name opens the PIN pad.
  for (const [list, name, user_id] of [['Cleaner', 'Cleaner A1', 'u1'], ['Maintenance', 'Maintenance A1', 'u3']]) {
    await expect(page.getByRole('button', { name })).toHaveCount(0)
    await page.getByRole('combobox', { name: list }).selectOption({ label: name })
    await expect(page.getByRole('heading', { name })).toBeFocused()
    await noSeriousAxe(page)
    await page.getByRole('button', { name: 'Back', exact: true }).click()
    await page.getByRole('combobox', { name: list }).selectOption({ label: name })
    const sent = page.waitForRequest('**/api/v1/auth/pin-login', { timeout: 10_000 })
    await page.getByLabel('Type your PIN').fill('123456')
    await page.getByRole('button', { name: 'Log in', exact: true }).click()
    expect((await sent).postDataJSON()).toMatchObject({ user_id, pin: '123456' })
    await logOut(page)
  }

  await page.getByRole('button', { name: 'Admin A' }).click()
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()
  await expect(page.getByText('Admin A (Admin): use your email and password.')).toBeVisible()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('login.png'), fullPage: true })
  await page.getByRole('button', { name: 'New here? Sign up' }).click()
  await page.getByRole('button', { name: 'Back to log in' }).click()
  await page.getByRole('button', { name: 'Back to the list of names' }).click()
  await page.getByRole('button', { name: 'Admin A' }).click()
  await page.getByLabel('Email').fill('admin@example.test')
  await page.getByLabel('Password').fill('fake-password')
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Hello, Admin A' })).toBeFocused()
  await expect(page.getByRole('button', { name: 'Switch to staff PIN login' })).toHaveCount(0)
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Users' }).click()
  await expect(page.getByText('Cleaner A1').first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'New PIN for Cleaner A1' })).toBeVisible()
  await logOut(page)
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
})

test('names screen: open a guest page from the names screen and see who got the request', async ({ page }, info) => {
  const token = 'a'.repeat(32)
  const view = { room_number: '207', accepting: true, open: [] as object[], stayover: true, green_today: false, demo: true }
  await page.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [{ user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' }] }))
  await page.route('**/api/v1/guest/rooms', (r) => r.fulfill({ json: [{ number: '207', token }] }))
  await page.route('**/api/v1/guest/room', (r) => r.fulfill({ json: view }))
  await page.route('**/api/v1/guest/requests', (r) => r.fulfill({ status: 201, json: { ...view, open: [
    { item: 'towels', qty: 1, cleaner: 'Cleaner A1' }, { item: 'blanket', qty: 1, cleaner: null }] } }))

  await page.goto('/login')
  await noSeriousAxe(page)
  await page.getByLabel('Open the guest page of a room').selectOption({ label: 'Room 207' })
  await expect(page.getByRole('heading', { name: 'Room 207' })).toBeVisible()
  await page.getByRole('button', { name: 'Towels' }).click()
  await expect(page.getByText('Given to Cleaner A1')).toBeVisible()
  await expect(page.getByText('Not given to anyone')).toBeVisible()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('guest.png'), fullPage: true })
  await page.getByRole('link', { name: 'Back to the names' }).click()
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
})
