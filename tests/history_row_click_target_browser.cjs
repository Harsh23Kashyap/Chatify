// A saved-chat row has to open the chat when you click the row. The hover
// actions are 36px targets and a 250px sidebar fits three of them, so when they
// shared the row's second band they covered its centre: a click aimed at the row
// hit Pin and silently pinned the chat instead of opening it. This contract pins
// the row centre to the row at both widths the review used.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || '/tmp/pw/node_modules/playwright');
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const ROOT = process.env.CHATIFY_REPO || process.cwd();
const PORT = Number(process.env.ROW_CLICK_PORT || 8207);
const BASE = 'http://127.0.0.1:' + PORT;

const waitPort = () => new Promise((resolve, reject) => {
  const end = Date.now() + 30000;
  const tick = () => http.get(BASE + '/', (r) => { r.resume(); resolve(); })
    .on('error', () => (Date.now() > end ? reject(new Error('server never came up')) : setTimeout(tick, 200)));
  tick();
});

const startServer = async (appDir) => {
  const proc = spawn('python3', ['-m', 'chatify', 'run', path.join(appDir, 'app.yaml'), '--port', String(PORT)],
    { cwd: ROOT, env: { ...process.env, PYTHONPATH: ROOT }, stdio: 'ignore', detached: true });
  await waitPort();
  return proc;
};

(async () => {
  const appDir = fs.mkdtempSync('/tmp/row-click-');
  fs.cpSync(path.join(ROOT, 'apps', 'minimal'), appDir, { recursive: true });
  fs.rmSync(path.join(appDir, 'data'), { recursive: true, force: true });
  const server = await startServer(appDir);
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  try {
    for (const viewport of [{ width: 1280, height: 720 }, { width: 1024, height: 664 }]) {
      const p = await b.newPage({ viewport });
      await p.addInitScript(() => { localStorage.setItem('cc_tour', '1'); });
      await p.goto(BASE + '/');
      await p.locator('#q').fill('What is Chatify?');
      await p.locator('#send').click();
      const row = p.locator('#list .item').first();
      await row.waitFor({ timeout: 30000 });
      await p.waitForTimeout(500);

      // The centre of the row must belong to the row, not to an action button.
      const hit = await row.evaluate((n) => {
        const r = n.getBoundingClientRect();
        const at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        const action = at && at.closest('.acts');
        return { tag: at ? at.tagName : null, cls: at ? at.className : null, label: at ? at.getAttribute('aria-label') : null,
                 inRow: !!(at && n.contains(at)), inAction: !!action };
      });
      assert.ok(hit.inRow, 'the row centre has to land inside the row at ' + viewport.width + ': ' + JSON.stringify(hit));
      assert.ok(!hit.inAction, 'the row centre must not be an action button at ' + viewport.width + ': ' + JSON.stringify(hit));

      // And clicking the centre opens the chat rather than pinning it.
      const title = (await row.locator('.t').innerText()).trim();
      await p.mouse.click(...await row.evaluate((n) => { const r = n.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }));
      await p.waitForFunction((t) => document.querySelector('#chatTitle')?.textContent === t, title, { timeout: 10000 });
      assert.strictEqual((await p.locator('#chatTitle').innerText()).trim(), title, 'clicking the row centre has to open that chat');
      // The actions live behind one menu button, so the row keeps a single control.
      assert.strictEqual(await row.locator('.acts button').count(), 1, 'the row has to carry one action control, not three');
      await row.locator('.history-more').click();
      const menu = p.locator('.history-menu');
      await menu.waitFor({ timeout: 5000 });
      for (const name of ['Pin', 'Rename', 'Delete']) {
        assert.strictEqual(await menu.getByRole('menuitem', { name, exact: true }).count(), 1, 'the menu has to offer ' + name);
      }
      assert.ok(!(await menu.innerText()).includes('Chat not found'), 'no raw server string in the menu');
      await p.screenshot({ path: '/downloads/chatify-row-menu-' + viewport.width + '.png' });
      await p.keyboard.press('Escape');
      await p.waitForTimeout(200);
      assert.strictEqual(await p.locator('.history-menu').count(), 0, 'Escape closes the menu');
      assert.ok(await row.locator('.history-more').evaluate((n) => n === document.activeElement), 'Escape returns focus to the row control');

      await p.screenshot({ path: '/downloads/chatify-row-click-' + viewport.width + '.png' });
      await p.close();
    }
    console.log('PASS saved-chat row centre opens the chat at 1280x720 and 1024x664, actions never cover the centre');
  } finally {
    await b.close();
    try { process.kill(-server.pid, 'SIGTERM'); } catch (_) {}
    fs.rmSync(appDir, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e); process.exit(1); });
