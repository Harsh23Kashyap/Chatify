const assert = require('node:assert/strict');
const {chromium, webkit} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const appURL = process.env.CHATIFY_TEST_URL;
const engine = process.env.CHATIFY_TEST_ENGINE === 'webkit' ? webkit : chromium;

(async () => {
  const browser = await engine.launch(engine === chromium ? {
    executablePath: process.env.CHROME_EXECUTABLE || '/usr/bin/google-chrome',
    args: ['--no-sandbox']
  } : {});
  try {
    const page = await browser.newPage({
      viewport: {width: 390, height: 680},
      hasTouch: true,
      isMobile: true,
      reducedMotion: 'reduce'
    });
    page.setDefaultTimeout(15000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(appURL + '/build.html');
    await page.locator('#buildModeStatus').filter({hasText:'A starter is available without AI'}).waitFor();
    await page.getByRole('button', {name: 'Answer from a handbook'}).click();
    await page.locator('#buildToSources').click();
    await page.getByRole('button', {name: 'Remove Your documents'}).click();
    await page.getByRole('button', {name: '+ Wikipedia', exact: true}).click();
    await page.locator('#buildBack1').click();
    await page.reload();
    assert.match(await page.locator('#buildBrief').inputValue(), /campus handbook/);
    await page.locator('#buildToSources').click();
    await page.getByRole('button', {name: 'Remove Wikipedia'}).waitFor();
    assert.equal(await page.getByRole('button', {name: 'Remove Your documents'}).count(), 0);
    await page.locator('#buildStarter').click();
    await page.locator('#reviewSave:enabled').waitFor();
    const prompt = page.locator('.build-sample-questions button').last();
    await prompt.click();
    assert.equal(await page.locator('.build-sample-chat .build-look-q').innerText(), await prompt.innerText());
    await page.getByText('See planned sources', {exact: true}).click();
    await page.locator('.build-sample-evidence').getByText('Wikipedia').waitFor();

    await page.locator('#reviewAdjust').click();
    await page.waitForURL(/settings\.html\?.*draft=/);
    const title = page.locator('[data-field="app.title"]');
    try {
      await title.fill('Handbook Studio QA', {timeout: 15000});
    } catch (e) {
      const dialog = await page.evaluate(() => {
        const d = document.querySelector('.app-builder');
        if (!d) return {page: document.title, visible: document.body.innerText.slice(0, 350)};
        return {open: d.open, step: d.dataset.step, fields: [...d.querySelectorAll('[data-field]')].map(n => n.dataset.field).slice(0, 8),
          status: d.querySelector('#builderStatus').textContent};
      });
      throw new Error('Draft editor could not open. ' + JSON.stringify({url: page.url(), dialog, errors}), {cause: e});
    }
    await page.getByRole('button', {name: 'Keep edits and return to review'}).click();
    await page.waitForURL(/build\.html\?draft=[a-f0-9]{32}/);
    await page.locator('#reviewSave:enabled').waitFor();
    assert.equal(await page.locator('.build-rv-title').innerText(), 'Handbook Studio QA');
    await page.reload();
    await page.locator('#reviewSave:enabled').waitFor();
    assert.equal(await page.locator('.build-rv-title').innerText(), 'Handbook Studio QA');

    await page.goto(appURL + '/settings.html#sec-model');
    const picker = page.getByRole('combobox', {name: 'Configuration section'});
    await picker.waitFor();
    await picker.selectOption('#sec-freshness');
    await page.locator('#sec-freshness.settings-active-panel').waitFor();
    await picker.selectOption('#sec-model');
    const limit = page.locator('#outputLimit');
    await limit.waitFor();
    const saved = await limit.inputValue();
    await limit.fill(saved === '1200' ? '1400' : '1200');
    const discard = page.getByRole('button', {name: 'Discard answer edits'});
    await discard.click();
    assert.equal(await limit.inputValue(), saved);
    await discard.waitFor({state: 'hidden'});
    assert.deepEqual(errors, []);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    console.log('PASS offline starter, source selection persistence, sample preview, saved draft editing round trip, and discard');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
