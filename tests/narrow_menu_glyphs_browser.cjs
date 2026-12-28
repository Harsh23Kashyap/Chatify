const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// At 400px two toggle controls are on screen at once: the header navigation toggle (#navToggle, "Open
// navigation") and the chats sidebar toggle (#menu, "Open chats"). They used to draw the same hamburger,
// so a reader saw two identical buttons with two different jobs. Each must carry its own glyph.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
 const p=await b.newPage({viewport:{width:400,height:800}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.goto(process.env.CHATIFY_TEST_URL+'/');
 await p.locator('#navToggle').waitFor();await p.waitForTimeout(400);
 const state=await p.evaluate(()=>{
  const shape=(sel)=>{const n=document.querySelector(sel);if(!n)return{sel,missing:true};
   const r=n.getBoundingClientRect(),c=getComputedStyle(n),path=n.querySelector('svg path');
   return{sel,visible:r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden',
    label:n.getAttribute('aria-label')||'',glyph:path?path.getAttribute('d'):''};};
  return{nav:shape('#navToggle'),menu:shape('#menu')};
 });
 assert.equal(state.nav.visible,true,'the navigation toggle is on screen at 400px');
 assert.equal(state.menu.visible,true,'the chats toggle is on screen at 400px');
 assert.ok(state.nav.glyph&&state.menu.glyph,'both toggles draw an icon');
 assert.notEqual(state.menu.glyph,state.nav.glyph,'the two toggles must not draw the same hamburger: nav="'+state.nav.glyph+'" chats="'+state.menu.glyph+'"');
 assert.notEqual(state.nav.label,state.menu.label,'the two toggles must not share a name');
 await p.screenshot({path:'/downloads/narrow-menu-glyphs-400.png'});
 await p.setViewportSize({width:1280,height:900});await p.waitForTimeout(400);
 const wide=await p.evaluate(()=>{const n=document.querySelector('#navToggle');const r=n.getBoundingClientRect();return{visible:r.width>0&&r.height>0&&getComputedStyle(n).display!=='none'};});
 assert.equal(wide.visible,false,'the navigation toggle stays hidden on a wide screen');
 console.log('PASS the header navigation toggle and the chats toggle never show the same hamburger at 400px');
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
