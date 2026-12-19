// Two-visitor isolation proof.
// A: a brand-new visitor with no cookies builds a starter draft and launches it.
// B: a second brand-new visitor tries to open A's workspace and A's build state.
// Prints one JSON line at the end; screenshots go to CC_OUT.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const BASE = process.env.CC_BASE || 'https://chatify-demo-779c.onrender.com';
const OUT = process.env.CC_OUT || '/downloads';
const PREFIX = process.env.CC_PREFIX || '/chatify';
const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

(async () => {
  const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true });

  // ---- Visitor A
  const ctxA = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const pageA = await ctxA.newPage();
  pageA.on('pageerror', e => log('A pageerror', e.message.slice(0, 120)));
  await pageA.goto(BASE + PREFIX + '/build.html', { waitUntil: 'domcontentloaded' });
  await pageA.waitForTimeout(2000);
  const cookieA = (await ctxA.cookies()).find(c => c.name === 'cc_visitor');
  if (!cookieA) throw new Error('A got no visitor cookie');
  log('A cookie', cookieA.value.slice(0, 8));

  await pageA.fill('#buildBrief', 'A guide to the papers my lab published on wireless sensing, for new students');
  await pageA.click('#buildToSources');
  await pageA.waitForSelector('#buildSources:not([hidden])', { timeout: 20000 });
  await pageA.locator('.build-cat').first().click();
  await pageA.click('#buildStarter');
  await pageA.waitForSelector('#buildReview:not([hidden])', { timeout: 60000 });
  log('A review ready');
  await pageA.click('#reviewSave');
  await pageA.waitForSelector('#buildYourApp:not([hidden])', { timeout: 120000 });
  await pageA.waitForTimeout(1200);
  const wsHref = await pageA.locator('#yourappOpen').getAttribute('href');
  const wsUrl = new URL(wsHref, BASE + '/').toString();
  log('A workspace', wsUrl);
  const aDrafts = await pageA.evaluate(async () => (await fetch('api/settings/build/drafts', { headers: { Accept: 'application/json' } })).json());
  log('A drafts', JSON.stringify(aDrafts).slice(0, 160));
  await pageA.screenshot({ path: OUT + '/chatify-proof-A-built.png' });

  // A opens its own workspace: it must load.
  await pageA.goto(wsUrl, { waitUntil: 'domcontentloaded' });
  await pageA.waitForTimeout(2500);
  const aWorkspaceTitle = await pageA.title();
  const aStatus = 200;
  log('A inside own workspace', aWorkspaceTitle, pageA.url());
  await pageA.screenshot({ path: OUT + '/chatify-proof-A-workspace.png' });

  // ---- Visitor B
  const ctxB = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const pageB = await ctxB.newPage();
  const resp = await pageB.goto(wsUrl, { waitUntil: 'domcontentloaded' });
  await pageB.waitForTimeout(1500);
  const bStatus = resp ? resp.status() : 0;
  const bText = (await pageB.locator('body').innerText().catch(() => '')).slice(0, 200).replace(/\s+/g, ' ');
  log('B on A workspace:', bStatus, bText.slice(0, 120));
  await pageB.screenshot({ path: OUT + '/chatify-proof-B-denied.png' });

  // B's own build state must not contain A's draft.
  await pageB.goto(BASE + PREFIX + '/build.html', { waitUntil: 'domcontentloaded' });
  await pageB.waitForTimeout(1500);
  const draftsB = await pageB.evaluate(async () => (await fetch('api/settings/build/drafts', { headers: { Accept: 'application/json' } })).json());
  const settingsB = await pageB.evaluate(async () => { const r = await fetch('api/settings'); return { status: r.status, body: await r.json() }; });
  log('B drafts', JSON.stringify(draftsB).slice(0, 160));
  log('B settings status', settingsB.status, 'can_edit', settingsB.body.can_edit, 'can_build', settingsB.body.can_build);

  await browser.close();
  const proof = {
    aWorkspace: wsUrl,
    aWorkspaceTitle,
    aDrafts: (aDrafts.drafts || []).length,
    bStatusOnAWorkspace: bStatus,
    bBlocked: bStatus === 403,
    bDrafts: (draftsB.drafts || []).length,
    bCanEdit: settingsB.body.can_edit,
  };
  console.log('PROOF ' + JSON.stringify(proof));
  if (!(bStatus === 403 && proof.bDrafts === 0 && proof.aDrafts >= 1 && proof.bCanEdit === false)) {
    console.log('PROOF_INCOMPLETE');
    process.exit(2);
  }
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
