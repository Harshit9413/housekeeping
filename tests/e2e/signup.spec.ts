import { expect, test } from '@playwright/test'
import { logIn, logOut, noSeriousAxe, openSection } from './helpers'

test('management signs up, the admin approves, then they log in and change their password', async ({ page }, info) => {
  test.setTimeout(120_000)
  const name = `Newcomer ${info.project.name}`
  const email = `newcomer-${info.project.name}@example.test`
  const enter = async (password: string) => {
    await page.getByLabel('Email').fill(email)
    await page.getByLabel('Password').fill(password)
    await page.getByRole('button', { name: 'Log in', exact: true }).click()
  }

  await page.goto('/login')
  await page.getByRole('button', { name: 'New here? Sign up' }).click()
  await expect(page.getByRole('heading', { name: 'Sign up' })).toBeFocused()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('signup.png'), fullPage: true })
  await page.getByLabel('Your name').fill(name)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill('1234567890')
  await page.getByRole('button', { name: 'Sign up', exact: true }).click()
  await expect(page.getByRole('alert').filter({ hasText: 'Please choose a stronger one' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Request sent' })).toHaveCount(0)
  await noSeriousAxe(page)
  await page.getByLabel('Password').fill('first-password')
  await page.getByRole('button', { name: 'Sign up', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Request sent' })).toBeFocused()
  await page.getByRole('button', { name: 'Back to log in' }).click()
  await enter('first-password')
  await expect(page.getByRole('alert').filter({ hasText: 'Wrong email or password' })).toBeVisible() // not approved yet

  await logIn(page, 'Admin A')
  await page.getByRole('navigation', { name: 'Setup parts' }).getByRole('button', { name: 'Users' }).click()
  await page.getByRole('button', { name: /^Unapproved [1-9]/ }).click()
  await expect(page.getByLabel(`Role of ${name}`).locator('option', { hasText: 'Admin' })).toHaveCount(0) // one admin per hotel
  await page.getByLabel(`Role of ${name}`).selectOption('front_desk')
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('approve.png'), fullPage: true })
  await page.getByRole('button', { name: `Approve ${name}` }).click()
  await expect(page.getByRole('status').filter({ hasText: `${name} approved. They can log in now.` })).toBeVisible()
  await expect(page.getByRole('button', { name: `Approve ${name}` })).toHaveCount(0)
  await logOut(page)

  await enter('first-password')
  await expect(page.getByRole('heading', { name: `Hello, ${name}` })).toBeVisible()
  await expect(page.getByText('Change my password')).toHaveCount(0) // only on the Profile page
  await openSection(page, 'Profile')
  await page.getByLabel('Current password').fill('first-password')
  await page.getByLabel('New password').fill('first-password')
  await page.getByRole('button', { name: 'Change password', exact: true }).click()
  await expect(page.getByText('Choose a password that is different from your current one.')).toBeVisible()
  await page.getByLabel('New password').fill('second-password')
  await page.getByRole('button', { name: 'Change password', exact: true }).click()
  await expect(page.getByText('Password changed.')).toBeVisible()
  await noSeriousAxe(page)
  await page.screenshot({ path: info.outputPath('profile.png'), fullPage: true })
  await logOut(page)
  await enter('second-password')
  await expect(page.getByRole('heading', { name: `Hello, ${name}` })).toBeVisible()
})
