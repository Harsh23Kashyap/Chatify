const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1024,height:664}});
await p.addInitScript(()=>{localStorage.setItem('cc_tour','1');localStorage.setItem('cc_cfg_tour_v1','1')});
await p.goto(process.env.CHATIFY_TEST_URL+'/');
await p.locator('#q').waitFor();
// Splash label: a gallery-style card link must not concatenate title/description/tags.
const label=await p.evaluate(()=>{const a=document.createElement('a');a.href='/formulaone/';a.innerHTML='<span class="g-name">Formula One Chat</span><span class="g-tag">Explore Formula 1</span><span class="g-tags"><i>F1</i></span>';document.body.append(a);const out=window.CCLoading.labelFor(a);window.CCLoading.leave(a);return out});
assert.equal(label,'Formula One Chat');
assert.equal(await p.locator('.cc-veil .cc-veil-text').innerText(),'Opening Formula One Chat…');
await p.evaluate(()=>window.CCLoading.ready());
// Replay guide step 2 (answer depth): visible highlight on the custom-select button, card not covering it.
await p.locator('#chatGuide').click();
await p.locator('.cc-tour-next').click();
await p.waitForFunction(()=>document.querySelector('.cc-tour h2')?.textContent==='Choose answer depth');
const geom=await p.evaluate(()=>{const f=document.querySelector('.cc-tour-focus').getBoundingClientRect();const btn=document.querySelector('#style').closest('.cs').querySelector('.cs-btn').getBoundingClientRect();const d=document.querySelector('.cc-tour').getBoundingClientRect();const cx=btn.left+btn.width/2,cy=btn.top+btn.height/2;return{focusVisible:f.width>0&&f.height>0,focusOnButton:Math.abs(f.left-btn.left)<3&&Math.abs(f.top-btn.top)<3,cardCoversButton:cx>d.left&&cx<d.right&&cy>d.top&&cy<d.bottom}});
assert(geom.focusVisible&&geom.focusOnButton,'depth step highlight must sit on the visible depth control: '+JSON.stringify(geom));
assert(!geom.cardCoversButton,'tour card must not cover the depth control');
await p.locator('.cc-tour-skip').click();
// Run locally at 430px: copy affordance on every snippet, no clipped horizontal scroll.
await p.setViewportSize({width:430,height:800});
await p.goto(process.env.CHATIFY_TEST_URL+'/run-locally.html');
assert.equal(await p.locator('.rl-copy').count(),4);
assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'run-locally must not clip at 430px');
// About: plain import label after expanding the feature index.
await p.setViewportSize({width:1024,height:664});
await p.goto(process.env.CHATIFY_TEST_URL+'/about.html');
await p.locator('#feature-goal-build-share').click();
await p.getByRole('tab',{name:'Import an app (ZIP/YAML)'}).waitFor();
assert.equal(await p.getByText('Drop in a Nerd').count(),0);
await b.close();console.log('PASS onboardingQuickWins splashLabel tourDepthHighlight runLocallyCopy430 aboutImportLabel')})().catch(e=>{console.error(e);process.exit(1)});
