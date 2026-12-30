const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args:['--no-sandbox']});
  try {
    const page = await browser.newPage({viewport:{width:1280,height:840}, reducedMotion:'reduce'});
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on('pageerror', e => {console.error(e);errors.push(e.message)});
    page.on('response', r => { if (r.url().endsWith('.css') && !r.ok()) errors.push(r.url()); });
    const capture = name => page.screenshot({path:path.join(process.env.CHATIFY_UI_EVIDENCE_DIR || '/tmp',name+'.png')});
    await page.addInitScript(() => {
      for (const k of ['cc_tour', 'cc_cfg_tour_v1']) localStorage.setItem(k,'1');
      localStorage.setItem('cc_mode','dark');
    });
    for (const [name, url, target] of [
      ['chat','/','.doc-scene'], ['settings','/settings.html','#cfgIdea'], ['gallery',process.env.GALLERY_URL,'.gallery-page']
    ]) {
      if (!url) continue;
      await page.goto(new URL(url,process.env.CHATIFY_TEST_URL).href);
      await page.locator(target).waitFor();
      await page.locator('#cc-boot').waitFor({state:'hidden'});
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(850);
      await capture(name);
      assert.deepEqual(await page.evaluate(() => {
        const style = getComputedStyle(document.body);
        return [document.querySelectorAll('link[rel=stylesheet]').length,style.fontSize,
          ...['ground','surface','ink','line'].map(k => style.getPropertyValue('--ui-'+k).trim())];
      }),[1,'15px','#242321','#2e2c29','#f3eee7','#524d46'],name);
      if (name === 'settings') {
        const top = () => page.locator('#cfgImproveIdea').evaluate(el => el.getBoundingClientRect().top);
        const before = await top();
        await page.locator('.cfg-idea-limit').evaluate(el => el.textContent = 'Review the description.');
        assert.equal(await top(),before,'Status should not move the improve button');
      }
      if (name !== 'gallery') {
        await page.addStyleTag({content:'body::after{content:"";position:fixed;inset:0;z-index:999999;pointer-events:none;background:linear-gradient(#6af2 1px,transparent 1px),linear-gradient(90deg,#6af2 1px,transparent 1px);background-size:4px 4px}'});
        await capture(name+'-grid');
      }
    }
    assert.deepEqual(errors,[]);
    await page.evaluate(() => {
      const sheet = document.createElement('div');
      sheet.style.cssText='display:grid;grid-template-columns:repeat(6,1fr);background:var(--ui-ground);color:var(--ui-ink);position:fixed;inset:0;z-index:999999;padding:16px';
      for (const name of CCIcons.names) {
        const cell = document.createElement('div');
        cell.style.cssText='display:flex;gap:8px;align-items:center;font:12px system-ui';
        cell.append(CCIcons.node(name),CCIcons.node(name,24),name);
        sheet.append(cell);
      }
      document.body.append(sheet);
    });
    await capture('icon-sheet');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
