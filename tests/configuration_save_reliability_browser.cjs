const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
// A11: typing in Answer output limit must not move Apply. The unsaved line and the
// test-connection status both keep a fixed slot, so the button geometry before typing
// is the geometry after typing, in simple and advanced, and one click at that spot
// while the field is still focused saves. Space on the focused button saves too.
const docBox=p=>p.evaluate(()=>{const r=document.querySelector('#apply').getBoundingClientRect();return{x:r.x,y:r.y+scrollY,width:r.width,height:r.height}});
const savedLimit=p=>p.evaluate(async()=>String(((await (await fetch('/api/settings')).json()).settings).max_output_tokens));
for(const mode of ['simple','advanced']){
const p=await b.newPage({viewport:{width:1280,height:900}});
await p.addInitScript(m=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2',m)},mode);
await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-model');
await p.waitForFunction(()=>!!window.CCSettingsSimple?.state()?.names);
await p.waitForSelector('[data-workspace-field="provider.timeout"]',{state:'attached',timeout:10000});
await p.waitForTimeout(1800);
assert.equal(await p.locator('[data-workspace-field="provider.max_output_tokens"]').count(),0,'no duplicate Max Output Tokens field');
const before=await p.locator('#outputLimit').inputValue();
const target=before==='4096'?'4097':'4096';
await p.locator('#outputLimit').click();
const boxBefore=await docBox(p);
await p.keyboard.press(process.platform==='darwin'?'Meta+A':'Control+A');await p.keyboard.type(target);
assert.match(await p.locator('#answerDirty').innerText(),/Unsaved answer changes/);
const boxAfter=await docBox(p);
assert.deepEqual(boxAfter,boxBefore,mode+': Apply geometry identical before and after typing');
await p.evaluate(()=>{document.querySelector('#msg').textContent=''});
await p.locator('#apply').scrollIntoViewIfNeeded();
const box=await p.locator('#apply').boundingBox();assert.ok(box,'Apply visible');
await p.mouse.click(box.x+box.width/2,box.y+box.height/2);
await p.waitForFunction(()=>/Applied|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
assert.equal(await savedLimit(p),target,mode+': one click while field focused saved');
if(mode==='advanced'){
// Additional fields: editing min_score must flag its own save scope; Apply saves only
// answer settings and the provider timeout among these fields, not min_score.
const minScore=p.locator('[data-workspace-field="retrieval.min_score"]');
await minScore.evaluate(el=>{el.closest('details').open=true});
await minScore.fill('0.5');
await p.waitForFunction(()=>[...document.querySelectorAll('.workspace-fields-dirty')].some(n=>/Unsaved additional-field changes/.test(n.textContent)),{timeout:5000});
const inlineSave=p.locator('details.workspace-fields:has([data-workspace-field="retrieval.min_score"]) > .workspace-fields-inline-save');assert.equal(await inlineSave.count(),1,'one inline save in the min_score group');assert.ok(await inlineSave.isVisible(),'inline additional-fields save is visible with the fields');
}
// restore output limit with Space on the focused Apply button
await p.locator('#outputLimit').click();await p.keyboard.press(process.platform==='darwin'?'Meta+A':'Control+A');await p.keyboard.type(before);
await p.evaluate(()=>{document.querySelector('#msg').textContent=''});
await p.locator('#apply').focus();await p.keyboard.press('Space');
await p.waitForFunction(()=>/Applied|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
assert.equal(await savedLimit(p),before,mode+': Space activates Apply and restores the limit');
await p.close();
}
await b.close();console.log('PASS config save reliability: Apply geometry fixed while typing, one-click Apply, Space activates, no duplicate output limit, additional-field dirty scope')})().catch(e=>{console.error(e);process.exit(1)});
