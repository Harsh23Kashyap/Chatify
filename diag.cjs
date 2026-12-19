const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const BASE = process.env.CC_BASE;
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', headless: true });
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage();
  p.on('console', m => { const t = m.text(); if (/error|fail/i.test(t)) console.log('CONSOLE', t.slice(0, 200)); });
  p.on('response', r => { const u = r.url(); if (u.includes('/api/')) console.log('RESP', r.status(), u.replace(BASE, ''), ''); });
  await p.goto(BASE + '/chatify/build.html', { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(1500);
  await p.fill('#buildBrief', 'A guide to the papers my lab published on wireless sensing, for new students');
  await p.click('#buildToSources');
  await p.waitForSelector('#buildSources:not([hidden])', { timeout: 20000 });
  await p.locator('.build-cat').first().click();
  await p.click('#buildStarter');
  await p.waitForSelector('#buildReview:not([hidden])', { timeout: 60000 });
  await p.waitForTimeout(600);
  console.log('REVIEW NOTICE', (await p.locator('#reviewNotice').textContent()).slice(0, 200));
  await p.click('#reviewSave');
  await p.waitForTimeout(9000);
  for (const sel of ['#reviewError', '#reviewNotice', '#reviewPhase', '#reviewBusy']) {
    try { const el = p.locator(sel).first(); console.log(sel, 'visible=', await el.isVisible(), 'text=', (await el.textContent() || '').slice(0, 300)); } catch (e) { console.log(sel, 'ERR', e.message.slice(0, 80)); }
  }
  console.log('BUTTONS', (await p.locator('button').allTextContents()).filter(t => /use this app|retry|save/i.test(t)).join(' | ').slice(0, 300));
  await p.screenshot({ path: '/downloads/chatify-diag-save.png', fullPage: false });
  await b.close();
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
