const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A6: a passages-only app answers with records, never with a written answer.
// The composer must say what the button does instead of promising an answer it will
// not produce. The config view carries preview_only; the page relabels Send.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1024,height:664}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await p.route('**/api/config',async r=>{
   const res=await r.fetch();
   const cfg=await res.json();
   cfg.preview_only=true;
   await r.fulfill({status:200,contentType:'application/json',body:JSON.stringify(cfg)});
  });
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor({timeout:20000});
  const s=await p.evaluate(()=>({
   send:document.getElementById('send').getAttribute('aria-label'),
   title:document.getElementById('send').title,
   q:document.getElementById('q').getAttribute('aria-label'),
   placeholder:document.getElementById('q').getAttribute('placeholder')
  }));
  assert.equal(s.send,'Search records','the composer button must say what it does in a records-only app');
  assert.match(s.title,/records/i);
  assert.match(s.q,/Search records/i);
  assert.match(s.placeholder,/records/i);
  // The same page with a normal app keeps the ordinary wording.
  const q=await b.newPage({viewport:{width:1024,height:664}});
  await q.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await q.goto(BASE+'/');
  await q.locator('#q').waitFor({timeout:20000});
  const plain=await q.evaluate(()=>({send:document.getElementById('send').getAttribute('aria-label'),placeholder:document.getElementById('q').getAttribute('placeholder')}));
  assert.equal(plain.send,'Send','an answering app keeps the Send wording');
  assert.match(plain.placeholder,/Ask a question/i);
  await q.close();
  console.log('preview-only composer ok',JSON.stringify({records:s,answering:plain}));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
