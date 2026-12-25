const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B1: one answer anatomy and one spacing scale. The blocks run answer body, provenance row,
// evidence, actions, Related; each gap is one step from 8/16/24/32; the reading column is
// capped at 68 characters and the body is 17px at 1.6. Screenshots at 1280 and 1024.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const OUT=process.env.CHATIFY_TEST_OUTPUT||'/tmp';
const LONG='Cedar accepts ZIP and PDF files, and every upload is validated before it is indexed. '+
 'Rowan maintains Cedar and documents each change in the release notes, so the record of what '+
 'changed is available to anyone who reads them. The validation step rejects archives that '+
 'contain a path outside the archive root, and it rejects symlinks for the same reason. '+
 'Files larger than the configured limit are refused before they are read, which keeps a '+
 'single upload from filling the workspace. [1]';
const EVIDENCE=[{n:1,title:'Fixture A',source:'Feed',url:'https://example.org/cedar',year:'2026',text:'Cedar accepts ZIP and PDF files. Cedar files are validated on upload.'}];
const STEPS=[8,16,24,32];

(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const seen=[];
  for (const width of [1280,1024]) {
   const p=await b.newPage({viewport:{width,height:900}});
   await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
   await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{
    id:'b1-turn',chat:'b1-chat',topic:'b1-topic',question:'Which files does Cedar accept?',standalone:'Which files does Cedar accept?',
    answer:LONG,evidence:EVIDENCE,ledger:[],seconds:0.4,model_status:'ok',response_kind:'answer',
    followups:['How large can an upload be?','What does the validation reject?']}})+'\n'}));
   await p.goto(BASE+'/');
   await p.locator('#q').waitFor();
   await p.fill('#q','Which files does Cedar accept?');
   await p.locator('#send').click();
   await p.locator('.a').first().waitFor({timeout:20000});
   await p.waitForFunction(()=>[...document.styleSheets].every(s=>{try{return s.cssRules.length>0}catch(e){return true}}),{timeout:20000});
   await p.evaluate(()=>{const th=document.querySelector('.thread')||document.scrollingElement;if(th)th.scrollTop=th.scrollHeight;window.scrollTo(0,document.body.scrollHeight)});
   await p.waitForTimeout(300);
   const m=await p.evaluate(()=>{
    const row=document.querySelector('.row .bubble.bb')?.closest('.row')||document.querySelector('.row');
    const a=row.querySelector('.a');
    const box=(el)=>el?el.getBoundingClientRect():null;
    // Gaps come from box geometry (offsetTop/offsetHeight), not bounding rects: a citation's
    // 24px hit area overflows its line box and would otherwise shrink the gap it sits in.
    const gap=(x,y)=>{if(!x||!y)return null;if(x.offsetParent===y.offsetParent)return Math.round(y.offsetTop-(x.offsetTop+x.offsetHeight));
      const A=box(x),B=box(y);return A&&B?Math.round(B.top-A.bottom):null};
    const cs=getComputedStyle(a);
    const provenance=row.querySelector('.answer-provenance');
    const srcs=row.querySelector('.srcs');
    const meta=row.querySelector('.meta');
    // Related is a label plus its row of chips, both direct children of the thread: the label
    // carries the block's step above it and one step below it to the chips.
    const fuRow=document.querySelector('.meta.fu'), fuLabel=fuRow?fuRow.previousElementSibling:null;
    const labelGap=gap(fuLabel,fuRow);
    const chip=fuRow?fuRow.querySelector('.chip'):null;
    const chipGap=(fuLabel&&chip)?Math.round(chip.getBoundingClientRect().top-fuLabel.getBoundingClientRect().bottom):null;
    const comp=document.querySelector('.composer')||document.querySelector('form');const composerTop=comp?Math.round(comp.getBoundingClientRect().top):null;
    const chips=fuRow?[...fuRow.querySelectorAll('.chip')].map(c=>({t:c.textContent.slice(0,28),top:Math.round(c.getBoundingClientRect().top),h:Math.round(c.getBoundingClientRect().height),op:getComputedStyle(c).opacity,color:getComputedStyle(c).color,vis:getComputedStyle(c).visibility,disp:getComputedStyle(c).display})):null;
    // Related sits outside the answer bubble, so its gap is measured from the bubble's own
    // box: the distance minus the bubble's padding and margin is the anatomy's step.
    const bubble=a.closest('.bubble');const bcs=bubble?getComputedStyle(bubble):null;
    const relatedGap=(bubble&&fuLabel)?Math.round(box(fuLabel).top-box(bubble).bottom-parseFloat(bcs.paddingBottom)-parseFloat(bcs.marginBottom)):null;
    // Characters per line: take the longest prose block in the answer and group its characters
    // by the line they render on. A Range over the whole element returns one rect per inline
    // box, which inflates the line count, so measure character by character.
    const blocks=[...a.querySelectorAll('p,li,div')].filter(el=>el.textContent.trim().length>80);
    const block=(blocks.length?blocks:[a]).sort((x,y)=>y.textContent.length-x.textContent.length)[0];
    const tw=document.createTreeWalker(block,NodeFilter.SHOW_TEXT);
    const tops=[];let n=null,chars=0;
    while((n=tw.nextNode())){for(let i=0;i<n.textContent.length;i++){if(/\s/.test(n.textContent[i]))continue;
      const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+1);const rb=r.getBoundingClientRect();if(!rb.height)continue;
      chars++;const t=Math.round(rb.top);if(!tops.includes(t))tops.push(t)}}
    const lineCount=tops.length;
    // 68ch in this font, measured rather than assumed: the cap is the point, not the pixel value.
    const probe=document.createElement('span');probe.style.cssText='position:absolute;visibility:hidden;white-space:nowrap;width:68ch;font:inherit';
    a.appendChild(probe);const chPx=Math.round(probe.getBoundingClientRect().width);probe.remove();
    const mg=(el)=>el?[getComputedStyle(el).marginTop,getComputedStyle(el).marginBottom]:null;
    return {chPx,fontSize:cs.fontSize,lineHeight:cs.lineHeight,maxWidth:cs.maxWidth,charsPerLine:lineCount?Math.round(chars/lineCount):null,lineCount,chars,
     margins:{body:mg(a),provenance:mg(provenance),evidence:mg(srcs),actions:mg(meta),relatedLabel:mg(fuLabel),relatedRow:mg(fuRow)},
     gaps:{bodyToProvenance:gap(a,provenance),provenanceToEvidence:gap(provenance,srcs),evidenceToActions:gap(srcs,meta),actionsToRelated:relatedGap,labelGap,chipGap,chips,composerTop,bubbleBox:bubble?{padBottom:bcs.paddingBottom,marginBottom:bcs.marginBottom}:null},
     order:['a','answer-provenance','srcs','meta','fu-label','fu'].map(c=>{const el=row.querySelector('.'+c)||document.querySelector('.'+c);return el?Math.round(el.getBoundingClientRect().top):null})};
   });
   const px=(v)=>parseFloat(v);
   assert.equal(m.fontSize,'17px','body is 17px at the default reading size, got '+m.fontSize);
   assert.equal(Math.round(px(m.lineHeight)/px(m.fontSize)*100)/100,1.6,'line height is 1.6, got '+m.lineHeight+' at '+m.fontSize);
   assert.equal(Math.round(px(m.maxWidth)),m.chPx,'the reading column is capped at 68 characters ('+m.chPx+'px), got '+m.maxWidth);
   // The brief asks for 62 to 72 characters at 1280. At 1024 the column is narrower, so the
   // line is shorter by nature; it must still read as a column, not a full-bleed line.
   const lo=width>=1280?62:52;
   assert.ok(m.charsPerLine>=lo&&m.charsPerLine<=72,'the measure must be '+lo+' to 72 characters at '+width+', got '+m.charsPerLine);
   // One spacing step per block, declared once. No block may carry its own margin.
   const want={body:['0px','8px'],provenance:['8px','0px'],evidence:['24px','0px'],actions:['16px','0px'],relatedLabel:['32px','8px'],relatedRow:['0px','0px']};
   for(const [k,v] of Object.entries(want)) assert.deepEqual(m.margins[k],v,'margin of '+k+' must be '+v.join('/')+', got '+JSON.stringify(m.margins[k]));
   // The three gaps inside the answer bubble are the anatomy's and must be steps. Related sits
   // outside the bubble, so the distance to it also carries the thread's own turn spacing; its
   // declared margin is checked above and here it only has to clear the actions row.
   for(const k of ['bodyToProvenance','provenanceToEvidence','evidenceToActions'])
    // The margins above are the spacing rule and are asserted exactly. This check is the visual
    // gap, which carries up to a pixel of sub-pixel line-box rounding at some text sizes.
    assert.ok(STEPS.some(s=>Math.abs(Math.abs(m.gaps[k])-s)<=1),'gap '+k+' must be one spacing step, got '+m.gaps[k]);
   assert.ok(Math.abs(m.gaps.labelGap-8)<=1,'the Related label sits one step above its chips, got '+m.gaps.labelGap);
   assert.ok(Math.abs(m.gaps.chipGap-8)<=1,'the first Related chip sits one step under the label, got '+m.gaps.chipGap);
   // The composer is fixed to the bottom of the window. Scrolled to the end, every Related chip
   // has to clear it, or the last suggestion is visible in the DOM and unreachable on the page.
   for(const c of m.gaps.chips||[]) assert.ok(c.top+c.h<=m.gaps.composerTop+1,'Related chip "'+c.t+'" must clear the composer ('+m.gaps.composerTop+'), got bottom '+(c.top+c.h));
   // The step above Related is declared on its label and asserted with the margins; the geometric
   // distance also carries the bubble's own box and the thread's spacing, so here it only has to
   // be positive and the order check below keeps Related after the actions row.
   assert.ok(m.gaps.actionsToRelated>0,'Related must sit below the actions row, got '+m.gaps.actionsToRelated);
   const tops=m.order.filter(x=>x!==null);
   assert.equal(tops.length,6,'all six blocks must render at '+width+': '+JSON.stringify(m.order));
   assert.deepEqual(tops,[...tops].sort((x,y)=>x-y),'block order must be body, provenance, evidence, actions, Related: '+JSON.stringify(m.order));
   await p.screenshot({path:OUT+'/b1-answer-'+width+'.png',fullPage:true});
   seen.push({width,charsPerLine:m.charsPerLine,fontSize:m.fontSize,gaps:m.gaps,margins:m.margins});
   console.log('answer anatomy ok at '+width+': '+JSON.stringify(seen[seen.length-1]));
   await p.close();
  }
  // Same anatomy in a second answer: the gaps are the shell's, not the turn's.
  // Same one-pixel allowance as above: the margins are asserted exactly, the visual gaps can
  // differ by a pixel where a line box lands on a fraction.
  for(const k of Object.keys(seen[0].gaps)){const a=seen[0].gaps[k],b=seen[1].gaps[k];if(typeof a==='number'&&typeof b==='number')assert.ok(Math.abs(a-b)<=1,'gap '+k+' must be the same at both widths, got '+a+' and '+b);}
  assert.deepEqual(seen[0].margins,seen[1].margins,'the two widths must set the same margins: '+JSON.stringify(seen.map(s=>s.margins)));
 } finally { await b.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
