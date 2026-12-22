const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// His 19 Dec review, Priority 1 item 1: at 1024x664 the open More menu painted
// under the related-question text, so a click on the visible PDF item submitted
// the question behind it instead. The menu must be topmost and receive the click.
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
 // Clicking the visible PDF item must not submit the related question behind it.
 const before=await p.locator('.thread .turn').count();
 await p.locator('.more-box .chip',{hasText:/pdf/i}).first().click();
 await p.waitForTimeout(700);
 const after=await p.locator('.thread .turn').count();
 assert.equal(after,before,'clicking PDF must not add a submitted question');
 // Every item, not only the one in the middle: at a short viewport the top of the
 // menu used to be scrolled under the toolbar, so its first actions took no click.
 for(const [w,h] of [[1024,664],[430,570]]){
  await p.setViewportSize({width:w,height:h});
  await p.evaluate(()=>{const t=document.querySelector('.thread');t.scrollTop=t.scrollHeight;});
  await p.waitForTimeout(200);
  const d=p.locator('details.more').first();
  if(await d.evaluate(n=>!n.open))await d.locator('summary').click();
  await p.waitForTimeout(350);
  const reach=await p.evaluate(()=>{
   const box=document.querySelector('details.more[open] .more-box');
   const items=[...box.querySelectorAll('[data-more]')];
   return items.map(el=>{el.scrollIntoView({block:'nearest'});const r=el.getBoundingClientRect();const cx=r.left+r.width/2,cy=r.top+r.height/2;const top=document.elementFromPoint(cx,cy);const br=box.getBoundingClientRect();return {label:(el.textContent||'').trim().slice(0,20),inside:cy>=br.top-1&&cy<=br.bottom+1,inBox:!!(top&&box.contains(top)),top:top?top.tagName:'-'}});
  });
  for(const it of reach)assert.ok(it.inBox,'at '+w+'x'+h+' the menu item "'+it.label+'" does not take its own click (topmost is '+it.top+')');
  assert.ok(reach.length>=8,'expected the full action list at '+w+'x'+h+', got '+reach.length);
  await p.keyboard.press('Escape');
  await p.waitForTimeout(150);
  assert.equal(await p.evaluate(()=>!!document.querySelector('details.more[open]')),false,'Escape closes the menu at '+w+'x'+h);
 }
 await b.close();
 console.log('PASS more menu is topmost over related questions at 1024x664, every item takes its own click at 1024x664 and 430x570, Escape closes it, nothing behind it is submitted');
})().catch(e=>{console.error(e);process.exit(1)});
