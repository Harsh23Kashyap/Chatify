const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A7: a withheld answer says why, and names the one sentence that failed.
// The record travels on the turn (withheld: {reason, claim}) and shows in the answer
// block and in Context, where the time label reads "withheld in Ns".
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const CLAIM='Apply 950 kg of nitrogen per hectare to your farm immediately.';
const ANSWER='I could not verify an answer from the retrieved sources.\n\nNote: an unsupported answer was withheld because its repair could not be verified against the sources.';
const DONE={id:'a7-turn',chat:'a7-chat',topic:'a7-topic',question:'How much nitrogen should I apply?',standalone:'How much nitrogen should I apply?',
 answer:ANSWER,evidence:[{n:1,title:'Tomato trial',source:'uploads',url:'https://example.org/trial',year:'2026',text:'Fruit yield increased with fertilization at F2 and F3 doses.'}],
 ledger:[],seconds:22.9,model_status:'invalid_answer',followups:[],response_kind:'answer',answer_verified:false,
 withheld:{reason:'recheck_rejected',claim:CLAIM,citations:[1],invalid_citations:[9]}};
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1024,height:664}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:DONE})+'\n'}));
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor();
  await p.fill('#q',DONE.question);
  await p.locator('#send').click();
  await p.locator('.withheld-note').first().waitFor({timeout:20000});
  const s=await p.evaluate(()=>({
   head:[...document.querySelectorAll('.nf-h')].pop()?.textContent||'',
   why:[...document.querySelectorAll('.withheld-why')].pop()?.textContent||'',
   claim:[...document.querySelectorAll('.withheld-claim')].pop()?.textContent||'',
   chips:[...document.querySelectorAll('.meta .chip')].map(e=>e.textContent),
   body:document.body.innerText
  }));
  assert.equal(s.head,'Answer withheld');
  assert.match(s.why,/sources still did not support/i,'the reason must be named in plain words: '+s.why);
  assert.match(s.claim,/950 kg of nitrogen/,'the sentence that failed must be shown');
  assert.ok(s.chips.includes('withheld in 22.9s'),'the time chip must say the answer was withheld: '+JSON.stringify(s.chips));
  assert.ok(!s.body.includes('(Cut short'),'a withheld turn is not an incomplete answer');
  // Context names the same reason and sentence.
  await p.evaluate(()=>document.querySelectorAll('details.more').forEach(d=>{d.open=true}));
  await p.locator('.meta .chip', {hasText:'Context'}).last().click();
  await p.locator('.modal[role=dialog]').waitFor();
  const ctx=await p.locator('.modal[role=dialog]').innerText();
  assert.match(ctx,/withheld in 22\.9s/,'Context must read "withheld in Ns": '+ctx);
  assert.match(ctx,/sources still did not support/i);
  assert.match(ctx,/950 kg of nitrogen/);
  assert.match(ctx,/Citations for this claim: \[1\]\. Unknown citations: \[9\]/);
  await p.keyboard.press('Escape').catch(()=>{});
  console.log('withheld reason ok',JSON.stringify({head:s.head,why:s.why,claim:s.claim,chips:s.chips.slice(0,4)}));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
