const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
const groups=require('./ci/about-groups.cjs');

(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try {
  for(const width of [1024,1280]){
   const p=await b.newPage({viewport:{width,height:width===1024?664:900},reducedMotion:'reduce'});
   const errors=[];p.on('pageerror',e=>errors.push(String(e)));
   await p.goto(process.env.CHATIFY_TEST_URL+'/about.html');
   const goals=p.locator('#featureGoals button'),tabs=p.locator('#featureTabs button');
   await goals.first().waitFor();
   const rects=await goals.evaluateAll(items=>items.map(e=>[e.offsetTop,e.clientWidth,e.scrollWidth]));
   assert.equal(new Set(rects.map(r=>r[0])).size,1);
   assert.ok(rects.every(([,w,s])=>w>=s),'no clipped labels');
   await goals.first().focus();
   await p.keyboard.press('ArrowRight');
   assert.equal(await goals.nth(1).evaluate(e=>e===document.activeElement),true);
   assert.equal(await goals.nth(1).getAttribute('aria-selected'),'true');
   await p.keyboard.press('Tab');
   assert.equal(await tabs.first().evaluate(e=>e===document.activeElement),true);
   await p.keyboard.press('Shift+Tab');
   assert.equal(await goals.nth(1).evaluate(e=>e===document.activeElement),true);
   assert.equal(await tabs.first().getAttribute('id'),'feature-tab-upload');
   assert.equal(await tabs.first().getAttribute('aria-selected'),'true');
   assert.equal(await p.locator('#featureMore').isVisible(),false);
   await p.keyboard.press('Home');
   await p.locator('#featureMore').click();
   await goals.nth(2).click();
   assert.equal(await p.locator('#featureMore').getAttribute('aria-expanded'),'false');
   await goals.first().click();
   assert.equal(await tabs.count(),5,'expansion remembered per group');
   await p.locator('#featureNote').evaluate(e=>e.scrollIntoView({block:'start'}));
   await p.waitForTimeout(300);
   await p.screenshot({path:process.env.CHATIFY_TEST_OUTPUT+'/about-'+width+'.png'});
   const labels=[];
   for await(const list of groups(p)){
    const n=await list.count();
    assert.ok((await p.locator('#featureNote').innerText()).includes(n+' of '+n));
    labels.push(...await list.allInnerTexts());
   }
   assert.ok(labels.includes('Import an app (ZIP/YAML)'));
   assert.ok(labels.includes('Share an app ZIP'));
   assert.deepEqual(errors,[]);
   await p.close();
  }
 } finally {await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
