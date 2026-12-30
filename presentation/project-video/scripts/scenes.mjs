// The throwaway test stack of tests/e2e/stack.ts; never the running demo on 5173.
export const base = `http://localhost:${process.env.HK_E2E_PORT ?? 5174}`;

// Off camera. Logins come from the test stack's seed (HK_E2E_LOGINS, memory only); never written or shown.
export async function login(page, who) {
  const l = JSON.parse(process.env.HK_E2E_LOGINS ?? '[]').find((x) => x.person === who);
  if (!l) throw new Error(`no test login for ${who}: record through the web_command`);
  if (l.login.startsWith('PIN')) {
    const hotel = JSON.parse(process.env.HK_E2E_HOTELS ?? '{}')['Demo Hotel A'];
    await page.goto(`${base}/?hotel=${hotel}`);
    await page.getByRole('button', { name: who, exact: true }).click();
    for (const d of l.secret) await page.getByRole('button', { name: d, exact: true }).click();
  } else {
    await page.goto(base + '/');
    await page.getByLabel('Email').fill(l.login);
    await page.getByLabel('Password').fill(l.secret);
  }
  await page.getByRole('button', { name: 'Log in', exact: true }).click();
  await page.getByRole('heading', { name: /^Hello, / }).waitFor({ timeout: 20000 });
}

const section = (s, name) => s.click(s.p.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name }));
const room = (s, n) => s.p.getByRole('listitem').filter({ has: s.p.getByText(`Room ${n}`, { exact: true }) });
// Screens refresh every 10 s: wait off camera until the text is there.
const until = (s, l, text) => s.cut(() => l.filter({ hasText: text }).waitFor({ timeout: 40000 }));

async function website(s) {
  const form = s.p.getByRole('form', { name: 'Find a room' });
  await s.line(0, async () => { await s.hover(s.p.getByRole('heading', { level: 1 })); });
  await s.line(1, async () => {
    for (const [label, day] of [['Check-in date', '2030-05-01'], ['Check-out date', '2030-05-03']]) {
      await s.hover(form.getByLabel(label));
      await form.getByLabel(label).fill(day);
    }
    await s.click(form.getByRole('button', { name: 'Search', exact: true }));
  });
  await s.line(2, async () => { await s.highlight(s.p.getByRole('dialog').getByLabel('Check-in date')); });
}

export const scenes = {
  website: { path: '/hotel/', run: website },
  'px-website': { path: '/hotel/', run: website },

  'px-manager': {
    who: 'Manager A',
    async run(s) {
      await s.line(0, async () => { await s.highlight(s.p.locator('[data-stage]').first().locator('xpath=..')); });
      const card = room(s, '101');
      await s.line(1, async () => {
        await section(s, 'All rooms');
        await s.hover(card);
      });
      await s.line(2, async () => { await s.click(card.getByRole('button', { name: 'Guest checked out, room 101' })); });
      await s.line(3, async () => {
        await until(s, card, /Given to a cleaner · Cleaner A\d+/);
        s.save({ cleaner: (await card.textContent()).match(/Cleaner A\d+/)[0] });
        await s.highlight(card, 2400);
      });
    },
  },

  'px-frontdesk': {
    who: 'Front Desk A',
    async run(s) {
      const card = room(s, '101');
      await s.line(0, async () => {
        await until(s, card, /Ready in about \d+ minutes/);
        await s.highlight(card, 2400);
      });
      await s.line(1, async () => { await s.hover(card.getByText('Given to a cleaner').first()); });
      await s.line(2, async () => {
        const reason = s.p.getByLabel('Reason for a rush');
        await s.hover(reason);
        await reason.selectOption({ label: 'Early arrival' });
        await s.click(card.getByRole('button', { name: 'Rush this room (101)' }));
      });
      await s.line(3, async () => {
        await until(s, card, 'Rushed');
        await s.highlight(card.getByText('Rushed').first());
      });
    },
  },

  'px-cleaner': {
    who: (st) => st.cleaner,
    phone: true,
    async run(s) {
      const card = s.p.getByRole('button', { name: /^Room 101\b/ });
      await card.waitFor({ timeout: 40000 }); // before the first line: not filmed yet, so no cut
      await s.line(0, async () => { await s.highlight(card, 2400); });
      await s.line(1, async () => {
        await s.click(card);
        await s.hover(s.p.getByLabel('Change the bed'));
        await s.wait(700);
        const start = s.p.getByRole('button', { name: 'Start' });
        await s.hover(start);
        // ponytail: a normal click on Start timed out once while recording; print why, then press it directly
        await start.click({ delay: 70, timeout: 4000 }).catch(async (e) => {
          console.error('Start click:', String(e.message).split('\n').slice(0, 14).join(' | '));
          await start.dispatchEvent('click');
        });
        await s.p.getByRole('button', { name: 'Finish' }).waitFor();
      });
      await s.line(2, async () => {
        for (const item of ['Change the bed', 'Clean the bathroom']) await s.click(s.p.getByLabel(item));
        await s.click(s.p.getByRole('button', { name: 'Finish' }));
        await s.highlight(s.p.getByRole('alert').filter({ hasText: 'Tick every Must do item' }));
      });
      await s.line(3, async () => {
        for (const item of ['New towels', 'Clean the floor', 'Empty the bin', 'Minibar and supplies restocked']) await s.click(s.p.getByLabel(item));
        await s.click(s.p.getByRole('button', { name: 'Finish' }));
        await s.p.getByRole('status').filter({ hasText: 'Room 101 sent for inspection' }).waitFor();
      });
    },
  },

  'px-supervisor': {
    who: 'Supervisor A',
    async run(s) {
      const pass = s.p.getByRole('button', { name: 'Pass room 101' });
      await s.line(0, async () => {
        await section(s, 'Rooms to inspect');
        await s.cut(() => pass.waitFor({ timeout: 40000 }));
        await s.hover(pass);
      });
      await s.line(1, async () => {
        await s.hover(s.p.getByRole('button', { name: 'Fail room 101' }));
        await s.wait(900);
        await s.click(pass);
        await s.p.getByRole('status').filter({ hasText: 'Room 101 passed' }).waitFor();
      });
    },
  },

  'px-ready': {
    who: 'Manager A',
    async run(s) {
      const card = room(s, '101');
      // before the first line: not filmed yet, so no cut (a cut here made the first mark negative)
      await s.p.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'All rooms' }).click();
      await card.filter({ hasText: 'Vacant · Inspected' }).waitFor({ timeout: 40000 });
      await s.line(0, async () => { await s.highlight(card, 2400); });
      await s.line(1, async () => { await s.hover(card.getByText(/Ready ·/).first()); });
      await s.line(2, async () => { await s.highlight(s.p.getByText(/Ready for arriving guests: \d+ of \d+ rooms/), 2400); });
    },
  },

  'px-report': {
    who: 'Manager A',
    async run(s) {
      await s.line(0, async () => {
        await section(s, 'Daily report');
        await s.hover(s.p.getByRole('heading', { name: 'Daily report' }).first());
        await s.scroll(300, 900);
      });
      await s.line(1, async () => { await s.highlight(s.p.getByRole('region', { name: 'Per cleaner', exact: true }), 2600); });
    },
  },
};
