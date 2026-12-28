# Recording: the right way for each project

`python3 scripts/detect.py PROJECT` proposes a way. Check it against the project.

| Project | Scene type | How |
|---|---|---|
| Web, SaaS, shop, dashboard | `web` | real browser (Playwright) |
| Mobile app | `clip` | emulator or test phone: `adb shell screenrecord`, `xcrun simctl io booted recordVideo`; a mobile website: `web` with `phone: true` |
| Desktop app | `clip` | `screen.py` (own hidden screen, Linux); on macOS or Windows the system's own recorder |
| API, backend | `terminal` or `web` | real `curl` calls, or the project's Swagger page |
| Command line, developer tool, library | `terminal` | real commands |
| AI, ML, agents | `web` or `terminal` | real input → processing → real output. If only a fake mode is free, use it and say so in the video |
| Automation | mixed | the trigger, the run, and the result where it arrives |

**Never fake it.** No drawn screens, no invented output. If something cannot run, leave it out and report it.

## Before recording

- Use the project's test system with fake data (`.test` or `example.com` addresses). Never production, never the copy the user works in.
- Logins come from the environment or memory. Never write them in a file or show them.
- Record the voice first: it sets the timing.

## `web`

Steps are in `scripts/scenes.mjs`: `s.line`, `s.click`, `s.type`, `s.hover`, `s.scroll`, `s.highlight`, `s.cut` (leave waiting out),
`s.as(who)` (a second person, off camera), `s.save` / `s.state` (pass a value to a later scene), `s.p` (the Playwright page).

If the project starts its own test system, put its command in `"web_command"`. It runs in the project folder and must run
`node "$VIDEO_RECORDER" "$VIDEO_CONFIG" $VIDEO_SCENES` while the system is up. With a Playwright `globalSetup`:

```ts
// presentation/project-video/scripts/record.config.ts
import { defineConfig } from '@playwright/test'
export default defineConfig({ testDir: '.', testMatch: 'record.pw.ts', globalSetup: '../../../tests/e2e/stack.ts', timeout: 0, workers: 1, reporter: 'line' })
// presentation/project-video/scripts/record.pw.ts
import { test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
test('record', () => {
  const e = process.env
  execFileSync('node', [e.VIDEO_RECORDER!, e.VIDEO_CONFIG!, ...e.VIDEO_SCENES!.split(' ')], { stdio: 'inherit' })
})
```

`"web_command": "npx playwright test -c presentation/project-video/scripts/record.config.ts"`

## `terminal`

`"commands": [{ "line": 0, "run": "real command", "show": "shorter text to type", "timeout": 120, "exit": 0 }]`.
The output is real; long waiting is cut; things that look like keys, passwords or real e-mail addresses are hidden.
Other options: `cwd` (from the video folder), `prompt`, `cols`. Colours are not kept.

## `clip`

Save as `recordings/SCENE.mp4` (or name it in `file`). Say when each line starts, in seconds of the recording:
`"marks": [0, 6.5, 14]`. Leave waiting out with `"cuts": [[8, 11.5]]`. `full: true` fills the frame.
Only a clip's picture is used, not its sound.
