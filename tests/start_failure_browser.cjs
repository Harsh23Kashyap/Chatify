const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A4: a failed start must not replace the app with raw text on a blank page.
// The page keeps its brand and palette, names the cause in plain words, and offers
// Retry, Home and Configuration. A 404 means the workspace is gone and adds the
// rebuild link; a 500 and an unreachable server stay separate from it. No exception
// text reaches the page in any of the three.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const OUT=process.env.CHATIFY_TEST_OUTPUT||'';
const shot=async(p,name)=>{ if(!OUT) return; await p.waitForTimeout(520); await p.screenshot({path:OUT+'/'+name+'.png'}); };
const panel=()=>({
 title:document.querySelector('.start-fail-title')?.textContent||'',
 code:document.querySelector('.start-fail-code')?.textContent||'',
 msg:document.querySelector('.start-fail-msg')?.textContent||'',
 body:document.body.innerText,
 role:document.querySelector('.start-fail')?.getAttribute('role')||'',
 brand:!!document.querySelector('.start-fail-brand img'),
 acts:[...document.querySelectorAll('.start-fail-acts > *')].map(e=>e.textContent.trim()),
 hrefs:[...document.querySelectorAll('.start-fail-acts a')].map(e=>e.getAttribute('href')),
 rebuild:document.querySelector('.start-fail-rebuild a')?.getAttribute('href')||'',
 shellHidden:getComputedStyle(document.getElementById('app')).display==='none',
 toolbarHidden:!document.querySelector('.toolbar')||getComputedStyle(document.querySelector('.toolbar')).display==='none',
 focus:document.activeElement?.id||'',
 fits:document.documentElement.scrollWidth<=innerWidth+1
});
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const fresh=async()=>{const p=await b.newPage({viewport:{width:1024,height:664}});await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});return p;};

  // 500: branded state, retry actually reaches the server again and boots the app.
  let hits=0;
  const p=await fresh();
  await p.route('**/api/config',r=>{hits++;return hits===1?r.fulfill({status:500,contentType:'application/json',body:JSON.stringify({error:'Traceback (most recent call last): File "/srv/app/private.py", line 42'})}):r.continue();});
  await p.goto(BASE+'/');
  await p.locator('.start-fail').waitFor({timeout:20000});
  const s=await p.evaluate(panel);
  assert.equal(s.role,'alert','the failure state must announce itself');
  assert.match(s.title,/server could not start this app/i);
  assert.equal(s.code,'ERROR 500');
  assert.equal(s.shellHidden,true,'the empty chat shell must not stay on screen');
  assert.equal(s.toolbarHidden,true,'the half-loaded toolbar must not sit above the failure state');
  assert.ok(s.brand,'the failure state keeps the app brand');
  assert.deepEqual(s.acts,['Retry','Home','Configuration']);
  assert.deepEqual(s.hrefs,['/','/settings.html']);
  assert.equal(s.rebuild,'','a 500 is not an expired workspace');
  assert.equal(s.focus,'startRetry','Retry takes focus so the way out is reachable');
  assert.ok(s.fits,'the failure state must not scroll sideways at 1024');
  assert.ok(!/Traceback|private\.py|line 42|Could not start:/i.test(s.body),'no raw exception text reached the page: '+s.body);
  assert.ok(!/undefined|\[object Object\]/.test(s.body),'no placeholder text reached the page: '+s.body);
  await shot(p,'start-fail-500');
  await p.locator('#startRetry').click();
  await p.locator('#q').waitFor({timeout:20000});
  assert.equal(hits,2,'Retry asks the server again instead of re-showing the same state');
  await p.close();

  // 404: the workspace is gone, with a way back to the saved draft.
  const q=await fresh();
  await q.route('**/api/config',r=>r.fulfill({status:404,contentType:'application/json',body:'{"error":"Not found"}'}));
  await q.goto(BASE+'/');
  await q.locator('.start-fail').waitFor({timeout:20000});
  const e=await q.evaluate(panel);
  assert.match(e.title,/no longer running/i);
  assert.equal(e.code,'ERROR 404');
  assert.equal(e.rebuild,'/build.html','an expired workspace offers the saved draft');
  assert.ok(!/server could not start/i.test(e.title),'404 wording stays separate from 500 wording');
  assert.ok(!/Not found|404 Not Found/i.test(e.body),'the raw API message stays off the page: '+e.body);
  await shot(q,'start-fail-404');
  await q.close();

  // Unreachable server: its own wording, not the server-error wording.
  const n=await fresh();
  await n.route('**/api/config',r=>r.abort('connectionrefused'));
  await n.goto(BASE+'/');
  await n.locator('.start-fail').waitFor({timeout:20000});
  const w=await n.evaluate(panel);
  assert.match(w.title,/cannot reach the server/i);
  assert.equal(w.code,'ERROR NETWORK');
  assert.notEqual(w.title,s.title,'a dead connection must not read as a server error');
  assert.notEqual(w.title,e.title,'a dead connection must not read as an expired workspace');
  assert.equal(w.rebuild,'');
  assert.deepEqual(w.acts,['Retry','Home','Configuration']);
  await shot(n,'start-fail-network');
  await n.close();

  console.log('start failure ok',JSON.stringify({server:s.title,expired:e.title,network:w.title,rebuild:e.rebuild,retryHits:hits,acts:s.acts}));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
