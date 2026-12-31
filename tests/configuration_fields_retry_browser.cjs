const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});let calls=0;
  await p.addInitScript(()=>{localStorage.setItem('cc_cfg_tour_v1','1');localStorage.setItem('cc_cfg_mode_v2','advanced')});
  await p.route('**/api/configuration-state',async r=>{calls++;if(calls===1)return r.fulfill({status:503,json:{error:'Fixture temporary load failure.'}});return r.continue()});
  await p.goto((process.env.CHATIFY_TEST_URL||'http://127.0.0.1:8146')+'/settings.html#sec-finish');
  await p.getByRole('alert').filter({hasText:'Fixture temporary load failure.'}).waitFor();
  const retry=p.getByRole('button',{name:'Retry loading fields',exact:true});assert(await retry.isVisible());
  await retry.click();
  await p.waitForFunction(()=>!document.querySelector('.workspace-fields-error'));
  assert(calls>=2,'retry makes a new configuration-state request');
  await p.locator('.workspace-fields-save').waitFor();
  console.log('PASS configuration extension exposes a working retry after a temporary load failure');
  await p.close();
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
