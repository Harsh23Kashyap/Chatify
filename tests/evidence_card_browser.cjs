const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B3: an evidence card is judged at a glance - title with its open control at the end of
// that line, publisher and date on the next, then one complete sentence from the passage.
// A source with no date says so instead of leaving a gap, and no excerpt stops mid-word.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const OUT=process.env.CHATIFY_TEST_OUTPUT||'/tmp';
const PASSAGE='Cedar accepts ZIP and PDF files, and every upload is validated before it is indexed. '+
 'The validation step rejects archives that contain a path outside the archive root, and it rejects symlinks for the same reason. '+
 'Rowan maintains Cedar and documents each change in the release notes so the record of what changed stays readable.';
const EVIDENCE=[
 {n:1,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:PASSAGE},
 {n:2,title:'Fixture B',source:'Feed',url:'https://example.org/cedar-b',text:PASSAGE},
];
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  for (const width of [1280,1024]) {
   const p=await b.newPage({viewport:{width,height:900}});
   await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
   await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{
    id:'b3-turn',chat:'b3-chat',topic:'b3-topic',question:'Which files does Cedar accept?',standalone:'Which files does Cedar accept?',
    answer:'Cedar accepts ZIP and PDF files, and every upload is validated before it is indexed. [1][2]',
    evidence:EVIDENCE,ledger:[],seconds:0.4,model_status:'ok',response_kind:'answer',followups:[]}})+'\n'}));
   await p.goto(BASE+'/');
   await p.locator('#q').waitFor();
   await p.fill('#q','Which files does Cedar accept?');
   await p.locator('#send').click();
   await p.locator('.srcs .s').first().waitFor({timeout:20000});
   // The answer fades in. Measure and shoot the settled page, not a frame mid-fade: at
   // 0.11 opacity the body reads as grey and the screenshot says nothing about contrast.
   await p.waitForFunction(()=>{const a=document.querySelector('.a');return !!a&&parseFloat(getComputedStyle(a).opacity)>0.99},{timeout:8000}).catch(()=>{});
   await p.waitForTimeout(200);
   const settled=await p.evaluate(()=>{const a=document.querySelector('.a');return a?parseFloat(getComputedStyle(a).opacity):null});
   const m=await p.evaluate((passage)=>{
    const cards=[...document.querySelectorAll('.srcs .s')].map((card)=>{
     const st=card.querySelector('.st'), sm=card.querySelector('.sm'), ex=card.querySelector('.source-excerpt'), go=card.querySelector('.go');
     const box=(el)=>el?el.getBoundingClientRect():null;
     const stBox=box(st), goBox=box(go), smBox=box(sm), exBox=box(ex);
     const titleText=(st?.textContent||'').trim();
     return {
      title:titleText, meta:(sm?.textContent||'').trim(), excerpt:(ex?.textContent||'').trim(),
      // The three lines, in the order the card reads.
      order:[stBox&&stBox.top, smBox&&smBox.top, exBox&&exBox.top].map((v)=>v===null?null:Math.round(v)),
      // The open control has to sit on the title's own line, after the title text.
      goInsideTitle:!!(st&&go&&st.contains(go)),
      goOnTitleLine:!!(goBox&&stBox&&goBox.top>=stBox.top-1&&goBox.bottom<=stBox.bottom+1),
      goAfterText:!!(goBox&&stBox&&goBox.left>=stBox.left),
      goAtCardEdge:!!(goBox&&box(card)&&goBox.right>=box(card).right-8),
      // One complete sentence: ends at a sentence stop, or is the whole passage.
      endsSentence:/[.!?]["')\]]?$/.test((ex?.textContent||'').trim())||(ex?.textContent||'').trim()===passage,
      // No mid-word cut: the excerpt's last word must appear as a whole word in the passage.
      lastWordWhole:(()=>{const t=(ex?.textContent||'').trim().replace(/\u2026$/,'').trim();const w=t.split(/\s+/).pop()||'';if(!w)return false;
        return new RegExp('(^|[^\\p{L}\\p{N}])'+w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'([^\\p{L}\\p{N}]|$)','u').test(passage)})(),
     };
    });
    const cs=(el)=>el?{color:getComputedStyle(el).color,opacity:getComputedStyle(el).opacity,cls:el.className}:null;
    const colors={a:cs(document.querySelector('.a')),ex:cs(document.querySelector('.source-excerpt')),st:cs(document.querySelector('.st')),bubble:(document.querySelector('.a')||{}).parentElement?.className};
    return {cards, passage, colors};
   }, PASSAGE);
   assert.equal(m.cards.length,2,'both evidence rows must render a card at '+width);
   for (const c of m.cards) {
    assert.ok(c.title.length>0,'the card must lead with a title: '+JSON.stringify(c));
    assert.ok(c.meta.length>0,'the card must name its publisher and date: '+JSON.stringify(c));
    assert.ok(c.excerpt.length>0,'the card must carry a sentence from the passage: '+JSON.stringify(c));
    const tops=c.order.filter((x)=>x!==null);
    assert.equal(tops.length,3,'the card must have three lines at '+width+': '+JSON.stringify(c.order));
    assert.deepEqual(tops,[...tops].sort((x,y)=>x-y),'title, then publisher and date, then the sentence: '+JSON.stringify(c.order));
    assert.ok(c.goInsideTitle,'the open control must sit inside the title line: '+JSON.stringify(c));
    assert.ok(c.goOnTitleLine,'the open control must not float off the title line: '+JSON.stringify(c));
    assert.ok(c.goAfterText,'the open control must follow the title text: '+JSON.stringify(c));
    assert.ok(!c.goAtCardEdge,'the open control must not be pushed to the card edge: '+JSON.stringify(c));
    assert.ok(c.endsSentence,'the excerpt must be a complete sentence: '+JSON.stringify(c.excerpt));
    assert.ok(c.lastWordWhole,'the excerpt must not stop mid-word: '+JSON.stringify(c.excerpt));
   }
   assert.match(m.cards[0].meta,/2026/,'a dated source shows its year: '+m.cards[0].meta);
   assert.match(m.cards[1].meta,/No date/,'a source with no date says so: '+m.cards[1].meta);
   const links=p.locator('.srcs .linked-evidence > a');
   assert.equal(await links.count(), EVIDENCE.length);
   await p.context().route('https://example.org/**',r=>r.fulfill({body:'fixture'}));
   for (const [i,source] of EVIDENCE.entries()) {
    const [opened]=await Promise.all([p.waitForEvent('popup'),links.nth(i).click()]);
    await opened.waitForLoadState();
    assert.equal(opened.url(), source.url);
    await opened.close();
   }
   await p.screenshot({path:OUT+'/b3-evidence-'+width+'.png',fullPage:true});
   m.colors.settled=settled;
   console.log('COLORS '+width+' '+JSON.stringify(m.colors));
   assert.ok(m.colors.settled===1,'the answer must be fully faded in before it is judged, got opacity '+m.colors.settled);
   console.log('evidence card ok at '+width+': '+JSON.stringify(m.cards.map(c=>({title:c.title,meta:c.meta,excerpt:c.excerpt.slice(0,60)}))));
   await p.close();
  }
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
