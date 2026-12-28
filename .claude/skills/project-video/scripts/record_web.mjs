// Records "web" scenes in a real browser: smooth visible mouse, real clicks, waits removed.
//   node record_web.mjs CONFIG SCENE...      (run it from the project folder; it uses the project's own Playwright)
// The steps come from scripts/scenes.mjs of the video folder; see templates/scenes.mjs.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [config, ...names] = process.argv.slice(2);
if (!config || !names.length) { console.error('usage: node record_web.mjs CONFIG SCENE...'); process.exit(2); }
const root = path.resolve(path.dirname(config), '..');
const cfg = JSON.parse(fs.readFileSync(config, 'utf8'));
const FPS = cfg.fps ?? 30, ACCENT = cfg.style?.accent ?? '#D9A441';
const dirs = { rec: path.join(root, 'recordings'), logs: path.join(root, 'logs') };
for (const d of Object.values(dirs)) fs.mkdirSync(d, { recursive: true });
const durs = JSON.parse(fs.readFileSync(path.join(root, 'audio', `timings-${cfg.name}.json`), 'utf8'));
const { base, login, scenes } = await import(pathToFileURL(path.join(root, 'scripts', 'scenes.mjs')));

function playwright() {
  for (const from of [process.cwd(), path.join(process.cwd(), 'web'), path.join(process.cwd(), 'frontend'), root]) {
    for (const m of ['@playwright/test', 'playwright', 'playwright-core']) {
      try { return createRequire(path.join(from, 'x.js'))(m); } catch {}
    }
  }
  console.error('ERROR: Playwright not found. Run from the project folder, or: npm i -D playwright && npx playwright install chromium');
  process.exit(1);
}
const { chromium } = playwright();
const sleep = ms => new Promise(r => setTimeout(r, ms));

// Values that one scene passes to a later one (names, numbers). Never put logins here.
const stateFile = path.join(dirs.logs, 'state.json');
const state = fs.existsSync(stateFile) ? JSON.parse(fs.readFileSync(stateFile, 'utf8')) : {};
const save = o => fs.writeFileSync(stateFile, JSON.stringify(Object.assign(state, o)));

// Private things that must not be filmed. Keep in step with SECRET in common.py.
const SECRET = /sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[\w-]{30,}|eyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+|-----BEGIN [A-Z ]*PRIVATE KEY-----|[\w.+-]+@(?!(?:[\w-]+\.)*(?:example\.(?:com|org|net)|example|test|invalid|localhost)\b)[\w-]+(?:\.[\w-]+)+/;

// Runs inside the page: a mouse pointer (or finger) that stays above dialogs.
const cursor = ([phone, accent]) => {
  if (window.top !== window) return;
  let el;
  const up = () => { try { if (el.matches(':popover-open')) el.hidePopover(); el.showPopover(); } catch {} };
  const make = () => {
    el = document.createElement('div');
    el.setAttribute('aria-hidden', 'true');
    el.popover = 'manual';
    Object.assign(el.style, { position: 'fixed', inset: 'auto', left: '0', top: '0', margin: '0', padding: '0', border: '0',
      width: '0', height: '0', background: 'transparent', overflow: 'visible', pointerEvents: 'none', zIndex: '2147483647' });
    if (phone) {
      const d = document.createElement('div');
      Object.assign(d.style, { position: 'absolute', left: '-15px', top: '-15px', width: '30px', height: '30px', borderRadius: '50%',
        background: accent + '73', border: '2px solid ' + accent, boxSizing: 'border-box' });
      el.append(d);
    } else {
      const n = 'http://www.w3.org/2000/svg', v = document.createElementNS(n, 'svg'), a = document.createElementNS(n, 'path');
      v.setAttribute('viewBox', '-1 -1 16 24'); v.setAttribute('width', '24'); v.setAttribute('height', '36');
      a.setAttribute('d', 'M0 0V17L4.2 13.2 7 20 10 18.8 7.2 12.2H13Z');
      a.setAttribute('fill', '#111'); a.setAttribute('stroke', '#fff'); a.setAttribute('stroke-width', '1.3');
      Object.assign(v.style, { position: 'absolute', left: '-1px', top: '-1px' });
      v.append(a); el.append(v);
    }
    document.documentElement.append(el);
    up();
  };
  addEventListener('mousemove', e => { if (!el) make(); el.style.transform = `translate(${e.clientX}px,${e.clientY}px)`; }, true);
  addEventListener('mousedown', () => {
    if (!el) return;
    const r = document.createElement('div');
    Object.assign(r.style, { position: 'absolute', left: '-26px', top: '-26px', width: '52px', height: '52px', borderRadius: '50%',
      border: '4px solid ' + accent, boxSizing: 'border-box' });
    el.append(r);
    r.animate([{ transform: 'scale(.2)', opacity: 1 }, { transform: 'scale(1.2)', opacity: 0 }], 500).onfinish = () => r.remove();
  }, true);
  addEventListener('mouseup', () => { if (el) for (const t of [60, 300]) setTimeout(up, t); }, true);
};

async function record(name) {
  const opt = scenes[name];
  if (!opt) throw new Error(`scripts/scenes.mjs has no scene "${name}"`);
  const lines = durs[name];
  if (!lines) throw new Error('no voice yet: run the voice stage first');
  const [w, h, z] = opt.viewport ?? (opt.phone ? [412, 892, 2.5] : [1440, 810, 4 / 3]);
  const browser = await chromium.launch({ args: [`--force-device-scale-factor=${z}`, '--hide-scrollbars'] });
  let p;
  try {
    const view = { viewport: { width: w, height: h }, deviceScaleFactor: z };
    // The login is done off camera; its session lives only in memory.
    const session = async who => {
      if (!login) throw new Error('scripts/scenes.mjs has no login()');
      const c = await browser.newContext(view), q = await c.newPage();
      await login(q, who);
      const s = await c.storageState();
      await c.close();
      return s;
    };
    const open = async who => browser.newContext({ ...view, storageState: who ? await session(who) : undefined });
    const as = async who => { const q = await (await open(who)).newPage(); q.setDefaultTimeout(25000); await q.goto(base + '/'); return q; };
    const c = await open(typeof opt.who === 'function' ? opt.who(state) : opt.who);
    await c.addInitScript(cursor, [!!opt.phone, ACCENT]);
    p = await c.newPage(); p.setDefaultTimeout(25000);
    let mx = w * 0.6, my = h * 0.55, t0, cdp;
    const frames = [], cuts = [], marks = [];
    const real = () => Date.now() / 1000;
    const now = () => real() - cuts.reduce((a, [x, y]) => a + y - x, 0) - t0;
    const s = {
      p, as, state, save, wait: sleep,
      async move(x, y, ms = 420) {
        const [a, b] = [mx, my], n = Math.max(2, Math.round(ms / 16));
        for (let i = 1; i <= n; i++) {
          const e = i / n, k = e * e * (3 - 2 * e);
          await p.mouse.move(a + (x - a) * k, b + (y - b) * k); await sleep(9);
        }
        mx = x; my = y;
      },
      async view(l) {
        const b = await l.boundingBox();
        if (b && b.y > 90 && b.y + b.height < h - 60) return;
        await l.evaluate(e => (e.offsetParent ? e : e.parentElement).scrollIntoView({ behavior: 'smooth', block: 'center' }));
        await sleep(650);
      },
      async hover(l, fx = 0.5, fy = 0.5) {
        await l.waitFor(); await s.view(l);
        const b = await l.boundingBox();
        await s.move(b.x + b.width * fx, Math.min(h - 20, Math.max(20, b.y + b.height * fy)));
      },
      async click(l) { await s.hover(l); await sleep(160); await l.click({ delay: 70, timeout: 9000 }); },
      async type(l, text) { await s.click(l); await l.pressSequentially(text, { delay: 38 }); },
      async scroll(px, ms) {
        const n = Math.round(ms / 30);
        for (let i = 0; i < n; i++) { await p.mouse.wheel(0, px / n); await sleep(24); }
      },
      // Draws a frame around a real element for a moment.
      async highlight(l, ms = 1600) {
        await l.waitFor(); await s.view(l);
        await l.evaluate((e, [ms, c]) => {
          e.animate([{ outline: `4px solid ${c}00`, outlineOffset: '10px' }, { outline: `4px solid ${c}`, outlineOffset: '4px', offset: .15 },
            { outline: `4px solid ${c}`, outlineOffset: '4px', offset: .85 }, { outline: `4px solid ${c}00`, outlineOffset: '4px' }], ms);
        }, [ms, ACCENT]);
        await sleep(ms);
      },
      // Called by itself at the first line; call it earlier only to film something before the voice starts.
      async start() {
        if (t0) return;
        await p.mouse.move(mx, my); await sleep(250);
        cdp = await c.newCDPSession(p);
        cdp.on('Page.screencastFrame', f => {
          frames.push([f.metadata.timestamp, Buffer.from(f.data, 'base64')]);
          cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
        });
        t0 = real();
        await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: 4000, maxHeight: 4000, everyNthFrame: 2 });
        await sleep(500);
      },
      // Whatever happens inside is not in the video: for loading and other waiting.
      async cut(f) { const a = real(); const r = await f(); cuts.push([a, real()]); return r; },
      async line(i, f) {
        await s.start();
        if (i !== marks.length) throw new Error(`lines must be in order: expected ${marks.length}, got ${i}`);
        if (!lines[i]) throw new Error(`the settings file has no line ${i} for "${name}"`);
        const t = now(); marks.push(t);
        if (f) await f();
        const seen = (await p.evaluate(() => document.body.innerText + ' ' + [...document.querySelectorAll('input:not([type=password]),textarea')].map(e => e.value).join(' ')).catch(() => '')).match(SECRET);
        if (seen) throw new Error(`private data on screen at line ${i} (starts with "${seen[0].slice(0, 4)}..."). Use fake data (example.com)`);
        const left = t + lines[i].dur + 0.35 - now();
        if (left > 0) await sleep(left * 1000);
      },
    };
    await p.goto(base + (opt.path ?? '/'));
    await opt.run(s);
    if (marks.length !== lines.length) throw new Error(`the scene used ${marks.length} lines, the settings file has ${lines.length}`);
    await sleep(500);
    const len = now();
    await cdp.send('Page.stopScreencast');
    if (!frames.length) throw new Error('the browser sent no pictures');
    const map = ts => ts - t0 - cuts.reduce((a, [x, y]) => a + Math.max(0, Math.min(ts, y) - x), 0);
    const tmp = path.join(dirs.rec, `${name}.part.mp4`), out = path.join(dirs.rec, `${name}.mp4`);
    const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', tmp], { stdio: ['pipe', 'inherit', 'inherit'] });
    const closed = new Promise((r, no) => { ff.on('close', r); ff.on('error', no); });
    let j = 0;
    for (let k = 0; k < len * FPS; k++) {
      while (j + 1 < frames.length && map(frames[j + 1][0]) <= k / FPS) j++;
      if (!ff.stdin.write(frames[j][1])) await new Promise(r => ff.stdin.once('drain', r));
    }
    ff.stdin.end();
    if (await closed) throw new Error('ffmpeg failed');
    if (fs.existsSync(out)) { // source recordings are never deleted
      const old = path.join(dirs.rec, 'old'), stamp = new Date().toISOString().replace(/\D/g, '').slice(0, 14);
      fs.mkdirSync(old, { recursive: true });
      for (const e of ['.mp4', '.json']) if (fs.existsSync(path.join(dirs.rec, name + e))) fs.renameSync(path.join(dirs.rec, name + e), path.join(old, `${name}-${stamp}${e}`));
    }
    fs.renameSync(tmp, out);
    fs.writeFileSync(path.join(dirs.rec, `${name}.json`), JSON.stringify({ marks, len, frames: frames.length }));
    console.log(`record: ${name} ${len.toFixed(1)}s (web, ${frames.length} pictures)`);
  } catch (e) {
    await p?.screenshot({ path: path.join(dirs.logs, `err-${name}.png`) }).catch(() => {});
    throw e;
  } finally {
    await browser.close();
  }
}

for (const n of names) {
  try { await record(n); } catch (e) {
    console.error(`ERROR: ${n}: ${String(e.message).split('\n').slice(0, 5).join(' | ').slice(0, 500)}`);
    process.exit(1); // later scenes may need this one; finished scenes are kept
  }
}
