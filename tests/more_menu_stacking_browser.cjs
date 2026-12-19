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
 await b.close();
 console.log('PASS more menu is topmost over related questions at 1024x664, its item takes the click, nothing behind it is submitted');
})().catch(e=>{console.error(e);process.exit(1)});
