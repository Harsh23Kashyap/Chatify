const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Turning on "Add live web results" with a service selected but no key must say the
// service is paused for want of that key. The old notice only said connections were
// untested, which read as "on and working" (19 Dec review, Birdwatching).
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1280,height:950},reducedMotion:'reduce'});const errors=[];p.on('pageerror',e=>errors.push(e.message));
await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
await p.route('**/api/websearch/status',r=>r.fulfill({json:{source:{on:false,providers:[]},catalog:[],providers:['tavily','exa','brave'].map(id=>({id,has_key:false})),catalog_keys:{}}}));
await p.route('**/api/websearch/source',r=>r.fulfill({json:{ok:true}}));
await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-search');
await p.waitForFunction(()=>document.querySelectorAll('#sec-search .source-key-card').length>=1);
await p.waitForTimeout(400);
// Select a provider that has no key, the way the review did with Brave.
await p.getByLabel('Enable Tavily',{exact:true}).check();
await p.waitForTimeout(300);
const toggle=p.getByLabel('Add live web results',{exact:true});
assert.equal(await toggle.isChecked(),false,'the master toggle starts off');
await toggle.check();
await p.waitForTimeout(600);
const notice=(await p.locator('#sec-search p[role=status]').first().innerText()).trim();
assert.match(notice,/no API key yet/,'the saved notice names the missing key as the reason');
assert.match(notice,/paused/,'the saved notice says the service stays paused');
assert.match(notice,/until you save the key/,'the saved notice says what lifts the pause');
assert.deepEqual(errors,[],'no page errors');
await p.screenshot({path:'/downloads/brave-key-prerequisite-1280.png'});await p.close();await b.close();
console.log('PASS a keyless selected service is reported as paused when live web results are switched on')})().catch(e=>{console.error(e);process.exit(1)});
