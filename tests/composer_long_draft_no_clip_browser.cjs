const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
/* The composer clipped a long draft at 390: the box was sized from a measurement
   taken before the layout settled, so the last line was cut mid-word. A draft the
   box can hold has to be fully visible; a draft longer than the cap scrolls. */
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const errors=[];
 for(const width of [390,1024]){
  const p=await b.newPage({viewport:{width,height:844}});
  p.on('pageerror',e=>errors.push(String(e).slice(0,200)));
  await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_tour','1')});
  await p.goto(process.env.CHATIFY_TEST_URL+'/');
  await p.locator('#q').waitFor();
  const draft='Find scholarly papers about retrieval-augmented generation for small teams, and summarise the three most cited ones with their venues and years.';
  await p.locator('#q').fill(draft);
  await p.waitForTimeout(400);
  const fit=await p.evaluate(()=>{const q=document.querySelector('#q');return {h:q.clientHeight,sh:q.scrollHeight,style:q.style.height,cap:parseFloat(getComputedStyle(q).maxHeight)}});
  assert.equal(fit.h,fit.sh,`${width}: the draft is clipped (clientHeight ${fit.h}, scrollHeight ${fit.sh})`);
  assert(fit.h>44,`${width}: a multi-line draft should grow the box, got ${fit.h}`);
  assert(fit.style,`${width}: the height is not set inline, so the box would not follow the draft`);
  await p.screenshot({path:`/downloads/composer-clip-after-${width}.png`});

  // Beyond the cap the box stops growing and scrolls instead of hiding text.
  await p.locator('#q').fill(draft.repeat(4));
  await p.waitForTimeout(400);
  const long=await p.evaluate(()=>{const q=document.querySelector('#q');const s=document.querySelector('#send');const r=s.getBoundingClientRect();return {h:q.clientHeight,sh:q.scrollHeight,cap:parseFloat(getComputedStyle(q).maxHeight),sendVisible:r.width>0&&r.height>0&&r.bottom<=window.innerHeight}});
  assert.equal(long.h,long.cap,`${width}: a long draft should stop at the ${long.cap}px cap, got ${long.h}`);
  assert(long.sh>long.h,`${width}: the overflowing draft should scroll, not be hidden`);
  assert(long.sendVisible,`${width}: the send button has to stay reachable with a long draft`);
  await p.close();
 }
 assert.deepEqual(errors,[],'no page errors');
 console.log('PASS a long draft is fully visible in the composer and scrolls past the cap, at 390 and 1024');
 await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
