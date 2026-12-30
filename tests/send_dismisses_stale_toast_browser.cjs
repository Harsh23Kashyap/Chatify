const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});let entered=false;
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/ask-stream',async()=>{entered=true;await new Promise(()=>{});});
  await p.goto(process.env.CHATIFY_TEST_URL||'http://127.0.0.1:8146/');
  await p.evaluate(()=>{const t=document.createElement('div');t.className='toast';t.textContent='Stopped. Retry';t.dismissNotice=()=>t.remove();document.body.append(t)});
  await p.locator('#q').fill('Table toast regression fixture');await p.locator('#send').click();
  await p.waitForFunction(()=>document.querySelector('#pipelineStatus')?.dataset.state==='working');
  await p.waitForFunction(()=>document.querySelector('.toast')===null);
  assert(entered,'the request entered its active state');
  console.log('PASS a stale action/status toast closes when the next request starts');
  await p.close();
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
