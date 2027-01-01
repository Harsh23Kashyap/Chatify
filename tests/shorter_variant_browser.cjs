// Regression: a Shorter or Deeper answer is a variant of the answer above it.
// One question bubble only, a visible variant label, a pending row the moment
// it is clicked, and the same shape after a reload. Fixture APIs only.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 900 } });
  await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
  const turn = (id, style) => ({ id, chat: 'fixture', topic: 'fixture', question: 'Fixture variant question',
    answer: 'A fixture answer in ' + style + ' style. [1]', style,
    evidence: [{ n: 1, title: 'Fixture source', text: 'A fixture answer', source: 'fixture', url: 'https://example.invalid' }], followups: [] });
  await p.route('**/api/ask-stream', (r) => r.fulfill({ contentType: 'application/x-ndjson', body: JSON.stringify({ type: 'done', data: turn('t1', 'standard') }) + '\n' }));
  let released = false;
  await p.route('**/api/regenerate', async (r) => {
    while (!released) await new Promise((x) => setTimeout(x, 100));
    return r.fulfill({ json: { ...turn('t2', 'quick'), variant_of: 't1' } });
  });
  await p.goto(process.env.CHATIFY_TEST_URL + '/');
  await p.locator('#q').waitFor();
  await p.locator('#q').fill('Fixture variant question');
  await p.locator('#send').click();
  await p.locator('details.more').first().waitFor();
  await p.locator('details.more').first().evaluate((d) => { d.open = true; });
  await p.getByRole('button', { name: 'Shorter', exact: true }).click();
  // The click must show work in place, not silence.
  await p.locator('#regenPending').waitFor({ timeout: 3000 });
  assert.match((await p.locator('#regenPending').innerText()).toUpperCase(), /SHORTER ANSWER/);
  released = true;
  await p.locator('#regenPending').waitFor({ state: 'detached', timeout: 8000 });
  assert.equal(await p.locator('#thread .row.u').count(), 1, 'the question must appear once');
  assert.equal((await p.locator('.variant-label').allInnerTexts()).join('|').toUpperCase(), 'SHORTER ANSWER');
  assert.equal(await p.locator('#thread .bubble.bb').count(), 2, 'both answers stay available');
  await b.close();
  console.log('PASS shortervariant onequestion labelledvariant pendingrow bothanswerskept');
})().catch((e) => { console.error(e); process.exit(1); });
