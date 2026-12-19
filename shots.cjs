const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const BASE = 'https://chatify-demo-779c.onrender.com';
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });   // fresh profile, no cookies
  const p = await ctx.newPage();
  await p.goto(BASE + '/', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(2500);
  await p.screenshot({ path: '/downloads/chatify-live-1-gallery.png' });
  console.log('SHOT1', p.url());

  await p.goto(BASE + '/chatify/build.html', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(2000);
  await p.fill('#buildBrief', 'A guide to the papers my lab published on wireless sensing, for new students');
  await p.click('#buildToSources');
  await p.waitForSelector('#buildSources:not([hidden])', { timeout: 20000 });
  await p.locator('.build-cat').first().click();
  await p.check('#buildConsent').catch(() => {});
  await p.waitForTimeout(700);
  const startDisabled = await p.locator('#buildStart').isDisabled();
  const starterDisabled = await p.locator('#buildStarter').isDisabled();
  console.log('SHOT2 controls: buildStart disabled =', startDisabled, '| starter disabled =', starterDisabled);
  console.log('SHOT2 note:', (await p.locator('#buildProviderNote').textContent() || '').slice(0, 200));
  await p.screenshot({ path: '/downloads/chatify-live-2-build.png' });

  await p.goto(BASE + '/chatify/settings.html', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(1500);
  const notice = (await p.locator('body').innerText() || '').slice(0, 300).replace(/\n+/g, ' | ');
  console.log('SHOT3 settings page says:', notice);
  await p.screenshot({ path: '/downloads/chatify-live-3-settings.png' });

  const js = await (await ctx.request.get(BASE + '/chatify/build.js')).text();
  const settingsApi = await (await ctx.request.get(BASE + '/chatify/api/settings')).text();
  console.log('BUNDLE build.js bytes', js.length, '| has canBuild =', js.includes('canBuild'), '| has old canEdit-only string =', js.includes('state.canEdit = s.can_edit === true; state.canBuild'));
  console.log('API /chatify/api/settings ->', settingsApi.slice(0, 160));
  await b.close();
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
