const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B7: the header carries model readiness as one status element with a real hit area, in
// three states, and the full-width banner only appears where the header hides it.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
 const states=[
  {name:'ready',provider:{type:'openai',model:'gpt-4o-mini',key_present:true},text:/OpenAI · gpt-4o-mini/,warn:false},
  {name:'no key',provider:{type:'openai',model:'gpt-4o-mini',key_present:false},text:/OpenAI · gpt-4o-mini · no key/,warn:true},
  {name:'demo',provider:{type:'mock'},text:/Demo · offline/,warn:false},
 ];
 for(const size of [{width:1024,height:664},{width:400,height:800}]){
  for(const st of states){
   const p=await b.newPage({viewport:size});
   await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
   await p.route('**/api/config',async r=>{const res=await r.fetch();const data=await res.json();data.provider=Object.assign({},data.provider,st.provider);await r.fulfill({json:data})});
   await p.goto(process.env.CHATIFY_TEST_URL+'/');
   await p.waitForTimeout(400);
   const got=await p.evaluate(()=>{
     const el=s=>document.querySelector(s);
     const badge=el('#modelBadge'),bar=el('#keyBar');
     const r=e=>{const b=e.getBoundingClientRect();return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),right:Math.round(b.right),bottom:Math.round(b.bottom)}};
     const overlap=(a,c)=>!(a.right<=c.x||c.right<=a.x||a.bottom<=c.y||c.bottom<=a.y);
     const parts=[el('#brand'),el('#siteNav'),badge,el('#themeBtn')].filter(Boolean).map(r);
     const collisions=[];for(let i=0;i<parts.length;i++)for(let j=i+1;j<parts.length;j++)if(overlap(parts[i],parts[j]))collisions.push([i,j]);
     const navLinks=[...el('#siteNav').querySelectorAll('a,button')].map(r).filter(b=>b.w>0);
     const lastNav=navLinks.length?navLinks.reduce((a,c)=>c.right>a.right?c:a):null;
     const gaps={navToStatus:lastNav?r(badge).x-lastNav.right:null,statusToTheme:r(el('#themeBtn')).x-r(badge).right};
     return {text:badge.textContent.trim(),aria:badge.getAttribute('aria-label'),href:badge.getAttribute('href'),
       warn:badge.classList.contains('badge-warn'),badgeRect:r(badge),display:getComputedStyle(badge).display,
       bar:!!bar,collisions,gaps,headerH:Math.round(el('.toolbar').getBoundingClientRect().height),parts};
   });
   assert.match(got.text,st.text,size.width+'px '+st.name+': header status reads "'+st.text+'"');
   assert.equal(got.warn,st.warn,size.width+'px '+st.name+': amber state matches');
   assert.ok(/Model and key/.test(got.aria||''),st.name+': the status names where it goes');
   assert.ok((got.href||'').includes('/settings.html#sec-model'),st.name+': the status is a link to Model and key');
   if(size.width===1024){
     assert.deepEqual(got.collisions,[],'at 1024 the header parts do not collide');
     console.log('GAPS '+size.width+' '+st.name+' '+JSON.stringify(got.gaps));
     assert.ok(got.gaps.navToStatus>=16,'at 1024 the status keeps 16px from the last nav item, got '+got.gaps.navToStatus);
     assert.ok(got.gaps.statusToTheme>=16,'at 1024 the status keeps 16px from the theme control, got '+got.gaps.statusToTheme);
     assert.ok(got.badgeRect.h>=32,'the status has a real hit area, got '+got.badgeRect.h);
     assert.ok(got.badgeRect.right<=1024&&got.badgeRect.x>=0,'the status sits inside the header');
     assert.equal(got.bar,false,'the banner is gone on desktop, where the header carries the state');
   } else {
     assert.equal(got.display,'none','the header hides the status on a narrow window');
     if(st.warn) assert.equal(got.bar,true,'the banner remains where the header hides the status');
     else assert.equal(got.bar,false,'no banner when there is no problem');
   }
   await p.close();
  }
 }
 console.log('PASS header carries model readiness in three states at 1024x664 and 400x800, with the banner only where the status is hidden');
 await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
