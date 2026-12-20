const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// The Details menu must never sit on top of the recovery links under a no-evidence
// answer: at a short viewport (1024 x 664, the height the review used) it used to
// open upward straight over them.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
  const p=await b.newPage({viewport:{width:1024,height:664}});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
  await p.route('**/api/ask-stream',r=>{
    const t={id:'overlap-1',chat:'fixture',question:'What is the capital of France?',answer:'I could not find evidence for that in the configured sources. Upload a relevant document, or try different search terms.',evidence:[],ledger:[],followups:[],model_status:'ok',response_kind:'answer',answer_verified:false};
    return r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:t})+'\n'});
  });
  await p.goto(process.env.CHATIFY_TEST_URL+'/');
  await p.locator('#q').fill('What is the capital of France?');
  await p.locator('#send').click();
  const tips=p.locator('.nf-tips .tip');await tips.first().waitFor();
  const details=p.locator('details.more').last();
  await details.locator('summary').click();
  const box=details.locator('.more-box');await box.waitFor();
  // The toggle handler positions the menu; wait for that, not just for the element.
  await p.waitForFunction(()=>{const b=document.querySelector('details.more[open] .more-box');return !!b&&(b.classList.contains('inline')||b.getAttribute('style'))});
  await p.waitForTimeout(400);
  const geo=await p.evaluate(()=>{
    const r=e=>{const b=e.getBoundingClientRect();return{top:b.top,bottom:b.bottom,left:b.left,right:b.right}};
    const menu=document.querySelector('details.more[open] .more-box');
    const tips=[...document.querySelectorAll('.nf-tips .tip')];
    const overlap=(a,c)=>!(a.bottom<=c.top||c.bottom<=a.top||a.right<=c.left||c.right<=a.left);
    const m=r(menu);
    return {menu:m,inline:menu.classList.contains('inline'),tips:tips.map(t=>{const g=r(t),x=g.left+8,y=(g.top+g.bottom)/2,el=document.elementFromPoint(x,y);return {rect:g,overlaps:overlap(m,g),hitIsTip:!!(el&&el.closest&&el.closest('.tip')),hit:el?(el.tagName+'.'+(el.className||'')+' '+(el.textContent||'').trim().slice(0,60)):null}})};
  });
  // Let the placement settle, then capture before the assertions so a failing
  // run still leaves the evidence.
  await p.waitForTimeout(300);
  await p.screenshot({path:'/downloads/chatify-details-menu-1024.png'});
  for(const t of geo.tips){
    assert.equal(t.overlaps,false,'Details menu overlaps a recovery link at 1024x664: '+JSON.stringify({menu:geo.menu,tip:t.rect,inline:geo.inline}));
    assert.equal(t.hitIsTip,true,'recovery link is not the topmost element at its own left edge; hit='+t.hit+' rect='+JSON.stringify(t.rect));
  }
  console.log('PASS Details menu clears the recovery links at 1024x664'+(geo.inline?' (opened in the flow of the answer)':''));
  await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
