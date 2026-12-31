const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});for(const width of [320,1280])for(const motion of ['reduce','no-preference']){const p=await b.newPage({viewport:{width,height:900},reducedMotion:motion});await p.route('**/api/theme',r=>r.fulfill({json:{theme:{motion:'subtle'}}}));await p.goto(process.env.CHATIFY_TEST_URL+'/about.html');await p.locator('#featureTabs button').first().waitFor();await p.waitForTimeout(100);const tabs=p.locator('#featureTabs button');await tabs.first().focus();
// Capture the 80ms leave state in the same event as the selection.
await p.evaluate(()=>document.addEventListener('keydown',()=>{
  const panel=document.querySelector('#featurePanel');
  window.leaveState=[panel.getAttribute('aria-busy'),getComputedStyle(panel.querySelector('.feature-copy')).animationName];
},{once:true}));
await p.keyboard.press('ArrowRight');
assert.equal(await tabs.nth(1).getAttribute('aria-selected'),'true');
assert(await tabs.nth(1).evaluate(e=>document.activeElement===e));
assert.deepEqual(await p.evaluate(()=>window.leaveState),motion==='reduce'?[null,'none']:['true','feature-copy-leave']);
await p.waitForSelector('#featurePanel:not([aria-busy])');
const copy=p.locator('.feature-copy');
assert.equal(await copy.evaluate(e=>getComputedStyle(e).animationName),motion==='reduce'?'none':'feature-copy-arrive');
assert.equal(await copy.evaluate(e=>getComputedStyle(e).animationDuration),motion==='reduce'?'0s':'0.16s');
await p.waitForTimeout(200);
const before=await p.locator('#featurePanel').boundingBox(),cta=await copy.locator('a').boundingBox();await p.keyboard.press('ArrowRight');await p.waitForTimeout(200);const after=await p.locator('#featurePanel').boundingBox(),next=await copy.locator('a').boundingBox();assert(Math.abs(before.height-after.height)<24);assert(Math.abs(cta.y-next.y)<24);assert.equal(await copy.locator('a').getAttribute('href'),'/');await p.locator('#featurePanel').scrollIntoViewIfNeeded();await p.screenshot({path:`/downloads/cc28-about-feature-${width}-${motion}.png`});await p.locator('#feature-goal-run-limits').click();await tabs.first().focus();await p.keyboard.press('ArrowRight');await p.keyboard.press('ArrowRight');await p.waitForTimeout(120);assert.equal(await copy.locator('h3').textContent(),await tabs.nth(2).textContent());assert.equal(await p.locator('#featurePanel').getAttribute('aria-busy'),null);await tabs.last().focus();await p.keyboard.press('Home');assert.equal(await tabs.first().getAttribute('aria-selected'),'true');await p.keyboard.press('End');await p.waitForTimeout(100);assert.equal(await tabs.last().getAttribute('aria-selected'),'true');assert.equal(await tabs.last().getAttribute('id'),'feature-tab-access');assert.equal(await copy.locator('a').getAttribute('href'),'/run-locally.html');assert.equal(await p.locator('.feature-next-step a').getAttribute('href'),'/run-locally.html');assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await p.close()}await b.close();console.log('PASS abouttabkeyboard rovingfocus selected truthfulCTA content160ms4px reduceoff card/CTAstability3201280')})().catch(e=>{console.error(e);process.exit(1)});
