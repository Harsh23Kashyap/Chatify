// Sources and APIs has to be reachable from the Workspace group, not only from Answers.
// Ten independent checks; the navigation checks fail before the entry is added there.
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch({executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox']});
  const page = await browser.newPage({viewport: {width: 1280, height: 1000}});
  const base = process.env.CHATIFY_TEST_URL;

  const openAdvanced = async (hash = '') => {
    await page.goto(base + '/settings.html' + hash);
    await page.evaluate(() => document.querySelector('#cfgmode button[data-m=advanced]').click());
    await page.waitForTimeout(400);
  };
  const labels = (group) => page.evaluate((g) =>
    [...document.querySelectorAll(`.nav-group[data-group="${g}"] a`)].map(a => (a.textContent || '').trim()), group);
  const showGroup = async (name) => {
    await page.evaluate((g) => {
      const tab = [...document.querySelectorAll('.category-tabs button')].find(b => new RegExp(g, 'i').test(b.textContent));
      if (tab) tab.click();
    }, name);
    await page.waitForTimeout(200);
  };

  await openAdvanced();

  // 1. The Workspace group offers the entry.
  const workspaceLabels = await labels('start');
  assert(workspaceLabels.some(l => l.startsWith('Sources and APIs')), 'Workspace group should offer Sources and APIs, saw: ' + workspaceLabels.join(' | '));

  // 2. The Answers group still offers its own entry.
  assert((await labels('config')).some(l => l.startsWith('Sources and APIs')), 'Answers group should keep its Sources and APIs entry');

  // 3. Both entries point at the same section.
  const hrefs = await page.evaluate(() => [...document.querySelectorAll('#menu a[href="#sec-search"]')].map(a => a.getAttribute('href')));
  assert(hrefs.length >= 2 && hrefs.every(h => h === '#sec-search'), 'both entries should target #sec-search, saw ' + hrefs.join(','));

  // 4. Clicking the Workspace entry reveals the section.
  await showGroup('Workspace');
  const workspaceEntry = page.locator('.nav-group[data-group="start"] a', {hasText: 'Sources and APIs'}).first();
  await workspaceEntry.click();
  await page.waitForTimeout(200);
  assert(await page.locator('#sec-search').isVisible(), 'the Sources and APIs section should be visible after clicking from Workspace');

  // 5. The clicked entry is marked as the current page and the other is not.
  assert.equal(await workspaceEntry.getAttribute('aria-current'), 'page', 'clicked entry should be aria-current=page');
  const answersEntry = page.locator('.nav-group[data-group="config"] a', {hasText: 'Sources and APIs'}).first();
  assert.notEqual(await answersEntry.getAttribute('aria-current'), 'page', 'the other entry should not claim to be current');

  // 6. The section keeps its heading.
  const heading = await page.locator('#sec-search').evaluate(n => n.textContent || '');
  assert(/source/i.test(heading), 'the opened section should be the sources section, saw: ' + heading.slice(0, 120));

  // 7. The same section is reachable from Answers.
  await showGroup('Answers');
  await answersEntry.click();
  await page.waitForTimeout(200);
  assert(await page.locator('#sec-search').isVisible(), 'the section should still open from the Answers group');

  // 8. Keyboard: focus the Workspace entry and press Enter.
  await showGroup('Workspace');
  await workspaceEntry.focus();
  await page.keyboard.press('Enter');
  await page.waitForTimeout(200);
  assert(await page.locator('#sec-search').isVisible(), 'Enter on the Workspace entry should open the section');

  // 9. A deep link still lands on the section.
  await openAdvanced('#sec-search');
  await page.waitForTimeout(300);
  assert(await page.locator('#sec-search').isVisible(), 'a #sec-search deep link should open the section');

  // 10. No duplicate ids appeared in the menu.
  const dupIds = await page.evaluate(() => {
    const seen = new Set(), dup = [];
    for (const n of document.querySelectorAll('[id]')) { if (seen.has(n.id)) dup.push(n.id); seen.add(n.id); }
    return dup;
  });
  assert.deepEqual(dupIds, [], 'duplicate element ids: ' + dupIds.join(','));

  await page.screenshot({path: '/downloads/chatify-config-sources-nav.png'});
  await browser.close();
  console.log('PASS config page offers Sources and APIs from Workspace, Answers, keyboard and deep link; no duplicate ids');
})().catch(e => { console.error(e.message || e); process.exit(1); });
