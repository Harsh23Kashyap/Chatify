const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1280,height:900}});
await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-model');
await p.waitForFunction(()=>!!window.CCSettingsSimple?.state()?.names);
await p.waitForSelector('[data-workspace-field="provider.timeout"]',{state:'attached',timeout:10000});
assert.equal(await p.locator('[data-workspace-field="provider.max_output_tokens"]').count(),0,'no duplicate Max Output Tokens field');
const before=await p.locator('#outputLimit').inputValue();
const target=before==='4096'?'4097':'4096';
await p.locator('#outputLimit').click();
await p.keyboard.press('Control+A');await p.keyboard.type(target);
assert.match(await p.locator('#answerDirty').innerText(),/Unsaved answer changes/);
const box=await p.locator('#apply').boundingBox();assert.ok(box,'Apply visible');
await p.mouse.click(box.x+box.width/2,box.y+box.height/2);
await p.waitForFunction(()=>/Applied|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
const saved=await p.evaluate(async()=>((await (await fetch('/api/settings')).json()).settings).max_output_tokens);
assert.equal(String(saved),target,'one click while field focused saved');
// Additional fields: editing min_score must flag its own save scope; Apply saves only
// answer settings and the provider timeout among these fields, not min_score.
const minScore=p.locator('[data-workspace-field="retrieval.min_score"]');
await minScore.evaluate(el=>{el.closest('details').open=true});
await minScore.fill('0.5');
await p.waitForFunction(()=>[...document.querySelectorAll('.workspace-fields-dirty')].some(n=>/Unsaved additional-field changes/.test(n.textContent)),{timeout:5000});
const inlineSave=p.locator('details.workspace-fields:has([data-workspace-field="retrieval.min_score"]) > .workspace-fields-inline-save');assert.equal(await inlineSave.count(),1,'one inline save in the min_score group');assert.ok(await inlineSave.isVisible(),'inline additional-fields save is visible with the fields');
// restore output limit
await p.locator('#outputLimit').click();await p.keyboard.press('Control+A');await p.keyboard.type(before);
const box2=await p.locator('#apply').boundingBox();await p.mouse.click(box2.x+box2.width/2,box2.y+box2.height/2);
await p.waitForFunction(()=>/Applied|saved/i.test(document.querySelector('#msg')?.textContent||''),{timeout:10000});
await b.close();console.log('PASS config save reliability: one-click Apply, no duplicate output limit, additional-field dirty scope')})().catch(e=>{console.error(e);process.exit(1)});
