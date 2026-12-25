const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B6: at 250px a long question keeps two readable lines, the row menu is there without
// hover, opens by keyboard and by click, and no row moves when it opens.
const TITLE='What did the reviewers say about the retrieval evaluation harness and its cost?';
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
 for(const size of [{width:1024,height:664},{width:1280,height:900}]){
  const p=await b.newPage({viewport:size});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/chats?*',r=>r.fulfill({json:[{id:'c1',title:TITLE,created:1766000000,pinned:false},{id:'c2',title:'Short one',created:1766000100,pinned:false}]}));
  await p.route('**/api/chats',r=>r.fulfill({json:[{id:'c1',title:TITLE,created:1766000000,pinned:false},{id:'c2',title:'Short one',created:1766000100,pinned:false}]}));
  await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:''}));
  await p.goto(process.env.CHATIFY_TEST_URL+'/');
  const row=p.locator('#list .item').first();
  await row.waitFor();
  await p.waitForTimeout(300);
  const got=await p.evaluate(()=>{
    const rows=[...document.querySelectorAll('#list .item')];
    const row=rows[0], t=row.querySelector('.t'), more=row.querySelector('.history-more');
    const visibleChars=(el)=>{const r=el.getBoundingClientRect();const node=el.firstChild;if(!node)return 0;let n=0;for(let i=1;i<=node.textContent.length;i++){const range=document.createRange();range.setStart(node,0);range.setEnd(node,i);const rects=[...range.getClientRects()];const last=rects[rects.length-1];if(last&&last.bottom<=r.bottom+1.5)n=i;else break;}return n};
    const lh=parseFloat(getComputedStyle(t).lineHeight);
    const cs=getComputedStyle(t);const rc=getComputedStyle(row);return {dbg:{display:cs.display,ws:cs.whiteSpace,h:Math.round(t.getBoundingClientRect().height),w:Math.round(t.getBoundingClientRect().width),rowW:Math.round(row.getBoundingClientRect().width),cols:rc.gridTemplateColumns,rowDisplay:rc.display,padR:rc.paddingRight,listW:Math.round(document.querySelector('#list').getBoundingClientRect().width)},side:Math.round(document.querySelector('.side').getBoundingClientRect().width),
      lines:Math.round(t.getBoundingClientRect().height/lh), chars:visibleChars(t), full:t.textContent.length,
      tooltip:row.getAttribute('title'), label:row.getAttribute('aria-label'),
      moreVisible:!!more&&more.offsetParent!==null, moreOpacity:more?getComputedStyle(more.closest('.acts')).opacity:null,
      rowRects:rows.map(r=>{const b=r.getBoundingClientRect();return [Math.round(b.top),Math.round(b.height)]})};
  });
  assert.ok(got.chars>=40,'at '+size.width+': a long title shows at least 40 characters, got '+got.chars+' of '+got.full);
  assert.equal(got.lines,2,'the title takes two lines, got '+got.lines);
  assert.equal(got.tooltip,TITLE,'the row keeps the full title as its tooltip');
  assert.ok(got.label&&got.label.includes(TITLE),'the row accessible name carries the full title');
  assert.ok(got.moreVisible,'the row menu button is visible without hover');
  assert.ok(parseFloat(got.moreOpacity)>0,'the row menu button is not fully transparent at rest');
  // keyboard opens it
  await p.locator('#list .item .history-more').first().focus();
  await p.keyboard.press('Enter');
  await p.waitForTimeout(200);
  const kb=await p.evaluate(()=>({open:!!document.querySelector('.history-menu'),items:[...document.querySelectorAll('.history-menu button')].map(b=>b.textContent.trim())}));
  assert.ok(kb.open,'the row menu opens from the keyboard');
  assert.deepEqual(kb.items,['Pin','Rename','Delete'],'the menu offers pin, rename and delete');
  const after=await p.evaluate(()=>[...document.querySelectorAll('#list .item')].map(r=>{const b=r.getBoundingClientRect();return [Math.round(b.top),Math.round(b.height)]}));
  assert.deepEqual(after,got.rowRects,'opening the menu moves no row');
  // click closes, click opens again
  await p.keyboard.press('Escape');
  await p.waitForTimeout(150);
  await p.locator('#list .item .history-more').first().click();
  await p.waitForTimeout(200);
  assert.ok(await p.evaluate(()=>!!document.querySelector('.history-menu')),'the row menu opens by click');
  await p.close();
 }
 console.log('PASS sidebar keeps a two-line title and a reachable row menu at 1024x664 and 1280x900');
 await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
