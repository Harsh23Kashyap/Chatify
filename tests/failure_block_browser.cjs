const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// A failed answer says one thing about what happened and offers one action that answers
// it. A list of generic tips asks the reader to pick a diagnosis they cannot make, and
// the useful action ends up third.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
  const shapes=[
    {name:'no evidence',turn:{id:'fb-1',chat:'fixture',question:'What is the capital of France?',answer:'I could not find evidence for that in the configured sources.',evidence:[],ledger:[],followups:[],model_status:'ok',response_kind:'answer',answer_verified:false}},
    {name:'withheld',turn:{id:'fb-3',chat:'fixture',question:'What is the capital of France?',answer:'',evidence:[],ledger:[],followups:[],model_status:'invalid_answer',withheld:{reason:'recheck_rejected',claim:'Lyon is the capital.'}}},
    {name:'model stopped',turn:{id:'fb-2',chat:'fixture',question:'What is the capital of France?',answer:'',evidence:[],ledger:[],followups:[],model_status:'failed',response_kind:'error',answer_verified:false}},
  ];
  shapes.push({name:'withheld for one document',turn:{...shapes[1].turn,id:'fb-4',scope:{source:'uploads',document:'france.md'}}});
  for(const size of [{width:1024,height:664},{width:1280,height:900}]){
    for(const shape of shapes){
      const p=await b.newPage({viewport:size});
      await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
      await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
      await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:shape.turn})+'\n'}));
      await p.goto(process.env.CHATIFY_TEST_URL+'/');
      await p.locator('#q').fill(shape.turn.question);
      await p.locator('#send').click();
      await p.locator('.nf-cause').first().waitFor();
      await p.waitForTimeout(400);
      const got=await p.evaluate(()=>{
        const rows=[...document.querySelectorAll('.row')];
        const row=rows[rows.length-1];
        const causes=[...row.querySelectorAll('.nf-cause')];
        const tips=[...row.querySelectorAll('.nf-tips .tip')];
        const r=e=>{const b=e.getBoundingClientRect();return {top:b.top,bottom:b.bottom,left:b.left,right:b.right,width:b.width,height:b.height}};
        return {causes:causes.map(c=>c.textContent.trim()),tips:tips.map(t=>({text:t.textContent.trim(),rect:r(t),tag:t.tagName})),
          groups:row.querySelectorAll('.nf-tips').length,
          order:causes.length&&tips.length?r(causes[0]).bottom<=r(tips[0]).top+1:false};
      });
      assert.equal(got.causes.length,1,shape.name+' at '+size.width+'x'+size.height+': exactly one line saying what happened');
      assert.ok(got.causes[0].length>20&&/[.!]$/.test(got.causes[0]),'the cause line is a plain sentence: '+got.causes[0]);
      assert.equal(got.groups,1,shape.name+': one action group, not a list of them');
      assert.equal(got.tips.length,1,shape.name+': exactly one action, found '+got.tips.length+' ('+got.tips.map(t=>t.text).join(' | ')+')');
      assert.ok(got.order,shape.name+': the cause line sits above the action');
      const t=got.tips[0];
      assert.ok(t.rect.height>=44,shape.name+': the action keeps a 44px target, got '+t.rect.height);
      assert.ok(t.rect.top>=0&&t.rect.bottom<=size.height,'the action is inside the viewport');
      await p.screenshot({path:process.env.CHATIFY_TEST_OUTPUT+'/'+shape.turn.id+'-'+size.width+'.png'});
      if(shape.name==='withheld'){
        await p.locator('.nf-tips button').click();
        await p.locator('.scope-dialog').waitFor();
        assert.equal(await p.locator('#q').inputValue(),shape.turn.question);
      }
      if(shape.name==='withheld for one document'){
        const rephrase=p.getByRole('button',{name:'Rephrase this question'});
        await rephrase.click();
        assert.equal(await p.locator('#q').inputValue(),shape.turn.question);
        assert.equal(await p.locator('#q').evaluate(e=>e===document.activeElement),true);
      }
      if(shape.name==='model stopped'){
        assert.equal(await p.locator('.nf-h').innerText(),"Answer didn't finish");
        const settings=p.getByText('Check model and key');
        assert.equal(await settings.getAttribute('href'),'/settings.html#sec-model');
        await p.locator('#q').fill('An unsent follow-up');
        const [tab]=await Promise.all([p.waitForEvent('popup'),settings.click()]);
        assert.equal(await p.locator('#q').inputValue(),'An unsent follow-up');
        await tab.close();
      }
      await p.close();
    }
  }
  console.log('PASS a failed answer shows one cause line and one action at 1024x664 and 1280x900');
  await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
