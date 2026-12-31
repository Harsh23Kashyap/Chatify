// The hosted demo runs locked, so /settings.html answers 404. The nav offered
// Configuration anyway, on every page, which is a dead link in the shared chrome
// rather than on one error screen (19 Dec review, item 17). The nav now asks the route
// once and removes the entry when it 404s. An unlocked install keeps it.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
async function open(b,locked){
 const p=await b.newPage({viewport:{width:1280,height:900}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 if(locked) await p.route('**/settings.html*',r=>r.fulfill({status:404,contentType:'text/html',body:'<h1>Page not found</h1>'}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('#siteNav').waitFor({state:'attached',timeout:15000});
 return p;
}
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const locked=await open(b,true);
 await locked.waitForFunction(()=>!document.querySelector('#siteNav a[href="/settings.html"]'),null,{timeout:10000});
 assert.equal(await locked.locator('#siteNav a[href="/settings.html"]').count(),0,'Configuration is not offered where /settings.html 404s');
 assert.equal(await locked.locator('#siteNav a[href="/about.html"]').count(),1,'the rest of the nav stays');
 await locked.close();
 const openPage=await open(b,false);
 await openPage.waitForTimeout(1500);
 assert.equal(await openPage.locator('#siteNav a[href="/settings.html"]').count(),1,'Configuration stays when the route answers');
 await openPage.close();await b.close();
 console.log('PASS the nav drops a Configuration link the deployment cannot serve')})().catch(e=>{console.error(e);process.exit(1)});
