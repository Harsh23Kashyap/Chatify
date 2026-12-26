// The send button must not change size or position after the click. It becomes
// Stop while the request runs, and the press feedback used to scale the button
// itself, so for ~150ms the button was 41.8px wide inside a 44px slot and sat
// 1.1px off its resting place. Anything measuring the button a moment after the
// click caught a different box depending on how loaded the machine was.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
for(const width of[320,1280])for(const reducedMotion of['no-preference','reduce']){
 const p=await b.newPage({viewport:{width,height:900},reducedMotion});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 let release;await p.route('**/api/ask-stream',async r=>{await new Promise(x=>release=x);await r.fulfill({contentType:'application/x-ndjson',body:'{"type":"error","data":"Fixture failed to connect"}\n'})});
 await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('.hero').waitFor();await p.waitForTimeout(700);
 await p.locator('#tempBtn').evaluate(n=>n.click());await p.waitForTimeout(300);await p.locator('#tempBtn').evaluate(n=>n.click());
 const send=p.locator('#send');
 await p.locator('#q').fill('Preserve failed question');
 const before=await send.boundingBox();
 await p.evaluate(()=>{window.__b=[];const t0=performance.now();const tick=()=>{const s=document.querySelector('#send');if(s){const r=s.getBoundingClientRect();window.__b.push({t:Math.round(performance.now()-t0),x:+r.x.toFixed(2),y:+r.y.toFixed(2),w:+r.width.toFixed(2),h:+r.height.toFixed(2)})}if(performance.now()-t0<400)requestAnimationFrame(tick)};requestAnimationFrame(tick)});
 await send.click();
 await p.locator('#send[aria-label=Stop]').waitFor();
 await p.mouse.move(0,0);
 await p.waitForTimeout(420);
 const samples=await p.evaluate(()=>window.__b);
 const dev=s=>Math.max(Math.abs(s.x-before.x),Math.abs(s.y-before.y),Math.abs(s.w-before.width),Math.abs(s.h-before.height));
 const worstSample=samples.reduce((m,s)=>dev(s)>dev(m)?s:m,samples[0]);
 const worst=dev(worstSample);
 const first=samples.find(s=>Math.abs(s.w-before.width)>=1||Math.abs(s.x-before.x)>=1);
 assert(worst<1,`the send button moved ${worst.toFixed(2)}px after the click at ${width}${reducedMotion==='reduce'?' reduce':''}; worst sample ${JSON.stringify(worstSample)} at t=${worstSample.t}ms, first move ${JSON.stringify(first)}, before ${JSON.stringify(before)}`);
 assert.equal(await p.locator('#send').getAttribute('aria-label'),'Stop');
 try{release()}catch(_){}
 await p.close();
 console.log('SENDBUTTON',width,reducedMotion,'worst',worst.toFixed(2));
}
await b.close();console.log('PASS send button holds its box through the click and the Stop state 3201280 normalReduce')})().catch(e=>{console.error(e);process.exit(1)});
