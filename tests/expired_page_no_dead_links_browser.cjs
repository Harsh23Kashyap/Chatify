// The "This workspace is no longer running" page used to offer Configuration and
// "Rebuild from your saved draft" even where the deployment disables both: the hosted
// demo runs locked, so /settings.html 404s and every /api/settings/... call the builder
// makes is locked too. Two dead recovery links on the one page that exists to recover
// (19 Dec review, item 17). The page now probes the routes and only offers what answers.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
const notFound=r=>r.fulfill({status:404,contentType:'application/json',body:'{"error":"Not found"}'});
async function page(b,locked){
 const p=await b.newPage({viewport:{width:1280,height:900}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/config*',notFound);
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 if(locked){
  await p.route('**/settings.html*',notFound);
  await p.route('**/api/settings*',notFound);
 }else{
  await p.route('**/api/settings*',r=>r.fulfill({json:{}}));
 }
 await p.goto(process.env.CHATIFY_TEST_URL+'/');
 await p.locator('.start-fail').waitFor({timeout:15000});
 return p;
}
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const locked=await page(b,true);
 assert.equal(await locked.locator('.start-fail a[href="/settings.html"]').count(),0,'no Configuration link where /settings.html 404s');
 assert.equal(await locked.locator('.start-fail a[href="/build.html"]').count(),0,'no builder link where the builder API is locked');
 const msg=await locked.locator('.start-fail-msg').innerText();
 assert(!/saved draft|builder/.test(msg),'the page does not promise a builder it cannot open: '+msg);
 assert.equal(await locked.locator('#startRetry').count(),1,'Retry stays');
 await locked.close();
 const open=await page(b,false);
 assert.equal(await open.locator('.start-fail a[href="/settings.html"]').count(),1,'Configuration is offered when the route answers');
 assert.equal(await open.locator('.start-fail a[href="/build.html"]').count(),1,'the builder link is offered when its API answers');
 await open.close();await b.close();
 console.log('PASS the stopped-workspace page offers only recovery links that answer')})().catch(e=>{console.error(e);process.exit(1)});
