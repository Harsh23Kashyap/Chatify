const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// A restored draft must open at its first line. Opening at the end showed a tail
// cut mid-line, which reads as a broken field to whoever comes back to it.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});const p=await b.newPage({viewport:{width:1024,height:664}});const errors=[];p.on('pageerror',e=>errors.push(e.message));
await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.waitForTimeout(900);
await p.evaluate(async()=>{for(const title of ['Caret A','Caret B'])await fetch('/api/chats',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title})})});
await p.reload();await p.waitForTimeout(1000);
const open=async title=>{
  // At 390 the chat list lives in the drawer, so open it first the way a reader would.
  const needsDrawer=await p.evaluate(()=>{const t=document.querySelector('#navToggle');return !!t&&getComputedStyle(t).display!=='none'&&!document.querySelector('#app').classList.contains('menu-open')});
  if(needsDrawer){await p.locator('#navToggle').click();await p.waitForTimeout(300)}
  await p.getByText(title,{exact:false}).first().click();await p.waitForTimeout(700)};
const draft=Array.from({length:12},(_,i)=>'Line '+(i+1)+' of a long unsent draft that a reader typed before deciding what to ask.').join('\n');
await open('Caret A');await p.locator('#q').fill(draft);
const typing=await p.evaluate(()=>{const q=document.getElementById('q');return {scrollTop:q.scrollTop,scrollH:q.scrollHeight,clientH:q.clientHeight}});
assert.ok(typing.scrollH>typing.clientH,'the draft is longer than the box, so the box has to scroll');
await open('Caret B');
assert.equal(await p.locator('#q').inputValue(),'','a draft typed in one saved chat must not appear in another');
await open('Caret A');
assert.equal(await p.locator('#q').inputValue(),draft,'the draft returns to its own chat');
const restored=await p.evaluate(()=>{const q=document.getElementById('q');return {scrollTop:q.scrollTop,selStart:q.selectionStart,selEnd:q.selectionEnd}});
assert.equal(restored.scrollTop,0,'a restored draft opens at its first line, not scrolled to the end');
assert.equal(restored.selStart,0,'the caret sits at the start of a restored draft');
assert.deepEqual(errors,[],'no page errors');
await p.screenshot({path:'/downloads/restored-draft-390.png'});await p.close();await b.close();
console.log('PASS a restored draft opens at its first line with the caret at the start')})().catch(e=>{console.error(e);process.exit(1)});
