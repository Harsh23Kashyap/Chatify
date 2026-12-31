const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const assert=require('node:assert/strict');

(async()=>{
  const browser=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
  const page=await browser.newPage({viewport:{width:1280,height:800}});
  await page.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await page.goto(process.env.CHATIFY_TEST_URL+'/');
  await page.locator('#q').waitFor();
  const saved=await page.evaluate(async()=>{
    const uploadResponse=await fetch('/api/uploads',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'search-note.md',text:'The Orchid calibration phrase is violet lantern cadence.'})});
    if(!uploadResponse.ok)throw new Error('fixture upload failed '+uploadResponse.status);
    const upload=await uploadResponse.json();
    const chatResponse=await fetch('/api/chats',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:'Orchid notes'})});
    if(!chatResponse.ok)throw new Error('fixture chat failed '+chatResponse.status);
    const chat=await chatResponse.json();
    const answerResponse=await fetch('/api/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({chat:chat.id,question:'What is the Orchid calibration phrase?',style:'quick',scope:{source:'uploads',document:upload.name,id:upload.id}})});
    if(!answerResponse.ok)throw new Error('fixture answer failed '+answerResponse.status);
    return {upload,chat,answer:await answerResponse.json()};
  });
  assert.match(saved.answer.answer,/violet lantern cadence/i,'the saved answer contains the phrase the reader will search for');
  const serverMatches=await page.evaluate(async()=>{const r=await fetch('/api/chats?q='+encodeURIComponent('violet lantern cadence'));return r.json()});
  assert(serverMatches.some(row=>row.id===saved.chat.id),'server history search matches saved answer text');
  await page.locator('#search').fill('violet lantern cadence');
  await page.getByRole('button',{name:'Open chat: Orchid notes',exact:true}).waitFor();
  assert.equal(await page.locator('#search').getAttribute('aria-label'),'Search chat titles, questions, and answers');
  await browser.close();
  console.log('PASS real saved answer is found through the history search API and chat list');
})().catch(error=>{console.error(error);process.exit(1)});
