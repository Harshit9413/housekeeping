// D-029: runs after `next build`. Writes out/sw.js: the list of built files to keep for offline use,
// and a version made from their content, so every new build is a new sw.js and phones show "New version — Reload".
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'

const hash = createHash('sha256')
// The guest website's photos stay out: staff phones never need them offline.
const files = []
for (const f of readdirSync('out', { recursive: true }).sort()) {
  if (f === 'sw.js' || /^hotel\/.*\.jpg$/.test(f) || !statSync(`out/${f}`).isFile()) continue
  hash.update(f).update(readFileSync(`out/${f}`))
  files.push('/' + f.replace(/(^|\/)index\.html$/, '$1')) // out/index.html is served at /
}
const head = `const VERSION = '${hash.digest('hex').slice(0, 16)}'\nconst FILES = ${JSON.stringify(files)}\n`
writeFileSync('out/sw.js', head + readFileSync('sw.js', 'utf8'))
console.log(`sw.js: ${files.length} files`)
