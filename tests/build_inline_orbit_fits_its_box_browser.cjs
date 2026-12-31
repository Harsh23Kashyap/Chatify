// The inline spinner in the build review row is a 20px box, but the artwork it is
// given carried its own 88px size, so the ring and the icon covered the "Starting your
// app" text beside it and pushed past the edge of the window (19 Dec review, build
// progress indicator). The artwork is now sized to the box it lands in.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1280,height:900}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/build.html');
 // The review row is hidden until a build reaches review, so the case opens the row the way
 // the review step does instead of faking a whole build. The artwork is populated at load.
 const box=await p.evaluate(()=>{const el=document.querySelector('#reviewOrbit');
   for(let n=el;n;n=n.parentElement)if(n.hidden)n.hidden=false;
   const r=el.getBoundingClientRect();return {width:Math.round(r.width),height:Math.round(r.height)}});
 assert(box.width>0&&box.height>0,'the inline spinner row has a box');
 const art=await p.evaluate(()=>{const svg=document.querySelector('#reviewOrbit svg');
   const r=n=>{const b=n.getBoundingClientRect();return {w:Math.round(b.width),h:Math.round(b.height),right:Math.round(b.right)}};
   return {svg:svg?r(svg):null}});
 assert(art.svg,'the inline spinner has its ring');
 assert(Math.abs(art.svg.w-box.width)<=1&&Math.abs(art.svg.h-box.height)<=1,
   `the ring fits its ${box.width}px box, got ${art.svg.w}x${art.svg.h}`);
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true,'nothing is pushed past the window edge');
 await p.close();await b.close();
 console.log('PASS the inline build spinner fits the box it is given')})().catch(e=>{console.error(e);process.exit(1)});
