// Regression: clicking Shorter shows the work immediately, in view.
// Live report 2026-12-21: the More menu stayed open and the writing row sat
// below the Related suggestions, outside the viewport, so the click looked dead.
// Fixture APIs only; nothing here scrolls the page by hand.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 520 } });
  await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
  const longAnswer = Array.from({ length: 8 }, (_, i) =>
    'Sentence ' + (i + 1) + ' about why Mars looks red, with its own citation. [1]').join(' ');
  const turn = (id, style) => ({ id, chat: 'fixture', topic: 'fixture', question: 'Why does Mars look red?',
    answer: style === 'standard' ? longAnswer : 'Mars looks red because its surface is rich in iron oxide dust. [1]',
    style, evidence: [{ n: 1, title: 'Mars surface', text: 'Iron oxide dust', source: 'fixture', url: 'https://example.invalid' }],
    followups: ['What are its moons called?', 'How cold is the surface?', 'What is the atmosphere made of?'] });
  await p.route('**/api/ask-stream', (r) => r.fulfill({ contentType: 'application/x-ndjson', body: JSON.stringify({ type: 'done', data: turn('t1', 'standard') }) + '\n' }));
  let released = false;
  await p.route('**/api/regenerate', async (r) => {
    while (!released) await new Promise((x) => setTimeout(x, 100));
    return r.fulfill({ json: { ...turn('t2', 'quick'), variant_of: 't1' } });
  });
  await p.goto(process.env.CHATIFY_TEST_URL + '/');
  await p.locator('#q').waitFor();
  await p.locator('#q').fill('Why does Mars look red?');
  await p.locator('#send').click();
  await p.locator('details.more').first().waitFor();
  await p.locator('details.more').first().evaluate((d) => { d.open = true; });
  await p.getByRole('button', { name: 'Shorter', exact: true }).click();
  await p.locator('#regenPending').waitFor({ timeout: 3000 });
  const state = await p.evaluate(() => {
    const n = document.querySelector('#regenPending');
    const r = n.getBoundingClientRect();
    const c = document.querySelector('.composer');
    return { top: r.top, bottom: r.bottom, vh: window.innerHeight,
             composerTop: c ? c.getBoundingClientRect().top : null,
             menusOpen: document.querySelectorAll('details.more[open]').length,
             text: n.innerText };
  });
  assert.equal(state.menusOpen, 0, 'the menu the action came from must close on click');
  assert.ok(state.top >= 0 && state.bottom <= state.vh,
    'the pending row must be inside the viewport on click, got ' + JSON.stringify(state));
  if (state.composerTop !== null) {
    assert.ok(state.bottom <= state.composerTop,
      'the pending row must not sit behind the sticky composer, got ' + JSON.stringify(state));
  }
  assert.match(state.text.toUpperCase(), /SHORTER ANSWER/);
  released = true;
  await p.locator('#regenPending').waitFor({ state: 'detached', timeout: 8000 });
  assert.equal(await p.locator('#thread .row.u').count(), 1, 'the question must appear once');
  await b.close();
  console.log('PASS shorterpending inview menuclosed');
})().catch((e) => { console.error(e); process.exit(1); });
