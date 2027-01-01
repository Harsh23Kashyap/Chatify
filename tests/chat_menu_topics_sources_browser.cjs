// Regression: answer More/Details menu stacking + dismissal, stale Sources
// panel on Topics switch, Topics search, stale search empty state, and the
// answer-completion viewport landing at the start of the new answer.
// Fixture APIs only; no provider calls.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');

const ev = (n, title) => ({ n, title, text: title + ' passage text for checking.', source: 'fixture' });
const scoped = {
  id: 1, chat: 'c1', topic: 't1', question: 'What is Chatify?',
  answer: 'Scoped answer [1] with more detail [3].',
  evidence: [ev(1, 'About this site'), ev(2, 'What Chatify is'), ev(3, 'About this demo')],
  scope: { document: 'about.md' }, seconds: 1,
  followups: ['What else is covered under About this site?'],
};
const unscoped = {
  id: 2, chat: 'c2', topic: 't2', question: 'What is Chatify?',
  answer: 'Unscoped answer [3].',
  evidence: [ev(1, 'One'), ev(2, 'Two'), ev(3, 'Questions people hit the first time'), ev(4, 'Four'), ev(5, 'Five')],
  seconds: 1, followups: [],
};
const noEvidence = {
  id: 3, chat: 'c3', topic: 't3', question: 'What else is covered under About this site?',
  answer: 'No evidence found in the selected sources for that question.',
  evidence: [], seconds: 1, followups: [],
};
const longAnswer = {
  id: 4, chat: 'c1', topic: 't1', question: 'Tell me everything',
  answer: Array.from({ length: 14 }, (_, i) =>
    'Paragraph ' + (i + 1) + ' of the long fixture answer explains the topic in enough detail to fill the viewport at this height [1].').join('\n\n'),
  evidence: [ev(1, 'Long source')], seconds: 1,
  followups: ['A related follow-up question?'],
};

(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const p = await b.newPage({ viewport: { width: 1024, height: 664 } });
  await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
  let asks = 0, pdfs = 0, delayChats = false;
  const chats = [
    { id: 'c1', title: 'Scoped test — about.md', created: 1700000000, pinned: false },
    { id: 'c2', title: 'What is Chatify?', created: 1700003600, pinned: false },
  ];
  await p.route('**/api/chats*', async (r) => {
    const q = (new URL(r.request().url()).searchParams.get('q') || '').toLowerCase();
    if (delayChats) await new Promise((x) => setTimeout(x, 700));
    const rows = q ? chats.filter((c) => c.title.toLowerCase().includes(q)) : chats;
    return r.fulfill({ json: rows });
  });
  await p.route('**/api/topics', (r) => r.fulfill({ json: [
    { id: 't1', title: 'What is Chatify?', summary: 'Scoped: about.md', created: 1700000000, turns: 1 },
    { id: 't2', title: 'What is Chatify?', summary: '', created: 1700003600, turns: 1 },
    { id: 't3', title: 'No evidence topic', summary: '', created: 1700007200, turns: 1 },
  ] }));
  await p.route('**/api/topic-turns*', (r) => {
    const id = new URL(r.request().url()).searchParams.get('topic');
    return r.fulfill({ json: [id === 't1' ? scoped : id === 't2' ? unscoped : noEvidence] });
  });
  await p.route('**/api/turns*', (r) => r.fulfill({ json: [scoped] }));
  await p.route('**/api/ratings*', (r) => r.fulfill({ json: {} }));
  await p.route('**/api/pdf*', (r) => { pdfs++; return r.fulfill({ contentType: 'application/pdf', body: '%PDF-fixture' }); });
  await p.route('**/api/ask-stream', (r) => {
    asks++;
    return r.fulfill({ contentType: 'application/x-ndjson', body: JSON.stringify({ type: 'done', data: longAnswer }) + '\n' });
  });

  await p.goto(process.env.CHATIFY_TEST_URL + '/');
  await p.locator('#history-topics').click();
  const topicRows = p.locator('#list .item');
  await topicRows.first().waitFor();
  // The list renders row by row; wait for all three stubbed topics before counting.
  await p.waitForFunction(() => document.querySelectorAll('#list .item').length === 3, null, { timeout: 8000 }).catch(() => {});
  assert.equal(await topicRows.count(), 3);

  // Topics search: label follows the tab and the query filters topic rows.
  assert.equal(await p.locator('#search').getAttribute('placeholder'), 'Search topics');
  await p.locator('#search').fill('about.md');
  await p.waitForFunction(() => document.querySelectorAll('#list .item').length === 1);
  await p.locator('#search').fill('zzz-no-match');
  await p.getByText('No topics match your search. Try another word or clear the search.', { exact: true }).waitFor();
  await p.locator('#search').fill('');
  await p.waitForFunction(() => document.querySelectorAll('#list .item').length === 3);

  // Open the scoped topic; its header names the topic, not a generic label.
  await topicRows.first().click();
  await p.getByText('Scoped answer', { exact: false }).first().waitFor();
  assert.equal(await p.locator('#chatTitle').innerText(), 'What is Chatify?');

  // More menu at short viewport: the menu item, not Related, receives the click.
  // Summary near the top of the thread viewport: the menu opens downward
  // over Related, as in the review repro at 1024x664.
  // The answer can still be settling when this scroll runs, which leaves the
  // summary lower than asked. Settle it first, then scroll as far as the thread
  // allows and state the precondition this case needs: either the summary is at
  // the top of the thread, or the thread is already at its end.
  await p.waitForTimeout(1200);
  await p.evaluate(() => {
    const summary = document.querySelector('details.more summary');
    const t = document.querySelector('#thread');
    t.scrollTop += summary.getBoundingClientRect().top - t.getBoundingClientRect().top - 8;
  });
  await p.waitForTimeout(150);
  const place = await p.evaluate(() => {
    const t = document.querySelector('#thread');
    const summary = document.querySelector('details.more summary');
    return {
      gap: Math.round(summary.getBoundingClientRect().top - t.getBoundingClientRect().top),
      atEnd: Math.abs(t.scrollTop - (t.scrollHeight - t.clientHeight)) <= 1,
    };
  });
  assert.ok(place.gap >= 0 && (place.gap <= 40 || place.atEnd),
    'the More summary must sit at the top of the thread, or the thread must be scrolled to its end, got gap ' + place.gap + 'px, atEnd ' + place.atEnd);
  await p.locator('details.more summary').last().click();
  const pdf = p.locator('.more-box button', { hasText: 'PDF' }).last();
  await pdf.waitFor();
  await p.waitForTimeout(250);
  // The review repro is a menu floating over the answer rather than opening in its
  // flow. Which side it takes depends on where the summary sits, so the case says
  // the menu floats, not which side, then brings the action into the menu the way
  // a reader scrolls it before checking that the action itself takes the click.
  const placement = await p.evaluate(() => document.querySelector('.more-box').dataset.placement);
  assert.ok(placement === 'up' || placement === 'down',
    'the menu should float over the answer in this case, got placement ' + placement);
  await pdf.evaluate((node) => node.scrollIntoView({ block: 'nearest' }));
  await p.waitForTimeout(100);
  const hit = await pdf.evaluate((node) => {
    const r = node.getBoundingClientRect();
    const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return { inside: !!(top && node.contains(top)), topText: top ? top.textContent.trim().slice(0, 80) : '' };
  });
  assert.equal(hit.inside, true, 'elementFromPoint over PDF should be the PDF item, got: ' + hit.topText);
  await pdf.click();
  await p.waitForFunction(() => true);
  await p.waitForTimeout(300);
  assert.equal(pdfs, 1, 'PDF item should download');
  assert.equal(asks, 0, 'Related question must not be submitted by the menu click');

  // Escape closes More and returns focus to its summary; outside click closes too.
  if (!(await p.locator('details.more').last().evaluate((d) => d.open))) {
    await p.locator('details.more summary').last().click();
  }
  await p.locator('.more-box button').last().focus();
  await p.keyboard.press('Escape');
  await p.waitForFunction(() => !document.querySelector('details.more[open]'));
  assert.equal(await p.evaluate(() => document.activeElement.textContent.trim()), 'More');
  await p.locator('details.more summary').last().click();
  await p.waitForFunction(() => !!document.querySelector('details.more[open]'));
  await p.locator('#thread').click({ position: { x: 40, y: 40 } });
  await p.waitForFunction(() => !document.querySelector('details.more[open]'));

  // Sources panel must not stay stale across a Topics switch (either direction).
  await p.locator('.cite', { hasText: '[3]' }).last().click();
  await p.getByText('3 used for this answer', { exact: true }).waitFor();
  await topicRows.nth(1).click();
  await p.getByText('Unscoped answer', { exact: false }).first().waitFor();
  // closeSources() plays a 160ms exit animation and clears the class when it finishes,
  // so wait for the panel to close instead of sampling a single instant.
  await p.waitForFunction(() => !document.querySelector('#app').classList.contains('src'), null, { timeout: 4000 }).catch(() => {});
  assert.equal(await p.evaluate(() => document.querySelector('#app').classList.contains('src')), false,
    'Sources panel should close on topic switch');
  await p.locator('.cite', { hasText: '[3]' }).last().click();
  await p.getByText('5 used for this answer', { exact: true }).waitFor();
  await topicRows.first().click();
  await p.getByText('Scoped answer', { exact: false }).first().waitFor();
  await p.waitForFunction(() => !document.querySelector('#app').classList.contains('src'), null, { timeout: 4000 }).catch(() => {});
  assert.equal(await p.evaluate(() => document.querySelector('#app').classList.contains('src')), false,
    'Sources panel should close on topic switch back');
  await p.keyboard.press('Escape').catch(() => {});

  // Details menu on a no-evidence answer sits above the recovery links.
  await topicRows.nth(2).click();
  await p.getByText('No evidence found', { exact: false }).first().waitFor();
  await p.evaluate(() => { const t = document.querySelector('#thread'); t.scrollTop = t.scrollHeight; });
  await p.waitForTimeout(150);
  await p.locator('details.more summary', { hasText: 'Details' }).last().click();
  const detailItem = p.locator('.more-box button').first();
  await detailItem.waitFor();
  await p.waitForTimeout(250);
  const detailHit = await detailItem.evaluate((node) => {
    const r = node.getBoundingClientRect();
    const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    return !!(top && node.contains(top));
  });
  assert.equal(detailHit, true, 'Details menu item should be topmost over recovery links');
  await p.keyboard.press('Escape');

  // Search empty state must not sit beside Loading history... while clearing.
  await p.locator('#history-chats').click();
  assert.equal(await p.locator('#search').getAttribute('placeholder'), 'Search chats and answers');
  await p.locator('#search').fill('zzz-no-match');
  await p.getByText('No chats match your search. Try another word or clear the search.', { exact: true }).waitFor();
  delayChats = true;
  await p.locator('#search').fill('');
  await p.getByText('Loading history...', { exact: true }).waitFor();
  assert.equal((await p.locator('#list').innerText()).includes('No chats match'), false,
    'stale no-match message should be suppressed during loading');
  delayChats = false;
  await p.waitForFunction(() => document.querySelectorAll('#list .item').length === 2);

  // A completed long answer lands at its start, not at Evidence/Related.
  await p.locator('#newChat').click();
  await p.locator('#q').fill('Tell me everything');
  await p.locator('#send').click();
  await p.getByText('Paragraph 1 of the long fixture answer', { exact: false }).waitFor();
  await p.waitForTimeout(400);
  const landing = await p.evaluate(() => {
    const thread = document.querySelector('#thread').getBoundingClientRect();
    const first = [...document.querySelectorAll('#thread .a p, #thread .bubble p')]
      .find((n) => n.textContent.includes('Paragraph 1'));
    const r = first.getBoundingClientRect();
    return { top: r.top, threadTop: thread.top, threadBottom: thread.bottom };
  });
  assert.ok(landing.top >= landing.threadTop - 2 && landing.top < landing.threadBottom,
    'start of new answer should be in the viewport: ' + JSON.stringify(landing));

  await b.close();
  console.log('PASS menu-stacking-hit-test/escape-outside-dismiss/topics-search-label-filter/sources-reset-on-topic-switch/details-above-recovery/search-empty-not-stale/answer-lands-at-start 1024x664');
})().catch((e) => { console.error(e); process.exit(1); });
