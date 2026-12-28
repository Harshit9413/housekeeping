// The throwaway test stack of tests/e2e/stack.ts; never the running demo on 5173.
export const base = `http://localhost:${process.env.HK_E2E_PORT ?? 5174}`;

export const scenes = {
  website: {
    path: '/hotel/',
    async run(s) {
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
    },
  },
};
