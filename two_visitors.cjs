const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const BASE = process.env.CC_BASE || 'http://127.0.0.1:8123';
const OUT = process.env.CC_OUT || '/downloads';
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true });
  const ctxA = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const pageA = await ctxA.newPage();
  pageA.on('pageerror', e => log('PAGEERROR A', e.message.slice(0, 160)));

  log('A: open build page');
  await pageA.goto(BASE + '/chatify/build.html', { waitUntil: 'domcontentloaded' });
  await pageA.waitForTimeout(1500);
  const cookieA = (await ctxA.cookies()).find(c => c.name === 'cc_visitor');
  log('A visitor cookie', cookieA ? cookieA.value.slice(0, 8) + '...' : 'MISSING');

  await pageA.fill('#buildBrief', 'A guide to the papers my lab published on wireless sensing, for new students');
  await pageA.click('#buildToSources');
  await pageA.waitForSelector('#buildSources:not([hidden])', { timeout: 15000 });
  await pageA.waitForTimeout(500);
  const catCount = await pageA.locator('.build-cat').count();
  log('A catalog sources', catCount);
  if (catCount === 0) throw new Error('no source catalog buttons');
  await pageA.locator('.build-cat').first().click();
  await pageA.waitForTimeout(400);
  const starterDisabled = await pageA.locator('#buildStarter').isDisabled();
  log('A starter button disabled?', starterDisabled);
  if (starterDisabled) throw new Error('starter draft button stayed disabled');
  await pageA.click('#buildStarter');
  log('A: starter draft requested');
  await pageA.waitForSelector('#buildReview:not([hidden])', { timeout: 90000 });
  await pageA.waitForTimeout(800);
  await pageA.screenshot({ path: OUT + '/chatify-visitorA-review.png', fullPage: false });
  log('A: review visible');

  await pageA.click('#reviewSave');
  let wsUrl = '';
  try {
    await pageA.waitForURL(/\/nerd-[a-z0-9-]+\//, { timeout: 150000 });
    wsUrl = pageA.url();
    log('A: redirected into its workspace', wsUrl);
  } catch (e) {
    const link = pageA.locator('#yourappOpen');
    if (await link.count()) wsUrl = await link.getAttribute('href');
    log('A: no redirect, link =', wsUrl, '| error:', (await pageA.locator('#reviewError').textContent().catch(() => '')).slice(0, 160));
  }
  await pageA.waitForTimeout(2500);
  log('A page title', await pageA.title());
  await pageA.screenshot({ path: OUT + '/chatify-visitorA-workspace.png', fullPage: false });

  const ctxB = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const pageB = await ctxB.newPage();
  log('B: open A workspace', wsUrl);
  const resp = await pageB.goto(wsUrl, { waitUntil: 'domcontentloaded' });
  await pageB.waitForTimeout(1200);
  const bStatus = resp ? resp.status() : 'n/a';
  const bBody = (await pageB.content()).slice(0, 400);
  log('B status', bStatus, 'title', await pageB.title());
  const denied = bStatus === 403 || /not available|403|private|another visitor|only this browser/i.test(bBody);
  log('B blocked from A workspace?', denied);
  await pageB.screenshot({ path: OUT + '/chatify-visitorB-denied.png', fullPage: false });

  // B's own build state must be empty.
  await pageB.goto(BASE + '/chatify/build.html', { waitUntil: 'domcontentloaded' });
  await pageB.waitForTimeout(1200);
  const draftsB = await pageB.evaluate(async () => (await fetch('/api/settings/build/drafts', { headers: { 'Accept': 'application/json' } })).json());
  log('B drafts', JSON.stringify(draftsB).slice(0, 200));
  const draftsA = await pageA.evaluate(async () => { try { return await (await fetch('/api/settings/build/drafts')).json(); } catch (e) { return { error: String(e) }; } });
  log('A drafts', JSON.stringify(draftsA).slice(0, 200));

  await browser.close();
  console.log(JSON.stringify({ wsUrl, bStatus, denied, draftsB: (draftsB.drafts || []).length, draftsA: (draftsA.drafts || []).length }));
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
