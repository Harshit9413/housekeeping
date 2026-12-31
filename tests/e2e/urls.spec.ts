import { expect, test, type Page } from '@playwright/test'
import { PAGES, ROLE_PATH, slug } from '../../web/src/pages'
import { find, hotels, logIn, logOut, noSeriousAxe } from './helpers'

for (const [person, role] of [['Manager A', 'manager'], ['Supervisor A', 'supervisor'], ['Front Desk A', 'front-desk'], ['Admin A', 'admin']]) {
  test(`every page of ${person} has its own address`, async ({ page }) => {
    test.setTimeout(120_000)
    const refused: string[] = [] // no page asks the API for something that is missing, forbidden or broken
    await logIn(page, person)
    await expect(page.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()
    page.on('response', (r) => { if (r.url().includes('/api/') && r.status() >= 400) refused.push(`${r.status()} ${new URL(r.url()).pathname}`) })
    await expect(page).toHaveURL(new RegExp(`/${role}$`))
    const menu = page.getByRole('navigation', { name: role === 'admin' ? 'Setup parts' : 'Sections' }).getByRole('button')
    await expect(menu).toHaveCount(PAGES[role].length)
    const seen = new Set<string>()
    for (let i = 0; i < PAGES[role].length; i++) {
      await menu.nth(i).click()
      await expect(menu.nth(i)).toHaveAttribute('aria-pressed', 'true')
      seen.add(new URL(page.url()).pathname)
      expect((await page.reload())!.status()).toBe(200) // refresh, or a shared link, opens the same page
      await expect(menu.nth(i)).toHaveAttribute('aria-pressed', 'true')
    }
    expect(seen.size).toBe(PAGES[role].length)
    await menu.nth(0).click()
    await menu.nth(1).click()
    await page.goBack()
    await expect(menu.nth(0)).toHaveAttribute('aria-pressed', 'true')
    expect(refused).toEqual([])
    // Another role's address says so and loads nothing of it; an unknown address is not found.
    const other = role === 'admin' ? '/manager/rooms' : '/admin/users'
    await page.goto(other)
    await expect(page.getByRole('heading', { name: 'You cannot open this page' })).toBeVisible()
    await expect(page).toHaveURL(new RegExp(`${other}$`))
    await expect(menu).toHaveCount(0)
    expect((await page.request.get('/api/v1/admin/users')).status()).toBe(role === 'admin' ? 200 : 403) // the server decides, not the page
    await noSeriousAxe(page)
    await page.getByRole('button', { name: 'Go to my start page' }).click()
    await expect(page).toHaveURL(new RegExp(`/${role}$`))
    await expect(menu).toHaveCount(PAGES[role].length)
    expect((await page.request.get(`/${role}/nothing-here`)).status()).toBe(404)
  })
}

const loginForm = (page: Page) => page.getByRole('heading', { name: 'Log in' })
const typeLogin = async (page: Page, person: string) => {
  await page.getByLabel('Email').fill(find(person).login)
  await page.getByLabel('Password').fill(find(person).secret)
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}

test('logged out: every staff page goes to /login and shows nothing of itself', async ({ page }) => {
  test.setTimeout(180_000)
  expect(Object.values(ROLE_PATH).sort()).toEqual(Object.keys(PAGES).sort())
  for (const path of Object.entries(PAGES).flatMap(([role, keys]) => [`/${role}`, ...keys.map((k) => `/${role}/${slug(k)}`)])) {
    expect((await page.goto(path))!.status(), path).toBe(200)
    await expect(page, path).toHaveURL(`/login?next=${encodeURIComponent(path)}`)
    await expect(loginForm(page), path).toBeFocused()
    await expect(page.getByRole('navigation'), path).toHaveCount(0)
  }
  await page.goto('/signup')
  await expect(page.getByRole('heading', { name: 'Sign up' })).toBeFocused()
  await page.getByRole('button', { name: 'Back to log in' }).click()
  await expect(loginForm(page)).toBeFocused()
  for (const path of ['/nothing-here', '/admin/nothing-here', '/admin/users/1']) expect((await page.request.get(path)).status(), path).toBe(404)
})

test('after the login you get the page you asked for, but only one of your own', async ({ page }) => {
  test.setTimeout(120_000)
  await page.goto('/manager/linen')
  await expect(loginForm(page)).toBeFocused()
  await typeLogin(page, 'Manager A')
  await expect(page).toHaveURL('/manager/linen')
  await expect(page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'Linen' })).toHaveAttribute('aria-pressed', 'true')
  for (const next of ['//example.com', 'https://example.com/manager', '/hotel', '/admin/users', '/manager/nothing-here', '/manager/../hotel']) {
    await page.goto(`/login?next=${encodeURIComponent(next)}`)
    await typeLogin(page, 'Manager A')
    await expect(page, next).toHaveURL('/manager')
  }
  await page.goto('/signup')
  await expect(page).toHaveURL('/manager')
})

test('the main address is the staff login; the hotel website stays on /hotel', async ({ page }) => {
  await page.goto('/')
  await expect(loginForm(page)).toBeFocused()
  await typeLogin(page, 'Admin A')
  await expect(page).toHaveURL('/admin')
  await page.goto('/login') // logged in as Admin, log in as someone else: that person's page opens
  await expect(loginForm(page)).toBeFocused()
  await typeLogin(page, 'Front Desk A')
  await expect(page).toHaveURL('/front-desk')
  await expect(page.getByRole('heading', { name: 'Hello, Front Desk A' })).toBeVisible()
  await page.goto('/hotel') // a guest page, logged in or not
  await expect(page.getByRole('form', { name: 'Find a room' })).toBeVisible()
  await expect(page).toHaveURL(/\/hotel\/?$/)
  await page.goto('/front-desk')
  await logOut(page)
  await expect(page).toHaveURL('/login')
  await page.goto(`/?hotel=${hotels['Demo Hotel A']}`) // an old staff phone link
  await expect(page.getByRole('heading', { name: 'Who are you?' })).toBeFocused()
})

for (const [person, role] of [['Front Desk A', 'front-desk'], ['Manager A', 'manager'], ['Supervisor A', 'supervisor'], ['Admin A', 'admin'], ['Cleaner A1', 'cleaner'], ['Maintenance A1', 'maintenance']]) {
  test(`logged in as ${person}: / opens the start page, /login the login`, async ({ page, context }) => {
    test.setTimeout(90_000)
    const hello = (p: Page) => p.getByRole('heading', { name: `Hello, ${person}` })
    // The names screen (as on the demo hotel): it must not be seen, not even for a moment.
    await context.addInitScript(() => {
      new MutationObserver(() => { if (/Who are you\?|Log in to|Password/.test(document.body?.innerText ?? '')) (window as unknown as { sawLogin: boolean }).sawLogin = true })
        .observe(document, { childList: true, subtree: true })
    })
    await logIn(page, person)
    await expect(hello(page)).toBeVisible()
    await context.route('**/api/v1/auth/people', (r) => r.fulfill({ json: [{ user_id: 'u1', display_name: 'Cleaner A1', role: 'staff' }] }))
    const tab = await context.newPage() // a new tab of the same browser: the browser's newest login
    for (const p of [page, tab]) {
      await p.goto('/')
      await expect(hello(p)).toBeVisible()
      await expect(p).toHaveURL(`/${role}`)
      expect(await p.evaluate(() => (window as unknown as { sawLogin?: boolean }).sawLogin ?? false)).toBe(false)
    }
    await context.unroute('**/api/v1/auth/people')
    for (const p of [page, tab]) {
      await p.goto('/login')
      await expect(loginForm(p)).toBeVisible()
      await expect(p).toHaveURL('/login')
      await expect(p.locator('[data-role]')).toHaveCount(0) // nothing of the role's screen
      await p.goto(`/${role}`) // still logged in
      await expect(hello(p)).toBeVisible()
    }
    await logOut(page)
    for (const p of [page, tab]) for (const path of ['/', '/login']) {
      await p.goto(path)
      await expect(loginForm(p)).toBeVisible()
      await expect(p.locator('[data-role]')).toHaveCount(0)
    }
  })
}

test('another role\'s page offers the right login; each tab then keeps its own page', async ({ page, context }) => {
  test.setTimeout(90_000)
  await logIn(page, 'Front Desk A')
  await expect(page).toHaveURL('/front-desk')
  const admin = await context.newPage()
  await admin.goto('/admin/rooms')
  await expect(admin.getByRole('heading', { name: 'You cannot open this page' })).toBeVisible()
  await admin.getByRole('button', { name: 'Log in as someone else' }).click()
  await expect(loginForm(admin)).toBeFocused()
  await typeLogin(admin, 'Admin A')
  await expect(admin).toHaveURL('/admin/rooms')
  await expect(admin.getByRole('heading', { name: 'Hello, Admin A' })).toBeVisible()
  for (const [tab, path, person] of [[page, '/front-desk', 'Front Desk A'], [admin, '/admin/rooms', 'Admin A']] as const) {
    await tab.reload()
    await expect(tab.getByRole('heading', { name: `Hello, ${person}` })).toBeVisible()
    await expect(tab).toHaveURL(path)
  }
})

test('a login that ends while a page is open leaves the page, and the next login comes back to it', async ({ page, browser }, info) => {
  test.setTimeout(120_000)
  const elsewhere = await (await browser.newContext({ baseURL: info.project.use.baseURL })).newPage()
  await logIn(page, 'Supervisor A')
  await expect(page).toHaveURL('/supervisor')
  await page.goto('/supervisor/linen')
  await expect(page.getByRole('heading', { name: 'Hello, Supervisor A' })).toBeVisible()
  // No signal is not a log out.
  await page.route('**/api/v1/**', (r) => r.abort())
  await expect(page.getByRole('alert').first()).toBeVisible({ timeout: 15_000 })
  await expect(page).toHaveURL('/supervisor/linen')
  await page.unroute('**/api/v1/**')
  await logIn(elsewhere, 'Supervisor A')
  await expect(elsewhere.getByRole('heading', { name: 'Hello, Supervisor A' })).toBeVisible()
  await logOut(elsewhere) // ends every login of this person
  await expect(page).toHaveURL(`/login?next=${encodeURIComponent('/supervisor/linen')}`, { timeout: 20_000 })
  await expect(loginForm(page)).toBeFocused()
  await typeLogin(page, 'Supervisor A')
  await expect(page).toHaveURL('/supervisor/linen')
  await elsewhere.context().close()
})
