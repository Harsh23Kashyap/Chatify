const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
/* The 19 Dec review: "About feature index expands to 23 small tabs in four dense rows…
   Group features by goal, use plain labels, and progressively disclose details."
   The six primary tabs stay a strip; the rest are grouped under goal headings. */
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1024,height:900}});
 const errors=[];p.on('pageerror',e=>errors.push(String(e).slice(0,200)));
 await p.goto(process.env.CHATIFY_TEST_URL+'/about.html');
 await p.locator('#featureTabs button').first().waitFor();
 const strip=await p.locator('#featureTabs > button').count();
 assert.equal(strip,6,'six primary features stay in the tab strip');
 await p.locator('#featureMore').click();
 await p.waitForTimeout(500);
 assert.equal(await p.locator('#featureTabs button').count(),23,'every feature is still reachable once expanded');
 const groups=await p.evaluate(()=>[...document.querySelectorAll('#featureTabs .feature-group')].map(g=>({title:g.querySelector('h4').textContent.trim(),n:g.querySelectorAll('button').length})));
 assert.deepEqual(groups.map(g=>g.title),['Read and keep answers','Build and share apps','Find what you need','Look and feel','Models, prompts and limits','Accounts and access'],'the expanded index is grouped by goal');
 assert(groups.every(g=>g.n>0),'no empty group is rendered');
 const labels=await p.locator('#featureTabs button').allInnerTexts();
 assert.equal(new Set(labels).size,labels.length,'no feature appears twice');
 assert(labels.includes('Import an app (ZIP/YAML)'),'the import feature says what it imports');
 assert(labels.includes('Share an app ZIP'),'the export feature says what it shares');
 assert.deepEqual(errors,[],'no page errors');
 await p.screenshot({path:'/downloads/about-feature-index-grouped.png'});
 await p.locator('#featureMore').click();
 await p.waitForTimeout(300);
 assert.equal(await p.locator('#featureTabs .feature-group').count(),0,'showing fewer features removes the groups');
 assert.equal(await p.locator('#featureTabs > button').count(),6,'and leaves the six primary tabs');
 console.log('PASS the About feature index is grouped by goal and still discloses all 23 features');
 await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
