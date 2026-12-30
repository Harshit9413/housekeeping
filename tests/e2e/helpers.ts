import { expect, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import type { Login } from './stack'

// Shared by every browser test (moved here from seed.spec.ts for P3-T13: a spec file may not import another spec file).
export const logins: Login[] = JSON.parse(process.env.HK_E2E_LOGINS ?? '[]')
export const hotels: Record<string, string> = JSON.parse(process.env.HK_E2E_HOTELS ?? '{}')
export const find = (person: string) => logins.find((l) => l.person === person)!
// No logins means every test below would test nothing: fail loudly instead (run through `make e2e`, not by hand).
if (logins.length !== 14 || Object.keys(hotels).length !== 1) throw new Error('no seed logins: run `make e2e` (tests/e2e/stack.ts)')

// axe on every screen: serious or critical fails the test (TEST_PLAN, testing-playwright rule 5).
// The tags switch on the WCAG 2.2 AA rule (target-size), which axe leaves off by default.
const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice']
export async function noSeriousAxe(page: Page) {
  // Let colour fades end first: halfway through one, a button's colours are briefly too faint (a false contrast fail).
  // Endless ones (the loading shimmer) never end, so they are skipped.
  // At most 2 s (the longest fade is 0.6 s): a phone run once hung here for minutes on an animation that never ended.
  // Then name what is still moving, so the next time shows the cause; axe still runs and still fails on a real problem.
  const stuck = await page.evaluate(() => {
    const finite = document.getAnimations().filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
    const done = Promise.all(finite.map((a) => a.finished.catch(() => {})))
    return Promise.race([done, new Promise((r) => setTimeout(r, 2000))]).then(() =>
      finite.filter((a) => a.playState === 'running' || a.playState === 'paused')
        .map((a) => `${(a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty} ${a.playState} on ${((a.effect as KeyframeEffect).target as Element)?.outerHTML.slice(0, 120)}`))
  })
  if (stuck.length) console.warn('animations still running before axe:', stuck)
  const { violations } = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze()
  expect(violations.filter((v) => v.impact === 'serious' || v.impact === 'critical').map((v) => [v.id, ...v.nodes.map((n) => n.target.join(' '))])).toEqual([]) // which elements; never their html (it could hold a PIN)
}

/** Manager and supervisor: open one section of the page from the menu. */
export const openSection = (page: Page, name: string) =>
  page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name }).click()

export async function logIn(page: Page, person: string) {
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
    await page.goto('/login')
    await expect(page.getByRole('heading', { name: 'Log in' })).toBeFocused()
    await noSeriousAxe(page)
    await page.getByLabel('Email').fill(login)
    await page.getByLabel('Password').fill(secret)
  }
  await page.getByRole('button', { name: 'Log in', exact: true }).click()
}


/** Management logs out inside Profile; cleaners and maintenance at the top of their page. */
export async function logOut(page: Page) {
  const profile = page.getByRole('button', { name: 'Profile', exact: true })
  const out = page.getByRole('button', { name: 'Log out' })
  await expect(profile.or(out).first()).toBeVisible() // count() does not wait for the page after a log in
  if (await profile.count()) await profile.click()
  await out.click() // exactly one, or this fails
  await expect(page.getByRole('heading', { name: /Who are you\?|Log in/ })).toBeFocused()
  await page.evaluate(() => localStorage.clear()) // the next person is on another device
}
