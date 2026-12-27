const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{
  const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
  const p=await b.newPage({viewport:{width:1280,height:900}});
  await p.goto(process.env.CHATIFY_TEST_URL+'/build.html');
  await p.waitForFunction(()=>window.CCBuildTopics,{timeout:20000});
  const r=await p.evaluate(()=>{
    const briefs=['a small astronomy glossary helper for beginners','A tracker for my marathon training','I want something for my team','a glossary helper for beginners'];
    return briefs.map(x=>({brief:x,topic:CCBuildTopics.topicFromBrief(x),ex:CCBuildTopics.starterExamples(x)}));
  });
  const astro=r[0];
  assert.equal(astro.topic,'astronomy','the subject, not the app description, is what a starter is built from');
  assert.equal(astro.ex[0],'What do these sources say about astronomy?');
  assert.ok(astro.ex.every(s=>!/glossary|helper|beginners/i.test(s)),'no starter may carry the app description: '+JSON.stringify(astro.ex));
  assert.equal(new Set(astro.ex).size,3,'starters must not repeat');
  assert.equal(r[1].topic,'marathon training','the subject after "for" counts when the words before it only describe the app');
  assert.equal(r[2].ex[0],'What do these sources say about my question?','a brief with no subject falls back to a plain starter instead of a stitched one');
  assert.equal(r[3].ex[0],'What do these sources say about my question?','a brief that is only app description falls back too');
  await p.close();
  console.log('PASS builder starters are built from the brief subject, never from the app description');
  await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
