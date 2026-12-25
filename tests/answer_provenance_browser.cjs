const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A2: the caveat belongs under the answer, not in front of it.
// Before this change every answer opened with the full "Not independently verified" sentence
// set as body text, so the first line of the product was a warning. The note is now a
// one-line summary below the answer, closed by default, with the full sentence in the DOM
// for screen readers and in every export.
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1280,height:800}});
 await p.goto(process.env.CHATIFY_TEST_URL+'/');
 await p.locator('#q').waitFor();
 await p.fill('#q','How are answers cited?');
 await p.keyboard.press('Enter');
 await p.locator('.bubble.bb .a').first().waitFor({timeout:90000});
 const r=await p.evaluate(()=>{
  const bubble=[...document.querySelectorAll('.bubble.bb')].find(x=>x.querySelector('.answer-provenance'));
  const note=bubble?.querySelector('.answer-provenance');
  const body=bubble?.querySelector('.a');
  const summary=note?.querySelector('summary');
  const described=summary?.getAttribute('aria-describedby');
  const desc=described?document.getElementById(described):null;
  const firstChild=bubble?.firstElementChild?.className||'';
  return {
   found:!!note,
   after_answer:!!(body&&note&&(body.compareDocumentPosition(note)&Node.DOCUMENT_POSITION_FOLLOWING)),
   first_child:firstChild,
   summary_text:(summary?.textContent||'').trim(),
   closed:note?.querySelector('details')?.open===false,
   described_text:(desc?.textContent||'').trim().slice(0,40),
   full_in_dom:(note?.textContent||'').includes('do not prove every claim'),
   summary_height:summary?+summary.getBoundingClientRect().height.toFixed(1):0
  };
 });
 assert.ok(r.found,'the answer must carry a provenance note');
 assert.ok(r.after_answer,'the note must come after the answer text');
 assert.equal(r.first_child.startsWith('a'),true,'the answer text must be the first thing in the bubble, not the caveat');
 assert.equal(r.summary_text,'Not independently verified','the summary must be the short label');
 assert.equal(r.closed,true,'the full caveat must be collapsed by default');
 assert.ok(r.described_text.startsWith('Not independently verified'),'the summary must describe the full sentence');
 assert.ok(r.full_in_dom,'the full caveat must stay in the DOM');
 assert.ok(r.summary_height<=24,'the summary must occupy one line, got '+r.summary_height+'px');
 // The caveat is still reachable and readable when opened.
 await p.locator('.answer-provenance summary').first().focus();
 await p.keyboard.press('Enter');
 const open=await p.evaluate(()=>{
  const d=document.querySelector('.answer-provenance details');
  return {open:d?.open===true,text:(d?.querySelector('p')?.textContent||'')};
 });
 assert.equal(open.open,true,'Enter on the summary must open the caveat');
 assert.ok(open.text.includes('do not prove every claim'),'the opened caveat must show the full sentence');
 console.log('answer provenance ok',JSON.stringify(r));
 await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
