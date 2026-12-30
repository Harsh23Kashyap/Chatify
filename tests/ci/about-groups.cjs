const assert = require('node:assert/strict');

module.exports = async function* featureGroups(page) {
  const goals = page.locator('#featureGoals button');
  await goals.first().waitFor();
  assert.equal(await goals.count(), 5);
  const seen = new Set();
  for (const goal of await goals.all()) {
    await goal.click();
    const more = page.locator('#featureMore');
    if (await more.isVisible() && await more.getAttribute('aria-expanded') === 'false') await more.click();
    const tabs = page.locator('#featureTabs button');
    const ids = await tabs.evaluateAll(nodes => nodes.map(n => n.id));
    assert.ok(ids.length);
    for (const id of ids) {
      assert.ok(!seen.has(id), 'Duplicate feature: ' + id);
      seen.add(id);
    }
    yield tabs;
  }
  assert.equal(seen.size, 23);
};
