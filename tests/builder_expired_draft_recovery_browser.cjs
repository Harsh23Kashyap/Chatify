const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');

(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_EXECUTABLE || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
  try {
    const p = await b.newPage({ viewport: { width: 1024, height: 664 }, acceptDownloads: true });
    const yaml = 'schema_version: 2\napp:\n  id: meteor-guide\n  title: Meteor Guide\n  tagline: A saved fixture draft\nsources: []\n';
    let draftReads = 0, reviews = 0;
    await p.addInitScript(() => {
      sessionStorage.setItem('cc_build_ws', JSON.stringify({
        workspace: '/nerd-gone', title: 'Meteor Guide', url: (location.origin + '/nerd-gone'),
        draft_id: 'fixture-draft', at: Date.now()
      }));
    });
    await p.route('**/nerd-gone/api/config', r => r.fulfill({ status: 404, contentType: 'application/json', body: '{"error":"Not found"}' }));
    await p.route('**/api/settings/build/draft?id=fixture-draft', r => {
      draftReads++;
      return r.fulfill({ json: { id: 'fixture-draft', title: 'Meteor Guide', sections: ['schema_version', 'app', 'sources'], yaml } });
    });
    await p.route('**/api/settings/build/review', r => {
      reviews++;
      const body = r.request().postDataJSON();
      assert.equal(body.yaml, yaml, 'the saved draft, not an empty/new draft, is reviewed');
      return r.fulfill({ json: { ticket: 'review-fixture', config: { app: { title: 'Meteor Guide', tagline: 'A saved fixture draft', examples: [] }, sources: [], appearance: {}, api_suggestions: [] } } });
    });
    await p.goto((process.env.CHATIFY_TEST_URL || 'http://127.0.0.1:8145') + '/build.html');
    await p.locator('#buildResume a').click();
    await p.getByRole('heading', { name: 'Meteor Guide is not available' }).waitFor();
    assert.equal(await p.locator('#expiredDownload').isVisible(), true);
    assert.equal(await p.locator('#expiredRestart').textContent(), 'Review and restart from saved draft');
    assert.match(await p.locator('#expiredExplanation').textContent(), /saved draft on this server is the way back/i);
    await p.locator('#expiredRestart').click();
    await p.getByRole('heading', { name: 'Review your app', exact: true }).waitFor();
    assert.match(await p.locator('#reviewBody').innerText(), /Meteor Guide/);
    assert.equal(draftReads, 1, 'the saved draft was fetched after the builder page reloaded');
    assert.equal(reviews, 1, 'recovery opens review for a fresh workspace launch');

    await p.reload();
    await p.locator('#buildResume a').click();
    await p.getByRole('heading', { name: 'Meteor Guide is not available' }).waitFor();
    const downloadPromise = p.waitForEvent('download');
    await p.locator('#expiredDownload').click();
    const download = await downloadPromise;
    assert.match(download.suggestedFilename(), /^meteor-guide\.yaml$/);
    const file = await download.path();
    const fs = require('node:fs/promises');
    assert.equal(await fs.readFile(file, 'utf8'), yaml, 'download is the built app draft, not the parent app package');
    await p.close();

    const gallery = await b.newPage();
    await gallery.addInitScript(() => {
      window.CC_APP_BASE = '/gallery';
      sessionStorage.setItem('cc_build_ws', JSON.stringify({
        workspace: '/nerd-gone', title: 'Legacy app', draft_id: 'legacy-draft'
      }));
    });
    await gallery.route('**/api/settings/build/draft?id=legacy-draft', r => r.fulfill({ json: { id: 'legacy-draft', yaml } }));
    await gallery.route('**/api/nerds', r => r.fulfill({ json: { workspaces: [] } }));
    await gallery.goto((process.env.CHATIFY_TEST_URL || 'http://127.0.0.1:8145') + '/build.html');
    await gallery.locator('#buildResume a').click();
    await gallery.locator('#expiredDownload').waitFor();
    assert.equal(await gallery.evaluate(() => JSON.parse(sessionStorage.getItem('cc_build_ws/gallery')).draft_id), 'legacy-draft');
    await gallery.close();

    const noDraft = await b.newPage({ viewport: { width: 1024, height: 664 } });
    await noDraft.addInitScript(() => sessionStorage.setItem('cc_build_ws', JSON.stringify({
      workspace: '/older-nerd', title: 'Older app', url: location.origin + '/older-nerd', at: Date.now()
    })));
    await noDraft.route('**/older-nerd/api/config', r => r.fulfill({ status: 404, contentType: 'application/json', body: '{"error":"Not found"}' }));
    await noDraft.goto((process.env.CHATIFY_TEST_URL || 'http://127.0.0.1:8145') + '/build.html');
    await noDraft.locator('#buildResume a').click();
    await noDraft.getByRole('heading', { name: 'Older app is not available' }).waitFor();
    assert.equal(await noDraft.locator('#expiredDownload').isVisible(), false);
    assert.equal(await noDraft.locator('#expiredRestart').textContent(), 'Start a new draft');
    assert.match(await noDraft.locator('#expiredExplanation').textContent(), /No saved draft is linked/);
    await noDraft.close();
    console.log('PASS expired workspace reload restores its owner-scoped saved draft and downloads that draft YAML');
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exit(1); });
