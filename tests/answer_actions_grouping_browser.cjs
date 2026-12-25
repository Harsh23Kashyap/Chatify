const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B4: one actions row, one menu. An answer shows at most two controls - Copy and More - and
// the menu behind More is grouped: read and check, transform, export, then Delete alone in the
// danger colour at the end, with a rule between groups and none inside one.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const OUT=process.env.CHATIFY_TEST_OUTPUT||'/tmp';
const EVIDENCE=[{n:1,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:'Cedar accepts ZIP and PDF files, and every upload is validated before it is indexed.'}];
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  for (const [width,height] of [[1024,664],[1280,900]]) {
   const p=await b.newPage({viewport:{width,height}});
   await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
   await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
   await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{
    id:'b4-turn',chat:'b4-chat',topic:'b4-topic',question:'Which files does Cedar accept?',standalone:'Which files does Cedar accept?',
    answer:'Cedar accepts ZIP and PDF files, and every upload is validated before it is indexed. [1]',
    evidence:EVIDENCE,ledger:[{claim:'Cedar accepts ZIP files.',supported:true}],seconds:0.4,model_status:'ok',response_kind:'answer',
    followups:['How large can an upload be?']}})+'\n'}));
   await p.goto(BASE+'/');
   await p.locator('#q').fill('Which files does Cedar accept?');
   await p.locator('#send').click();
   await p.locator('.srcs').first().waitFor({timeout:20000});
   await p.waitForFunction(()=>{const a=document.querySelector('.a');return !!a&&parseFloat(getComputedStyle(a).opacity)>0.99},{timeout:8000}).catch(()=>{});
   await p.evaluate(()=>{const t=document.querySelector('#thread');t.scrollTop=t.scrollHeight});
   await p.waitForTimeout(200);
   // Two visible controls at most in the actions row.
   const visible=await p.evaluate(()=>{
    const meta=[...document.querySelectorAll('.row .meta')].filter(m=>!m.classList.contains('fu')).pop();
    if(!meta)return {count:-1,labels:[]};
    const items=[...meta.querySelectorAll('button,summary')].filter(n=>n.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}));
    return {count:items.length,labels:items.map(n=>(n.textContent||'').trim())};
   });
   assert.ok(visible.count>=1&&visible.count<=2,'an answer shows at most two visible controls, got '+visible.count+' '+JSON.stringify(visible.labels));
   const pre=await p.evaluate(()=>document.querySelector('#thread').scrollTop);
   await p.locator('details.more summary').last().click();
   await p.waitForTimeout(400);
   const m=await p.evaluate(()=>{
    const box=document.querySelector('details.more[open] .more-box');
    const items=[...box.querySelectorAll('button')];
    const cs=(el)=>getComputedStyle(el);
    return {
     labels:items.map(n=>(n.textContent||'').trim()),
     groups:items.map(n=>n.dataset.group||''),
     ruleAt:items.map(n=>n.classList.contains('grp-start')),
     color:items.map(n=>cs(n).color),
     shadow:items.map(n=>cs(n).boxShadow),
     danger:getComputedStyle(document.documentElement).getPropertyValue('--danger').trim(),
     scroll:document.querySelector('#thread').scrollTop,
    };
   });
   const order=m.groups.filter((g,i)=>i===0||g!==m.groups[i-1]);
   assert.deepEqual(order,['read','transform','export','danger'],'menu groups in order read, transform, export, danger: '+JSON.stringify(m.groups));
   // A rule at each group's first item and nowhere else.
   m.groups.forEach((g,i)=>{const startsNew=i>0&&g!==m.groups[i-1];
    assert.equal(m.ruleAt[i],startsNew,'a rule sits only at the first item of a group, item '+i+' ('+g+')');});
   assert.ok(m.shadow.some((s)=>s&&s!=='none'),'the group rule must be drawn, none of the items carries one');
   assert.equal(m.labels[m.labels.length-1],'Delete','Delete is the last item in the menu: '+JSON.stringify(m.labels));
   // Delete in the danger colour, not the ordinary ink.
   const last=m.color[m.color.length-1];
   assert.match(last,/^rgb\(/, 'Delete has a computed colour: '+last);
   assert.notEqual(last,m.color[0],'Delete must not use the same colour as an ordinary item');
   assert.equal(m.scroll,pre,'opening the menu must not move the thread on a turn that fits, was '+pre+' now '+m.scroll);
   // Every item reachable by keyboard.
   const reach=await p.evaluate(async()=>{
    const box=document.querySelector('details.more[open] .more-box');
    const items=[...box.querySelectorAll('button')];
    const out=[];
    for(const it of items){it.focus();out.push({label:(it.textContent||'').trim(),ok:document.activeElement===it});}
    return out;
   });
   for(const r of reach) assert.ok(r.ok,'menu item "'+r.label+'" must take keyboard focus');
   await p.screenshot({path:OUT+'/b4-menu-'+width+'x'+height+'.png',fullPage:true});
   console.log('answer actions ok at '+width+'x'+height+': visible='+JSON.stringify(visible.labels)+' groups='+JSON.stringify(order)+' items='+JSON.stringify(m.labels));
   await p.close();
  }
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
