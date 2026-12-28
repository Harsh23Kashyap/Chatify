const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B2: the citation is typeset into the sentence, not a chip. No fill, no border, accent
// colour, an underline only on hover, a 24px touch target that does not change its visual
// size, and repeats of the same source inside one sentence collapse to one marker.
// The bracket text stays: it is what gets copied, exported and read out.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const ANSWER='Cedar accepts ZIP files [1]. Rowan maintains Cedar [2] and documents every upload [2]. More details [2][2].';
const EVIDENCE=[{n:1,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:'Cedar accepts ZIP and PDF files.'},
                {n:2,title:'Fixture B',source:'Feed',url:'https://example.org/rowan',year:'2026',text:'Rowan maintains Cedar.'}];
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{
   id:'b2-turn',chat:'b2-chat',topic:'b2-topic',question:'Which files does Cedar accept?',standalone:'Which files does Cedar accept?',
   answer:ANSWER,evidence:EVIDENCE,ledger:[],seconds:0.4,model_status:'ok',followups:[],response_kind:'answer'}})+'\n'}));
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor();
  await p.fill('#q','Which files does Cedar accept?');
  await p.locator('#send').click();
  await p.locator('.a .cite').first().waitFor({timeout:20000});
  // Wait for every stylesheet to have its rules before reading a computed style: the
  // page keeps loading designsystem/product/motion css after the first paint, and reading
  // colour in between returns the unstyled button colour. This is a load-order wait, not
  // a retry of the assertion.
  await p.waitForFunction(()=>{
   const sheets=[...document.styleSheets];
   if(!sheets.length) return false;
   const ready=sheets.every(s=>{try{return s.cssRules.length>0}catch(e){return true}});
   const cite=document.querySelector('.a .cite');
   return ready && !!cite && getComputedStyle(cite).color!=='rgb(0, 0, 0)';
  },{timeout:20000});
  const m=await p.evaluate(()=>{
   const answer=document.querySelector('.a');
   const cites=[...answer.querySelectorAll('.cite')];
   const first=cites[0],cs=getComputedStyle(first);
   const r=first.getBoundingClientRect();
   const hit=(dx,dy)=>{const e=document.elementFromPoint(r.left+r.width/2+dx,r.top+r.height/2+dy);return !!(e&&(e===first||first.contains(e)||e.closest('.cite')===first))};
   const brand=getComputedStyle(document.documentElement).getPropertyValue('--brand').trim();
   return {
    count:cites.length, vertical:cs.verticalAlign, prose:answer.textContent,
    texts:cites.map(c=>c.textContent),
    background:cs.backgroundColor, backgroundImage:cs.backgroundImage, borderWidth:cs.borderTopWidth,
    color:cs.color, ink:getComputedStyle(answer).color, brand,
    hitLeft:hit(-10,0), hitRight:hit(10,0), hitUp:hit(0,-10),
    underline:cs.textDecorationLine,
    pairText:[...answer.querySelectorAll('.cite-pair')].map(x=>x.textContent)
   };
  });
  console.log('measured',JSON.stringify(m));
  assert.equal(m.vertical,'super');
  assert.ok(!m.prose.includes(' .'),'dropping a repeat leaves punctuation tight');
  assert.equal(m.count,3,'a source cited twice in one sentence gets one marker: '+JSON.stringify(m.texts));
  assert.deepEqual(m.texts,['[1]','[2]','[2]'],'the bracket text is kept');
  assert.equal(m.background,'rgba(0, 0, 0, 0)','no fill');
  assert.equal(m.backgroundImage,'none','no fill image');
  assert.equal(m.borderWidth,'0px','no border');
  assert.equal(m.color,m.brand,'the marker takes the app accent colour');
  assert.ok(m.hitLeft&&m.hitRight&&m.hitUp,'the touch target must be at least 24px wide and tall');
  assert.equal(m.underline,'none','the underline appears on hover only');
  assert.deepEqual(m.pairText,['[1].','[2].'],'the marker and its full stop stay one run; the kept repeat is mid-sentence, so it is not a pair');
  await p.locator('.a .cite').first().hover();
  const hovered=await p.locator('.a .cite').first().evaluate(e=>getComputedStyle(e).textDecorationLine);
  assert.match(hovered,/underline/,'hover underlines the marker');
  await p.screenshot({path:(process.env.CHATIFY_TEST_OUTPUT||'/tmp')+'/b2-citation-1280.png'});
  console.log('citation marker ok',JSON.stringify(m));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
