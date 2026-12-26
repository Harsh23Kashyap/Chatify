const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
/* The switch and its adjacent state text have to stay in step, including after the
   auto-save POST lands and the section re-renders. The 19 Dec review saw the switch
   turn gray while the text still read "On"; the sync handler landed on 23 Dec. */
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1024,height:900}});
 const errors=[];p.on('pageerror',e=>errors.push(String(e).slice(0,200)));
 await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
 const state=async(id)=>p.locator('#f-'+id).first().evaluate(n=>{const label=n.closest('label'),span=label.querySelector('span');return {checked:n.checked,text:(span?span.textContent:label.innerText).replace(/\s+/g,' ').trim()}});
 const open=async(id)=>{
  const sec=p.locator('#f-'+id).first();
  await sec.waitFor({state:'attached',timeout:15000});
  await sec.evaluate(n=>{const d=n.closest('details');if(d&&!d.open){d.open=true;d.dispatchEvent(new Event('toggle'))}});
  await p.waitForTimeout(250);
 };
 const setTo=async(id,want)=>{
  const now=await state(id);
  if(now.checked!==want)await p.locator('#f-'+id).first().evaluate(n=>n.closest('label').click());
  await p.waitForTimeout(300);
 };
 const check=async(id,want,where)=>{
  const now=await state(id);
  assert.equal(now.checked,want,`${id} switch state ${where}: expected ${want?'on':'off'}, got ${now.checked}`);
  assert.equal(now.text,want?'On':'Off',`${id} state text ${where}: expected "${want?'On':'Off'}", got "${now.text}"`);
 };
 const toggles=[['hover_lift','#sec-motion'],['sources_panel','#sec-layout']];
 try{
  for(const [id,hash] of toggles){
   await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html'+hash);
   await open(id);
   await setTo(id,true);
   await p.waitForTimeout(2500); // let the auto-save POST land and any re-render settle
   await check(id,true,'after saving it back on');
   await setTo(id,false);
   await check(id,false,'right after turning it off');
   await p.waitForTimeout(2500); // the settle window the review was looking at
   await check(id,false,'after the auto-save settles');
   await p.reload();
   await open(id);
   await check(id,false,'after a reload, from the saved theme');
   await setTo(id,true);
   await p.waitForTimeout(2500);
   await check(id,true,'after restoring it');
  }
  assert.deepEqual(errors,[],'no page errors');
  await p.screenshot({path:'/downloads/motion-toggle-state-text.png'});
  console.log('PASS the motion and sources switches keep their On/Off state text in step, before and after the save settles');
 } finally { await p.close(); await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
