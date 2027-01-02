// Regression: on Step 5, "Open the full builder on this app" must open the
// starter workspace's own Configuration, not the shared app's read-only page.
// Live report 2026-12-21 (fresh free starter on the shared demo). Fixture APIs.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_BIN || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
  await p.route('**/api/settings', (r) => r.request().method() === 'POST'
    ? r.fulfill({ json: { ok: true } })
    : r.fulfill({ json: { settings: { provider: 'openai', model: 'gpt-4o-mini' }, can_edit: false, can_build: true } }));
  await p.route('**/api/provider/status', (r) => r.fulfill({ json: { keys: { openai: { has: true } } } }));
  await p.route('**/api/settings/build/draft', (r) => r.fulfill({ json: { id: 'd1' } }));
  await p.route('**/api/settings/build/review', (r) => r.fulfill({ json: { ticket: 'R1', config: { app: { title: 'Fixture starter' }, appearance: {}, api_suggestions: [] } } }));
  await p.route('**/api/settings/build/save', (r) => r.fulfill({ json: { launch_ticket: 'L1' } }));
  await p.route('**/api/settings/build/launch', (r) => r.fulfill({ json: { workspace: '/app/apps/x/nerds/nerd-fixture', title: 'Fixture starter', url: '/nerd-fixture/', hosted: true } }));
  await p.route('**/nerd-fixture/api/config', (r) => r.fulfill({ json: { app: { title: 'Fixture starter' } } }));
  const ws = { id: 'nerd-fixture', title: 'Fixture starter', url: '/nerd-fixture/', running: true, recoverable: true };
  let rows = [ws];
  await p.route('**/api/settings/versions', r => r.fulfill({ status: 403, json: { error: 'Read-only' } }));
  await p.route('**/api/settings/build/take-home', r => {
    assert.deepEqual(r.request().postDataJSON(), { id: ws.id });
    return r.fulfill({ contentType: 'application/zip', body: 'fixture ZIP' });
  });
  await p.route('**/api/nerds', r => r.fulfill({ json: { workspaces: rows } }));
  await p.route('**/api/settings/build/restart', r => {
    assert.equal(r.request().postDataJSON().id, ws.id);
    rows = [ws];
    return r.fulfill({ json: { ...ws, workspace: ws.id } });
  });
  await p.route('**/nerd-fixture/settings.html*', (r) => r.fulfill({ contentType: 'text/html', body: '<!doctype html><title>workspace builder</title><p id="ok">workspace builder</p>' }));
  await p.goto(process.env.CHATIFY_TEST_URL + '/build.html');
  await p.locator('textarea').first().fill('A helper for our internal lecture notes.');
  await p.getByRole('button', { name: 'Choose sources' }).click();
  await p.locator('#buildStarter').click();
  await p.locator('#reviewSave').waitFor();
  await p.waitForFunction(() => !document.querySelector('#reviewSave').disabled);
  await p.locator('#reviewSave').click();
  await p.locator('#iterBuilder').waitFor({ state: 'visible', timeout: 15000 });
  const savedWorkspace = await p.evaluate(() => JSON.parse(sessionStorage.getItem('cc_build_ws') || 'null'));
  assert.equal(savedWorkspace?.draft_id, 'd1', 'the builder keeps the owner-scoped saved draft ID for later recovery');
  assert.equal(savedWorkspace.hosted, true);
  await p.locator('#yourappOpen').waitFor();
  assert(await p.locator('#takeHome').isVisible());
  await p.locator('#versionList a').waitFor();
  await p.route('http://127.0.0.1:39874/api/config', r => r.abort());
  rows = [{ ...ws, url: 'http://127.0.0.1:39874' }];
  await p.reload();
  await p.locator('#previewStatus').filter({ hasText: 'Workspace unavailable' }).waitFor();
  assert.equal(await p.locator('#yourappOpen').getAttribute('href'), null);
  await p.evaluate(() => {
    const saved = JSON.parse(sessionStorage.getItem('cc_build_ws'));
    sessionStorage.setItem('cc_build_ws', JSON.stringify({ ...saved, hosted: false }));
  });
  await p.reload();
  await p.getByText('Preview ready', { exact: true }).waitFor();
  assert.equal(await p.locator('#yourappOpen').getAttribute('href'), rows[0].url, 'local previews on another port use the owner registry without CORS');
  rows = [ws];
  await p.evaluate(() => sessionStorage.clear());
  await p.goto(process.env.CHATIFY_TEST_URL + '/build.html?resume=1');
  await p.locator('#buildResume a').filter({ hasText: ws.title }).click();
  await p.route('**/api/settings/build/workspace-check', r => {
    assert.equal(r.request().postDataJSON().workspace, ws.id);
    return r.fulfill({ json: { message: 'Evidence checked' } });
  });
  await p.locator('#checkSources').click();
  await p.getByText('Evidence checked').waitFor();
  rows = [];
  await p.locator('#yourappOpen').click();
  await p.getByText(/Workspace expired/).waitFor();
  assert.equal(await p.locator('#iterPrompts').getAttribute('href'), null);
  assert(await p.locator('#iterBuilder').isDisabled());
  assert.equal(await p.locator('#versionList a').count(), 0);
  rows = [{ ...ws, running: false, url: '' }];
  await p.evaluate(() => sessionStorage.clear());
  await p.goto(process.env.CHATIFY_TEST_URL + '/build.html?fresh=1');
  await p.locator('#buildResume a').filter({ hasText: ws.title }).click();
  await p.getByText(/Workspace expired/).waitFor();
  await p.reload();
  await p.getByText(/Workspace expired/).waitFor();
  for (const width of [1280, 1024]) {
    await p.locator('.cc-boot').waitFor({ state: 'hidden' });
    await p.setViewportSize({width, height: width === 1024 ? 664 : 800});
    await p.screenshot({path: '/tmp/expired-' + width + '.png'});
  }
  const [download] = await Promise.all([p.waitForEvent('download'), p.locator('#takeHome').click()]);
  assert.equal(download.suggestedFilename(), 'chatify-app.zip');
  await p.locator('#restartWorkspace').click();
  await p.locator('#yourappOpen').waitFor();
  const prompts = await p.evaluate(() => document.querySelector('#iterPrompts').getAttribute('href'));
  assert.match(String(prompts), /^\/nerd-fixture\/+settings\.html#sec-prompts$/, 'the sibling Configuration link already targets the workspace, got ' + prompts);
  const label = await p.locator('#iterBuilder').innerText();
  assert.match(label, /full Configuration/, 'the label must name the destination the click reaches, got ' + label);
  assert.doesNotMatch(label, /full builder/, 'both Step 5 links land on the same Configuration page');
  await Promise.all([p.waitForURL(/\/nerd-fixture\/settings\.html/, { timeout: 10000 }), p.locator('#iterBuilder').click()]);
  const url = new URL(p.url());
  assert.equal(url.pathname, '/nerd-fixture/settings.html', 'the full builder must be the workspace, got ' + p.url());
  assert.equal(url.searchParams.get('parent'), '1');
  await b.close();
  console.log('PASS step5fullbuilder workspacesettings notsharedreadonly');
})().catch((e) => { console.error(e); process.exit(1); });
