// What the mouse does in each "web" scene. One key per scene id of the settings file.
// Use only the project's test system and fake data. Read logins from the environment; never write them here.
export const base = process.env.VIDEO_BASE_URL ?? 'http://localhost:3000';

// Off camera. `who` is the value of a scene's "who". Remove this if the project has no login.
export async function login(page, who) {
  await page.goto(base + '/login');
  await page.getByLabel('Email').fill(process.env[`VIDEO_${who.toUpperCase()}_LOGIN`]);
  await page.getByLabel('Password').fill(process.env[`VIDEO_${who.toUpperCase()}_PASSWORD`]);
  await page.getByRole('button', { name: /log in|sign in/i }).click();
  await page.waitForURL(u => !u.pathname.endsWith('/login'));
}

export const scenes = {
  // Options: path '/x', who 'manager', phone true, viewport [width, height, scale]
  main: {
    path: '/',
    async run(s) {
      // s.line(number, what happens while this line is spoken); every line once, in order
      await s.line(0, async () => { await s.hover(s.p.getByRole('heading').first()); });
      await s.line(1, async () => {
        await s.click(s.p.getByRole('button').first());
        await s.cut(() => s.p.waitForLoadState('networkidle')); // waiting is left out of the video
      });
    },
  },
};
