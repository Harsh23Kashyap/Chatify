const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');

(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_EXECUTABLE || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  try {
    const p = await b.newPage({ viewport: { width: 1024, height: 664 } });
    await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
    const chat = { id: 'quick-retry', title: 'Quick retry fixture', created: 1700000000 };
    const base = { chat: chat.id, topic: chat.id, question: 'What is the fixture answer?', style: 'quick', followups: [],
      evidence: [{ n: 1, title: 'Fixture source', text: 'The fixture source supports the answer.', source: 'fixture', url: 'https://example.invalid' }] };
    const turns = [
      { ...base, id: 'quick-original', answer: 'The first cited answer. [1]' },
      { ...base, id: 'quick-retry', answer: 'The retried cited answer. [1]' }
    ];
    await p.route('**/api/chats*', r => r.fulfill({ json: [chat] }));
    await p.route('**/api/turns*', r => r.fulfill({ json: turns }));
    await p.goto((process.env.CHATIFY_TEST_URL || 'http://127.0.0.1:8145') + '/');
    const row = p.getByRole('button', { name: 'Open chat: ' + chat.title, exact: true });
    await row.waitFor();
    await row.press('Enter');
    await p.waitForFunction(() => document.querySelectorAll('#thread .row.u').length === 2);
    assert.equal(await p.locator('#thread .variant-label').count(), 0, 'a normal Quick retry is not a Shorter answer');
    assert.equal(await p.locator('#thread .bubble.bb').count(), 2);
    const text = await p.locator('#thread').innerText();
    assert.match(text, /What is the fixture answer\?/);
    assert.match(text, /The retried cited answer/);
    await p.close();
    console.log('PASS quick retry keeps its own question bubble and is not mislabeled as Shorter');
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
