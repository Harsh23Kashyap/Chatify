const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{
  const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
  const p=await b.newPage({viewport:{width:1280,height:900}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_cfg_tour_v1','1')}catch(e){}});
  await p.goto(process.env.CHATIFY_TEST_URL+'/build.html#versions');
  await p.waitForSelector('#buildYourApp',{state:'attached',timeout:20000});
  await p.waitForTimeout(800);
  assert.equal(await p.locator('#buildYourApp').isVisible(),true,'the versions link must open the step that holds the Versions list, not step 1');
  assert.equal(await p.locator('#buildDescribe').isVisible(),false,'step 1 must not be the landing step for a versions link');
  const block=p.locator('#versions');
  assert.equal(await block.isVisible(),true,'the Versions block must exist and be visible');
  const box=await block.boundingBox();
  assert.ok(box&&box.y>=-2&&box.y<900,'the Versions block must be scrolled into view, not left below the fold');
  assert.match(await block.innerText(),/shared demo keeps no history/i,'the promise must say where history is kept and where it is not');
  await p.close();
  console.log('PASS Versions deep link opens the list and the promise matches what is kept');
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
