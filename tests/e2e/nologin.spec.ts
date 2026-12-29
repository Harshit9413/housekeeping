import { expect, test } from '@playwright/test'
import { noSeriousAxe } from './helpers'

// Logins off (HK_NO_LOGIN). The test stack has logins on, so the three answers are faked here; tests/test_auth.py checks the real ones.
test('no login: tap a name, go straight in, switch person', async ({ page }, info) => {
  const me = { user_id: 'u2', display_name: 'Admin A', role: 'admin', hotel_id: 'h', hotel_name: 'Demo Hotel A', language: 'en' }
  const user = { id: 'u1', display_name: 'Cleaner A1', role: 'staff', email: null, is_active: true, has_pin: true, locked: false }
  await page.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [
    { user_id: 'u2', display_name: 'Admin A', role: 'admin' }, { user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' },
    { user_id: 'u3', display_name: 'Maintenance A1', role: 'maintenance' }] }))
  await page.route('**/api/v1/auth/pick', (r) => r.fulfill({ json: me }))
  await page.route('**/api/v1/auth/logout', (r) => r.fulfill({ status: 204 }))
  await page.route('**/api/v1/admin/users', (r) => r.fulfill({ json: [user] }))

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
  await expect(page.getByLabel('Password')).toHaveCount(0)
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('pick.png'), fullPage: true })

  // Cleaners and maintenance are in lists: choosing a name goes straight in.
  for (const [list, name, user_id] of [['Cleaner', 'Cleaner A1', 'u1'], ['Maintenance', 'Maintenance A1', 'u3']]) {
    await expect(page.getByRole('button', { name })).toHaveCount(0)
    const picked = page.waitForRequest('**/api/v1/auth/pick', { timeout: 10_000 })
    await page.getByRole('combobox', { name: list }).selectOption({ label: name })
    expect((await picked).postDataJSON()).toEqual({ user_id })
    await page.getByRole('button', { name: 'Switch person' }).click()
  }

  await page.getByRole('button', { name: 'Admin A' }).click()
  await expect(page.getByRole('heading', { name: 'Hello, Admin A' })).toBeFocused()
  await expect(page.getByRole('button', { name: 'Switch to staff PIN login' })).toHaveCount(0)
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Users' }).click()
  await expect(page.getByText('Cleaner A1').first()).toBeVisible()
  await expect(page.getByText(/PIN/)).toHaveCount(0)
  await page.getByRole('button', { name: 'Switch person' }).click()
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
})

test('no login: open a guest page from the names screen and see who got the request', async ({ page }, info) => {
  const token = 'a'.repeat(32)
  const view = { room_number: '207', accepting: true, open: [] as object[], stayover: true, green_today: false, demo: true }
  await page.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [{ user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' }] }))
  await page.route('**/api/v1/guest/rooms', (r) => r.fulfill({ json: [{ number: '207', token }] }))
  await page.route('**/api/v1/guest/room', (r) => r.fulfill({ json: view }))
  await page.route('**/api/v1/guest/requests', (r) => r.fulfill({ status: 201, json: { ...view, open: [
    { item: 'towels', qty: 1, cleaner: 'Cleaner A1' }, { item: 'blanket', qty: 1, cleaner: null }] } }))

  await page.goto('/')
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
