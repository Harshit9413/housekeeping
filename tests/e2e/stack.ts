import { execFileSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { rmSync } from 'node:fs'
import { OUTPUT_DIR, PORT, STACK } from '../../playwright.config'

// D-017: own database per run, real seed, logins kept in memory only (never printed, never saved).
const compose = ['compose', '-p', STACK, '-f', 'docker-compose.yml', '-f', 'tests/e2e/compose.e2e.yml']

export type Login = { hotel: string; person: string; login: string; secret: string }

function docker(args: string[], env: NodeJS.ProcessEnv): string {
  try {
    return execFileSync('docker', [...compose, ...args], { env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
  } catch (e) {
    // Show only stderr: stdout of the seed holds the fake logins.
    throw new Error(`docker ${args.join(' ')} failed:\n${(e as { stderr?: string }).stderr ?? ''}`)
  }
}

// Wait on state, not on time: until the web server answers and passes /api to a working API.
async function ready() {
  const until = Date.now() + 120_000
  while (Date.now() < until) {
    const ok = await fetch(`http://localhost:${PORT}/api/v1/health`).then((r) => r.ok, () => false)
    if (ok) return
    await new Promise((r) => setTimeout(r, 500)) // poll gap only, not a test wait
  }
  throw new Error('web or API did not start within 2 minutes')
}

export default async function setup() {
  const env = {
    ...process.env,
    POSTGRES_USER: 'hk_admin',
    POSTGRES_DB: 'housekeeping',
    POSTGRES_PASSWORD: randomBytes(18).toString('hex'),
    HK_APP_PASSWORD: randomBytes(18).toString('hex'),
    SESSION_SECRET: randomBytes(32).toString('hex'),
    HK_E2E_PORT: String(PORT),
    HK_SMTP_HOST: '', HK_SMTP_PORT: '', HK_SMTP_USER: '', HK_SMTP_PASSWORD: '', HK_SMTP_FROM: '', // never the real mail server of .env
    HK_NO_LOGIN: '', // the tests log in, even when .env turns logins off
  }
  const down = () => docker(['down', '-v', '--remove-orphans'], env)
  down() // a run that crashed earlier may have left its stack
  try {
    docker(['up', '-d', '--build', '--wait', 'web', 'worker'], env) // db, migrate, api, web + the worker that runs the agents (P3-T13)
    await ready()
    const out = docker(['run', '--rm', 'migrate', 'python', '-m', 'db.seed'], env)
    const logins: Login[] = out
      .split('\n')
      .filter((l) => l.startsWith('  Demo Hotel'))
      .map((l) => {
        const [hotel, person, login, secret] = l.trim().split(' | ').map((s) => s.trim())
        return { hotel, person, login, secret }
      })
    const hotels = Object.fromEntries([...out.matchAll(/^(Demo Hotel \w): http:\/\/localhost:5173\/\?hotel=([0-9a-f-]{36})$/gm)].map((m) => [m[1], m[2]]))
    if (logins.length !== 14 || Object.keys(hotels).length !== 1) throw new Error(`seed output not understood (${logins.length} logins)`)
    // Workers inherit process.env set here (Playwright global setup). Memory only.
    process.env.HK_E2E_LOGINS = JSON.stringify(logins)
    process.env.HK_E2E_HOTELS = JSON.stringify(hotels)
  } catch (e) {
    down()
    throw e
  }
  // global teardown: delete the throwaway stack, its data and the run files (they may hold a typed login)
  return () => { down(); rmSync(OUTPUT_DIR, { recursive: true, force: true }) }
}
