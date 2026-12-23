const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
const CFG={app:{title:'Solar System Guide',tagline:'A beginner guide built on Wikipedia',examples:['Why does Mars look red?']},sources:[{id:'wiki',label:'Wikipedia',type:'web'}],pipeline_prompts:{on:{question_check:true,standalone:true,queries:true,relevance:true,answer:true,faithfulness:true,revise:true,followups:true,summary:true}},prompt:{system:'You are the guide for a beginner audience. Answer only from the passages you are given, cite them by number, keep answers under 150 words, define any astronomy term the first time you use it, and say plainly when the passages do not answer the question.'},appearance:{mode:'light',light:{accent:'#f4c542',bg:'#fffdf7'},dark:{accent:'#f4c542',bg:'#1c1a17'},font:'dm_sans'}};
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
for(const width of[320,1280]){const p=await b.newPage({viewport:{width,height:900}});await p.addInitScript(()=>localStorage.setItem('cc_cfg_tour_v1','1'));
 await p.route('**/api/settings/build/draft',r=>r.fulfill({json:{id:'draft-fixture'}}));
 await p.route('**/api/settings/build/review',r=>r.fulfill({json:{ticket:'ticket-fixture',config:CFG,notice:''}}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/build.html');await p.waitForTimeout(1800);
 await p.evaluate(()=>{const c=document.getElementById('buildConsent');if(c&&!c.checked)c.click();const t=document.getElementById('buildBrief');t.value='A beginner guide to the solar system that answers questions from Wikipedia, for school students.';t.dispatchEvent(new Event('input',{bubbles:true}))});
 await p.waitForTimeout(500);await p.evaluate(()=>document.getElementById('buildToSources').click());await p.waitForTimeout(1200);
 await p.evaluate(()=>document.getElementById('buildStarter').click());await p.waitForTimeout(2200);
 const stages=await p.evaluate(()=>[...document.querySelectorAll('.build-rv-stage')].map(s=>{const h=s.querySelector('.build-rv-stage-help');const r=h?h.getBoundingClientRect():null;return{name:(s.querySelector('.build-rv-row span:last-child')||{}).textContent||'',help:h?h.textContent.trim():'',visible:!!r&&r.height>0&&r.width>0}}));
 assert.equal(stages.length,9,'nine answer stages');
 for(const s of stages){assert.ok(s.name,'stage has a name');assert.ok(s.help.length>15,s.name+' has a plain-language line');assert.ok(s.visible,s.name+' help line is visible')}
 assert.match(stages[0].help,/question/i);
 assert.ok((await p.locator('.build-rv-instruction summary').count())===1,'main instruction stays expandable');
 assert.ok((await p.locator('.build-look-preview').count())===1,'look preview present');
 await p.screenshot({path:`/tmp/builder-review-stage-help-${width}.png`});
 await p.close();console.log('PASS review stage help, nine plain lines, instruction and look preview',width)}
await b.close()})().catch(e=>{console.error(e);process.exit(1)});
