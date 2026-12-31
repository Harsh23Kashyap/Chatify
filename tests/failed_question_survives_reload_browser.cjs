const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});p.setDefaultTimeout(12000);p.on('pageerror',e=>console.log('PAGEERROR',e.message));let attempts=0;
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/ask-stream',async route=>{attempts++;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'The model service is unavailable.'})})});
  await p.goto(process.env.CHATIFY_TEST_URL||'http://127.0.0.1:8146/');
  const question='What are the ingredients and amounts for spaghetti carbonara? Put them in a two-column table and cite the source.';
  await p.locator('#q').fill(question);await p.locator('#send').click();
  await p.getByText(/The model service is unavailable/).waitFor();
  assert.equal(await p.locator('#q').inputValue(),question);
  await p.reload();
  console.log('reloaded');
  await p.locator('.failed-question-recovery').waitFor();
  assert.equal(await p.locator('#q').inputValue(),question);
  assert.match(await p.locator('.failed-question-recovery').innerText(),/did not finish.*restored in the composer/s);
  await p.getByRole('button',{name:'Retry question'}).click();
  await p.waitForFunction(()=>document.querySelector('.toast')?.textContent.includes('model service is unavailable'));
  assert.equal(attempts,2,'Retry sends the restored question again');
  assert.equal(await p.locator('#q').inputValue(),question);
  await p.reload();await p.locator('.failed-question-recovery').waitFor();
  await p.locator('.failed-question-recovery button', {hasText:'Dismiss'}).click();
  await p.locator('#tempBtn').click();
  await p.locator('#q').fill('Temporary failed question');await p.locator('#send').click();
  await p.waitForFunction(()=>document.querySelector('.toast')?.textContent.includes('model service is unavailable'));
  assert.equal(await p.evaluate(()=>sessionStorage.getItem('cc_failed_question_v1')),null,'temporary questions are not retained across reloads');
  assert.equal(attempts,3);
  console.log('PASS saved-chat failure and retry survive reload; temporary failure is not persisted');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
