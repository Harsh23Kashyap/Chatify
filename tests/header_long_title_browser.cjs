// Regression: a long app title in the shell header must ellipsize inside its
// grid track instead of painting across the nav labels (Gallery, Chat, About,
// Configuration). Fixture page only, no provider calls.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  const long = 'Synthetic astronomy brief for the internal wireless systems lecture notes and reading group';
  for (const w of [1024, 1280]) {
    const p = await b.newPage({ viewport: { width: w, height: 700 } });
    await p.addInitScript(() => localStorage.setItem('cc_tour', '1'));
    await p.goto(process.env.CHATIFY_TEST_URL + '/');
    await p.locator('#q').waitFor();
    const r = await p.evaluate((t) => {
      const brand = document.querySelector('.tb-brand');
      const span = brand.querySelector('.tb-title') || brand;
      span.textContent = t;
      const nav = document.querySelector('.common-nav');
      const B = brand.getBoundingClientRect(), N = nav.getBoundingClientRect();
      const overlap = !(B.right <= N.left + 0.5 || B.left >= N.right - 0.5 || B.bottom <= N.top || B.top >= N.bottom);
      return { overlap, clipped: span.scrollWidth > span.clientWidth + 1 };
    }, long);
    assert.equal(r.overlap, false, 'title must not overlap the nav at ' + w);
    assert.equal(r.clipped, true, 'a long title must ellipsize at ' + w);
    await p.close();
  }
  await b.close();
  console.log('PASS headerlongtitle nooverlap ellipsized1024/1280');
})().catch((e) => { console.error(e); process.exit(1); });
