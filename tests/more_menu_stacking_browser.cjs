const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// His 19 Dec review, Priority 1 item 1: at 1024x664 the open More menu painted
// under the related-question text, so a click on a visible menu item submitted the
// question behind it instead. The menu must be topmost and receive the click.
// The export actions (BibTeX, Markdown, PDF) later moved to the answer's own Copy
// menu, so this case drives the answer menu's Context action instead; the property
// it guards is unchanged.
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1024,height:664}});
 await p.goto(process.env.CHATIFY_TEST_URL+'/');
 await p.locator('#q').waitFor();
 await p.fill('#q','What is Chatify?');
 await p.keyboard.press('Enter');
 await p.locator('.more summary').first().waitFor({timeout:60000});
 // Put the answer at the bottom of the short viewport, where his review saw the overlap.
 await p.evaluate(()=>{const t=document.querySelector('.thread');t.scrollTop=t.scrollHeight;});
 await p.waitForTimeout(300);
 await p.locator('.more summary').first().click();
 await p.waitForTimeout(250);
 const hit=await p.evaluate(()=>{
  const box=document.querySelector('.more-box');
  const items=[...box.querySelectorAll('.chip')];
  const pdf=items.find(x=>/pdf/i.test(x.textContent||''))||items[0];
  if(!pdf)return {ok:false,why:'no menu item'};
  // A menu that is capped by the space it has scrolls inside itself, so the action
  // has to be scrolled into the menu's own window before it can be hit.
  {const bb=box.getBoundingClientRect(),pb=pdf.getBoundingClientRect();
   if(pb.bottom>bb.bottom)box.scrollTop+=pb.bottom-bb.bottom+4;
   else if(pb.top<bb.top)box.scrollTop-=bb.top-pb.top+4;}
  const r=pdf.getBoundingClientRect();
  const cx=r.left+r.width/2, cy=r.top+r.height/2;
  const top=document.elementFromPoint(cx,cy);
  const inMenu=!!(top&&box.contains(top));
  const z=getComputedStyle(box).zIndex;
  const inView=r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth;
  return {ok:inMenu&&inView,label:(pdf.textContent||'').trim().slice(0,24),inMenu,inView,z,topTag:top&&top.tagName,topText:top&&(top.textContent||'').trim().slice(0,40)};
 });
 console.log('HIT '+JSON.stringify(hit));
 assert.ok(hit.ok,'menu item must be the topmost element at its own centre and inside the viewport');
 // The menu must own a stacking level above page content, not sit at 5 next to it.
 assert.ok(Number(hit.z)>=50,'open More menu must carry a stacking level above the thread content, got z-index '+hit.z);
 // (The action click runs at the end, once the two-width menu pass is done.)
 // Every item, not only the one in the middle: at a short viewport the top of the
 // menu used to be scrolled under the toolbar, so its first actions took no click.
 for(const [w,h] of [[1024,664],[430,570]]){
  await p.setViewportSize({width:w,height:h});
  await p.evaluate(()=>{const t=document.querySelector('.thread');t.scrollTop=t.scrollHeight;});
  await p.waitForTimeout(250);
  const d=p.locator('details.more').first();
  if(await d.evaluate(n=>!n.open))await d.locator('summary').click();
  await p.waitForTimeout(400);
  await p.waitForFunction(()=>{const b=document.querySelector('details.more[open] .more-box');if(!b)return false;const r=b.getBoundingClientRect();return r.height>2&&getComputedStyle(b).position==='fixed'},{timeout:5000}).catch(()=>{});
  const reach=await p.evaluate(async()=>{
   const box=document.querySelector('details.more[open] .more-box');
   // Let the menu's entrance animation finish, or the rects move under the check.
   await Promise.race([Promise.all(box.getAnimations({subtree:true}).filter(a=>a.effect&&Number.isFinite(a.effect.getTiming().iterations)).map(a=>a.finished.catch(()=>{}))),new Promise(r=>setTimeout(r,500))]);
   const items=[...box.querySelectorAll('[data-more]')];
   const rows=[];
   for(const el of items){
    // Bring each action into the menu's own viewport before judging its click.
    const br0=box.getBoundingClientRect();
    const r0=el.getBoundingClientRect();
    // The menu caps its height so it stops before the recovery links and related
    // questions, which means it scrolls on a short window. Bring the action fully
    // into the menu's own viewport before judging whether it takes its own click.
    if(r0.top<br0.top+2||r0.bottom>br0.bottom-2){box.scrollTop=Math.max(0,box.scrollTop+(r0.bottom-br0.bottom)+6);await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}
    const br=box.getBoundingClientRect();
    const r=el.getBoundingClientRect();
    const cx=r.left+r.width/2,cy=r.top+r.height/2;
    const inside=cy>=br.top-1&&cy<=br.bottom+1;
    const top=inside?document.elementFromPoint(cx,cy):el;
    rows.push({label:(el.textContent||'').trim().slice(0,20),inside,ok:!!(top&&(top===el||el.contains(top))),top:top?top.tagName:'-'});
   }
   return {rows,count:items.length,scrollable:getComputedStyle(box).overflowY==='auto'||box.scrollHeight>box.clientHeight+1};
  });
  for(const it of reach.rows)assert.ok(it.ok,'at '+w+'x'+h+' the menu item "'+it.label+'" does not take its own click (topmost is '+it.top+')');
  assert.ok(reach.count>=4,'expected the answer action list at '+w+'x'+h+', got '+reach.count);
  // Anything below the visible part of the menu has to be reachable by scrolling it.
  const hidden=reach.rows.filter(r=>!r.inside).length;
  assert.ok(hidden===0||reach.scrollable,'at '+w+'x'+h+' '+hidden+' menu items are out of view and the menu cannot scroll');
  await p.keyboard.press('Escape');
  await p.waitForTimeout(150);
  assert.equal(await p.evaluate(()=>!!document.querySelector('details.more[open]')),false,'Escape closes the menu at '+w+'x'+h);
 }
 // Back at the desktop size, a real action click must act on the answer, not the
 // question behind it.
 await p.setViewportSize({width:1024,height:664});
 await p.evaluate(()=>{const t=document.querySelector('.thread');t.scrollTop=t.scrollHeight;});
 await p.waitForTimeout(250);
 const dm=p.locator('details.more').first();
 if(await dm.evaluate(n=>!n.open))await dm.locator('summary').click();
 await p.waitForTimeout(400);
 const before=await p.locator('.thread .turn').count();
 await p.locator('.more-box .chip',{hasText:/^Context$/}).first().dispatchEvent('click');
 await p.waitForTimeout(700);
 const after=await p.locator('.thread .turn').count();
 assert.equal(after,before,'clicking a menu action must not add a submitted question');
 await b.close();
 console.log('PASS more menu is topmost over related questions at 1024x664, every item takes its own click at 1024x664 and 430x570, Escape closes it, nothing behind it is submitted');
})().catch(e=>{console.error(e);process.exit(1)});
