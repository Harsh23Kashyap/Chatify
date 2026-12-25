const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A11, the part that is this patch: the "Unsaved answer changes" line keeps its slot
// from the start, so adding it cannot push Apply down, and the pointerdown hack that
// suppressed focus is gone, so Apply can take focus and one click saves.
// The button still moves on the first edit for a different reason: the simple view
// compacts its help text after a change. That is a separate behaviour and is not changed
// here, so this case does not claim the whole box is stable.
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});
  await p.addInitScript(()=>localStorage.setItem('cc_cfg_tour_v1','1'));
  await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-model');
  await p.waitForFunction(()=>!!window.CCSettingsSimple?.state()?.names);
  const slot=async()=>p.locator('#answerDirty').evaluate(e=>{const r=e.getBoundingClientRect();return {h:Math.round(r.height),display:getComputedStyle(e).display}});
  const before=await slot();
  assert.ok(before.h>0,'the unsaved-changes line must hold its slot before anything is typed: '+JSON.stringify(before));
  assert.equal(before.display,'block');
  const value=await p.locator('#outputLimit').inputValue();
  const target=value==='4096'?'2048':'4096';
  await p.locator('#outputLimit').evaluate((el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))},target);
  const after=await slot();
  assert.equal(after.h,before.h,'the line keeps its height when it becomes visible: '+JSON.stringify({before,after}));
  assert.match(await p.locator('#answerDirty').innerText(),/Unsaved answer changes/);
  // No pointerdown suppression: Apply can take focus, and one click saves.
  await p.locator('#apply').focus();
  assert.ok(await p.locator('#apply').evaluate(e=>e.matches(':focus')),'Apply takes focus; the pointerdown hack is gone');
  await p.locator('#apply').click();
  await p.waitForFunction(()=>/Applied|Saved|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
  const saved=await p.evaluate(async()=>((await (await fetch('/api/settings')).json()).settings).max_output_tokens);
  assert.equal(String(saved),target,'one click saved the new limit');
  await p.locator('#outputLimit').evaluate((el,v)=>{el.value=v;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}))},value);
  await p.locator('#apply').click();
  await p.waitForFunction(()=>/Applied|Saved|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
  await p.reload();await p.waitForFunction(()=>!!window.CCSettingsSimple?.state()?.names);
  await p.waitForFunction((v)=>document.querySelector('#outputLimit')?.value===v,value,{timeout:10000});
  console.log('settings apply slot ok',JSON.stringify({slot:before,oneClickSaved:target,restored:value,focusable:true}));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
