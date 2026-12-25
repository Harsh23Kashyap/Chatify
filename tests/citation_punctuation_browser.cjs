const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A1: a citation marker followed by punctuation must read as one run.
// Before this change the marker's 4px right padding and 1px margin pushed the full stop
// 5px away ("used [1] ."), and an invisible U+2060 was inserted into the answer text to
// stop a line break there. The fix pairs the marker and the punctuation in one nowrap
// span and removes the joiner.
//
// The case serves its own answer through /api/ask-stream rather than depending on a
// fixture's model: the text is the strict fixture's Cedar turn ("Cedar accepts ZIP
// files [1]."), so the shape is the real one, and the answer still goes through the
// app's own inline() renderer and stylesheet. Nothing about the mock provider changes.
const BASE = process.env.CHATIFY_TEST_URL || process.env.CHATIFY_URL || 'http://127.0.0.1:8145';
const ANSWER = 'Cedar accepts ZIP files [1]. Rowan maintains Cedar, and every upload is validated [2].';
const EVIDENCE = [
 {n:1,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:'Cedar accepts ZIP and PDF files. Cedar files are validated on upload.'},
 {n:2,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:'Rowan maintains Cedar.'}
];
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1024,height:664}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{
   id:'a1-turn',chat:'a1-chat',topic:'a1-topic',question:'Which files does Cedar accept?',standalone:'Which files does Cedar accept?',
   answer:ANSWER,evidence:EVIDENCE,ledger:[],seconds:0.4,model_status:'ok',followups:[],response_kind:'answer'
  }})+'\n'}));
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor();
  await p.fill('#q','Which files does Cedar accept?');
  await p.locator('#send').click();
  await p.locator('.cite-pair').first().waitFor({timeout:20000});
  const r=await p.evaluate(()=>{
   const glyphGap=(btn,punct)=>{
    const g=document.createRange();g.selectNodeContents(btn);
    const gr=g.getBoundingClientRect();
    const q=document.createRange();q.selectNodeContents(punct);
    return q.getBoundingClientRect().left-gr.right;
   };
   const paired=[...document.querySelectorAll('.cite-pair')];
   const answer=document.querySelector('.a');
   return {
    cites:answer?answer.querySelectorAll('.cite').length:0,
    paired:paired.length,
    gaps:paired.map(x=>glyphGap(x.querySelector('.cite'),x.lastChild)).filter(Number.isFinite),
    texts:paired.slice(0,3).map(x=>x.textContent),
    joiner:(answer?.textContent||'').includes('\u2060')
   };
  });
  assert.ok(r.cites>0,'the answer must contain citations');
  assert.ok(r.paired>0,'a marker followed by punctuation must render as one run');
  assert.ok(r.gaps.length>0&&r.gaps.every(g=>g<=2),'the full stop must sit against the marker, got '+JSON.stringify(r.gaps));
  assert.ok(r.texts.every(t=>/^\[\d+\][.,;:!?)]$/.test(t)),'each pair must read as a marker plus its punctuation: '+JSON.stringify(r.texts));
  assert.ok(!r.joiner,'no U+2060 may be inserted into answer text');
  console.log('citation punctuation ok',JSON.stringify(r));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
