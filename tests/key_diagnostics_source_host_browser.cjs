const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Saving a source key used to drop the automatic diagnosis into the model section and
// scroll the reader away from the card they had just used (26 Dec). The panel belongs
// with the thing that was saved.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1280,height:950},reducedMotion:'reduce'});const errors=[];p.on('pageerror',e=>errors.push(e.message));
await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
await p.route('**/api/websearch/status',r=>r.fulfill({json:{source:{on:false,providers:[]},catalog:[],providers:['tavily','brave'].map(id=>({id,has_key:false})),catalog_keys:{}}}));
await p.route('**/api/websearch/key',r=>r.fulfill({json:{has_key:true,diagnostics:{rows:[{item:'Tavily',state:'ready',detail:'Key saved on this server.'}]}}}));
await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-search');
await p.waitForFunction(()=>document.querySelectorAll('#sec-search .source-key-card').length>=1);
await p.waitForTimeout(400);
// The card sits inside a collapsed settings section; drive its own controls directly so
// the case tests the save wiring rather than the section's disclosure state.
const saved=await p.evaluate(()=>{
  const card=document.querySelector('.source-key-card[data-source-provider=tavily]');
  if(!card)return 'no-card';
  const input=card.querySelector('input[type=password]');
  const btn=[...card.querySelectorAll('button')].find(b=>b.textContent.trim()==='Save key');
  if(!input||!btn)return 'no-controls';
  input.value='fixture-key-not-real';
  btn.click();
  return 'clicked';
});
assert.equal(saved,'clicked','the source card exposes a key field and a save action');
await p.locator('.key-diagnostics').first().waitFor({timeout:10000});
const placement=await p.evaluate(()=>{
  const panel=document.querySelector('.key-diagnostics');
  const card=panel?panel.closest('.source-key-card'):null;
  const model=document.getElementById('sec-model');
  return {inCard:!!card,provider:card?card.dataset.sourceProvider:'',inModel:!!(model&&model.contains(panel)),text:panel?(panel.textContent||'').slice(0,200):''};
});
assert.equal(placement.inCard,true,'the diagnosis lands inside the source card that was saved');
assert.equal(placement.provider,'tavily','and inside the right card');
assert.equal(placement.inModel,false,'it must not land in the model section');
assert.match(placement.text,/Setup checked automatically/,'the panel still says what it checked');
assert.deepEqual(errors,[],'no page errors');
await p.screenshot({path:'/downloads/key-diagnostics-source-card.png'});await p.close();await b.close();
console.log('PASS a saved source key diagnoses itself in its own card, not in the model section')})().catch(e=>{console.error(e);process.exit(1)});
