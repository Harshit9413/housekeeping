import { test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
test('record', () => {
  const e = process.env
  execFileSync('node', [e.VIDEO_RECORDER!, e.VIDEO_CONFIG!, ...e.VIDEO_SCENES!.split(' ')], { stdio: 'inherit' })
})
