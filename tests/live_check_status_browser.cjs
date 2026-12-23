const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 for(const width of [320,1280]){
  const p=await b.newPage({viewport:{width,height:900}});
  await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
  // Pin the sources and their enabled state so the case does not depend on the fixture app's config.
  await p.route('**/api/websearch/status',async r=>{const res=await r.fetch();const j=await res.json();j.catalog=[...new Set([...(j.catalog||[]),'wikipedia','arxiv'])];await r.fulfill({json:j})});
  await p.route('**/api/workspace/status',async r=>{const res=await r.fetch();const j=await res.json();j.last_live={at:Math.floor(Date.now()/1000)-3600,results:[{item:'wikipedia',ok:true,count:5,example_title:'Solar System',example_excerpt:'The Solar System is gravitationally bound to the Sun.',example_chars:900},{item:'arxiv',ok:false,message:'Request failed'}]};await r.fulfill({json:j})});
  await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-search');
  await p.waitForFunction(()=>document.querySelector('.source-key-card[data-source-provider=wikipedia]'),null,{timeout:15000});
  const cards=await p.evaluate(()=>Object.fromEntries([...document.querySelectorAll('.source-key-card')].map(n=>[n.dataset.sourceProvider,(n.innerText||'').replace(/\s+/g,' ')])));
  assert.match(cards.wikipedia||'',/Live check .*: 5 passages returned/,'checked source shows its last live result');
  assert.doesNotMatch(cards.wikipedia||'',/Enabled\. Not tested/,'checked source no longer claims it was never tested');
  assert.match(cards.arxiv||'',/Live check .*: needs attention/,'failed source shows needs attention');
  await p.locator('.source-key-card[data-source-provider=wikipedia]').scrollIntoViewIfNeeded();
  await p.screenshot({path:'/downloads/cc-live-check-status-'+width+'.png'});
  await p.close();
 }
 await b.close();
 console.log('PASS live-check result carried to the Sources card: passage count for a completed check, needs attention for a failed one, no stale "Enabled. Not tested"');
})().catch(e=>{console.error(e);process.exit(1)});
