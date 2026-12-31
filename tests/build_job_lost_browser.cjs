const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A5: a build job lives in server memory, so a restart takes it. A page that
// reopened the job must not keep claiming the build may still be running - it must
// say the build stopped, stop offering Cancel, drop the dead id from the address,
// and hand the description back so the build can be started again.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const BRIEF='A research assistant that answers questions about recent immunotherapy papers';
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1024,height:800}});
  await p.addInitScript(brief=>{try{localStorage.setItem('cc_tour','1');const base=(location.pathname||'').replace(/\/[^/]*$/,'');sessionStorage.setItem('cc_build_setup_v2:'+base,JSON.stringify({brief,matchedBrief:'',sources:[]}));}catch(e){}},BRIEF);
  const gone='0'.repeat(32);
  await p.route(/\/api\/settings\/build\/job/,r=>r.fulfill({status:400,contentType:'application/json',body:JSON.stringify({error:'Build job not found'})}));
  await p.goto(BASE+'/build.html?job='+gone);
  await p.locator('#buildLostWrap').waitFor({state:'visible',timeout:20000});
  const s=await p.evaluate(()=>({
    title:document.querySelector('#progressTitle').textContent,
    phase:document.querySelector('#buildPhase').textContent,
    body:document.body.innerText,
    cancelHidden:document.querySelector('#buildCancel').hidden,
    search:location.search,
    actions:[...document.querySelectorAll('#buildLostWrap > *')].map(e=>e.textContent.trim())
  }));
  assert.match(s.title,/did not survive a restart/i,'a lost job is named as lost: '+s.title);
  assert.match(s.phase,/nothing is still running/i,'the page says plainly that nothing is running: '+s.phase);
  assert.ok(!/may still be running/i.test(s.body),'a lost job must not claim it may still be running: '+s.body);
  assert.equal(s.cancelHidden,true,'a job the server no longer has cannot be cancelled');
  // The panel says the build stopped, so nothing visible on this page may say it is
  // still going. The running note used to sit right under the panel and contradict it.
  assert.ok(!/continues on this server/i.test(s.body),'no visible line may say the build continues on this server: '+s.body);
  assert.equal(s.search,'','the dead job id leaves the address bar');
  assert.deepEqual(s.actions,['Start the build again','Open the full builder'],'the way out is starting again or the full builder');
  await p.locator('#buildLostRestart').click();
  await p.waitForFunction(()=>{const e=document.querySelector('#buildBrief');return !!e&&e.value.includes('immunotherapy')},{timeout:20000});
  const back=await p.evaluate(()=>({brief:document.querySelector('#buildBrief').value,lostHidden:document.querySelector('#buildLostWrap').hidden,step:document.querySelector('[data-step="0"]').getAttribute('data-state')}));
  assert.equal(back.brief,BRIEF,'the description comes back so the build can be started again');
  assert.equal(back.lostHidden,true,'the lost panel does not stay on the describe step');
  assert.equal(back.step,'current','starting again lands on the describe step');
  await p.close();
  console.log('PASS build job lost restart');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
