// A workspace reset under an open page is not a transient error. The free host
// restarting clears saved chats, and this contract pins the recovery: the app
// says what happened, keeps the transcript as a spent copy, never offers a Retry
// that can only fail, carries the unsent question into a new chat, and tells the
// truth when Export has nothing to export.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || '/tmp/pw/node_modules/playwright');
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const ROOT = process.env.CHATIFY_REPO || process.cwd();
const PORT = Number(process.env.CHAT_GONE_PORT || 8199);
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

const stop = (proc) => { try { process.kill(-proc.pid, 'SIGTERM'); } catch (_) {} };

(async () => {
  const appDir = fs.mkdtempSync('/tmp/chat-gone-');
  fs.cpSync(path.join(ROOT, 'apps', 'minimal'), appDir, { recursive: true });
  fs.rmSync(path.join(appDir, 'data'), { recursive: true, force: true });
  let server = await startServer(appDir);
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  try {
    const p = await b.newPage({ viewport: { width: 1024, height: 664 } });
    await p.addInitScript(() => { localStorage.setItem('cc_tour', '1'); });
    await p.goto(BASE + '/');
    await p.locator('#q').fill('What is Chatify?');
    await p.locator('#send').click();
    await p.locator('#list .item').first().waitFor({ timeout: 30000 });
    const answer = (await p.locator('#thread').innerText()).replace(/\s+/g, ' ');
    assert.ok(/Chatify/.test(answer), 'the first answer has to exist before the reset');

    // The host restarts: same URL and visitor cookie, empty store, page never reloaded.
    stop(server);
    await new Promise((r) => setTimeout(r, 1500));
    fs.rmSync(path.join(appDir, 'data'), { recursive: true, force: true });
    server = await startServer(appDir);

    // 1. Export tells the truth instead of doing nothing.
    await p.locator('#exportChat').click();
    await p.waitForFunction(() => /no longer on the server/i.test(document.querySelector('.toast')?.innerText || ''), null, { timeout: 15000 });
    const exportToast = (await p.locator('.toast').innerText()).replace(/\s+/g, ' ');
    assert.ok(/nothing to export/i.test(exportToast), 'export has to say there is nothing to export: ' + exportToast);

    // 2. Sending names what happened and offers a new chat, never a dead Retry.
    await p.locator('#q').fill('What is Chatify?');
    await p.locator('#send').click();
    await p.waitForFunction(() => /chat is gone/i.test(document.querySelector('.toast')?.innerText || ''), null, { timeout: 20000 });
    const sendToast = (await p.locator('.toast').innerText()).replace(/\s+/g, ' ');
    assert.ok(/demo restarted/i.test(sendToast), 'the message has to name the restart: ' + sendToast);
    assert.ok(!/Retry/.test(sendToast), 'a gone chat must not offer Retry: ' + sendToast);
    assert.ok(!/not found/i.test(sendToast), 'the raw server error must not reach the reader: ' + sendToast);

    // 3. The transcript stays visible and is visibly spent.
    await p.locator('.chat-gone-note').waitFor({ timeout: 5000 });
    const note = (await p.locator('.chat-gone-note').innerText()).replace(/\s+/g, ' ');
    assert.ok(/read-only copy/i.test(note), 'the note has to mark the transcript as a copy: ' + note);
    const stillThere = (await p.locator('#thread').innerText()).replace(/\s+/g, ' ');
    assert.ok(/Chatify/.test(stillThere), 'the previous answer has to stay on screen');
    const spent = await p.locator('#thread').evaluate((n) => getComputedStyle(n).getPropertyValue('--x') !== null && n.classList.contains('chat-gone'));
    assert.ok(spent, 'the thread has to carry the spent state');
    // A saved row that cannot open is the same dead end one click later.
    await p.waitForFunction(() => document.querySelectorAll('#list .item').length === 0, null, { timeout: 10000 });
    assert.strictEqual(await p.locator('#list .item').count(), 0, 'the saved list must not keep rows for chats the server no longer has');

    await p.screenshot({ path: '/downloads/chatify-chat-gone-state.png' });

    // 4. The way out starts a new chat and keeps the question.
    await p.locator('.toast').getByRole('button', { name: 'New chat' }).click();
    await p.waitForTimeout(800);
    assert.strictEqual(await p.locator('.chat-gone-note').count(), 0, 'a new chat must not carry the reset note');
    const kept = await p.locator('#q').inputValue();
    assert.strictEqual(kept, 'What is Chatify?', 'the unsent question has to survive into the new chat, got ' + JSON.stringify(kept));
    const after = (await p.locator('#thread').innerText()).replace(/\s+/g, ' ');
    assert.ok(!/chat is gone/i.test(after), 'the new chat must not look like the dead one');

    await p.screenshot({ path: '/downloads/chatify-chat-gone-recovery.png' });
    console.log('PASS reset under an open page: export says nothing to export, send names the restart with a New chat way out, transcript stays as a spent copy, question survives at 1024x664');
  } finally {
    await b.close();
    stop(server);
    fs.rmSync(appDir, { recursive: true, force: true });
  }
})().catch((e) => { console.error(e); process.exit(1); });
