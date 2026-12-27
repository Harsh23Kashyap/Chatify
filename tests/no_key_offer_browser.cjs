const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// Brief A3 and A9, the browser side. The server-side rules are unit-tested
// (tests/test_no_key_preflight.py): no key is reported before retrieval, nothing is
// retrieved, and the turn comes back as no_key. What no case covered is what the
// reader sees: the bubble must name the missing key, say the question was not sent,
// offer exactly the two ways forward, and the "Search the sources only" action must
// send preview_only and come back as a labelled preview that still carries its caveat.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
function turn(o){return Object.assign({id:'t1',chat:'c1',topic:'',new_topic:false,question:'How are answers cited?',answer:'',evidence:[],followups:[],seconds:0.4,style:'balanced'},o)}
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});
  const bodies=[];
  await p.route(/\/api\/ask-stream/,async r=>{
    const body=JSON.parse(r.request().postData()||'{}');
    bodies.push(body);
    let ev;
    if(body.preview_only){
      ev=[{type:'progress',data:{label:'Reading the sources'}},
          {type:'done',data:turn({id:'t2',answer:'Passages, not an answer\n\n1. Cited answers carry their sources.',response_kind:'source_preview',model_status:'ok',evidence:[{n:1,title:'How Chatify cites',text:'Answers cite the passage they came from.',date_src:'facts current as of',year:'2026',retrieved:'21 Oct 2026'}]})}];
    } else {
      ev=[{type:'progress',data:{stage:'key',label:'Checking the model key'}},
          {type:'done',data:turn({model_status:'no_key',response_kind:'no_key',evidence:[]})}];
    }
    await r.fulfill({status:200,contentType:'text/plain',body:ev.map(e=>JSON.stringify(e)).join('\n')+'\n'});
  });
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor();
  await p.fill('#q','How are answers cited?');
  await p.keyboard.press('Enter');
  await p.locator('.nf-h').first().waitFor({timeout:20000});
  const first=await p.evaluate(()=>{
    const bub=[...document.querySelectorAll('.bubble.bb')].pop();
    return {
      heading:(bub.querySelector('.nf-h')||{}).textContent||'',
      cause:(bub.querySelector('.nf-cause')||{}).textContent||'',
      tips:[...bub.querySelectorAll('.nf-tips .tip')].map(e=>e.textContent.trim().replace(/\s*›$/,'')),
      hrefs:[...bub.querySelectorAll('.nf-tips a')].map(e=>e.getAttribute('href')),
      provenance:!!bub.querySelector('.answer-provenance')
    };
  });
  assert.equal(first.heading,'No API key for this model','the bubble names the missing key');
  assert.equal(first.cause,'No API key is saved for this model, so the question was not sent to it.','the bubble says the question was not sent');
  assert.deepEqual(first.tips,['Add a key in Configuration','Search the sources only'],'exactly the two ways forward, in that order');
  assert.deepEqual(first.hrefs,['/settings.html#sec-model'],'the key action points at the model section');
  assert.equal(first.provenance,false,'a no-key turn is not an answer, so it carries no answer caveat');
  assert.equal(bodies.length,1,'one request, and it was not a preview request');
  assert.equal(!!bodies[0].preview_only,false,'the first request is not marked preview');

  await p.locator('.nf-tips .tip',{hasText:'Search the sources only'}).click();
  await p.waitForFunction(()=>document.querySelectorAll('.bubble.bb').length>=2,{timeout:20000});
  const second=await p.evaluate(()=>{
    const bub=[...document.querySelectorAll('.bubble.bb')].pop();
    return {
      answer:(bub.querySelector('.a')||{}).textContent||'',
      provenance:!!bub.querySelector('.answer-provenance'),
      caveat:(bub.querySelector('.answer-provenance summary')||{}).textContent||'',
      related:[...bub.querySelectorAll('.chip')].filter(e=>/related/i.test(e.textContent)).length
    };
  });
  assert.equal(bodies.length,2,'the tip sends a second request');
  assert.equal(bodies[1].preview_only,true,'the tip asks for a source-only answer');
  assert.ok(second.answer.includes('Passages, not an answer'),'the preview turn is rendered: '+second.answer.slice(0,60));
  assert.equal(second.provenance,true,'a preview turn still carries the provenance caveat');
  assert.equal(second.caveat.trim(),'Not independently verified','the caveat keeps its short label');
  assert.equal(second.related,0,'a preview turn offers no Related questions');
  console.log('PASS no-key preflight and source-only retry');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exit(1)});
