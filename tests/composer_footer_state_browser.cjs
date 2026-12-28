const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B8: the composer footer is one line that says what is true right now, the field's focus
// ring is neutral rather than the action colour, and the scope shows as a chip in the field.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
 for(const size of [{width:1280,height:900},{width:480,height:800}]){
  const p=await b.newPage({viewport:size});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/scopes',r=>r.fulfill({json:[{source:'uploads',label:'My documents',documents:['notes.pdf']}]}));
  await p.goto(process.env.CHATIFY_TEST_URL+'/');
  await p.locator('#hint').waitFor();
  await p.waitForTimeout(300);
  const read=()=>p.evaluate(()=>{
    const meta=document.querySelector('.cmeta'),hint=document.querySelector('#hint');
    const box=document.querySelector('.box'),q=document.querySelector('#q'),chip=document.querySelector('#scopeChip');
    const brand=getComputedStyle(document.documentElement).getPropertyValue('--brand').trim();
    return {text:hint.textContent.trim(),children:meta.children.length,
      lines:Math.round(hint.getBoundingClientRect().height/parseFloat(getComputedStyle(hint).lineHeight||'16')),
      border:getComputedStyle(box).borderColor,caret:getComputedStyle(q).caretColor,brand,
      chipInField:!!chip&&!!box.contains(chip),chipText:chip?chip.textContent.trim():null,
      chipSide:chip&&chip.getClientRects().length?{chipX:Math.round(chip.getBoundingClientRect().x),fieldX:Math.round(q.getBoundingClientRect().x),fieldRight:Math.round(q.getBoundingClientRect().right)}:null};
  });
  let got=await read();
  assert.equal(got.children,1,'the footer is one line, not a row of notes')
assert.equal(got.text,'Check the source before relying on it.','the idle footer keeps the honesty line');
  assert.ok(/^[^.]+[.!]$/.test(got.text)||got.text.split(/[.!] /).length===1,'the idle footer is one sentence: '+got.text);
  if(size.width===1280) assert.equal(got.lines,1,'at 1280 the footer stays one line, got '+got.lines);
  // focus ring: neutral border, accent caret
  await p.locator('#q').focus();
  await p.waitForTimeout(150);
  got=await read();
  const hex=s=>{const m=s.match(/\d+/g);return m?m.slice(0,3).join(','):s};
  assert.notEqual(hex(got.border),hex(got.brand),'the focus ring is not the action colour');
  assert.equal(hex(got.caret),hex(got.brand),'the caret carries the accent');
  await p.screenshot({path:process.env.CHATIFY_TEST_OUTPUT+"/composer-"+size.width+".png"});
  assert.ok(got.chipInField,'the scope chip sits inside the field');
  if(got.chipSide) assert.ok(got.chipSide.chipX>=got.chipSide.fieldX,'the scope chip trails the field at '+size.width+': '+JSON.stringify(got.chipSide));
  // scoped
  if (await p.locator('#scopeBtn').isVisible()) await p.locator('#scopeBtn').click();
  else { await p.locator('#toolsToggle').click(); await p.locator('#toolsScope').click(); }
  await p.getByRole('button',{name:/notes\.pdf/}).first().click();
  await p.waitForTimeout(250);
  got=await read();
  assert.match(got.text,/Scope: notes\.pdf\. Answers cite their sources\./,'the footer names the active scope: '+got.text);
  assert.match(got.chipText||'',/Only notes\.pdf/,'the field shows the scope chip');
  // temporary
  await p.evaluate(()=>{const b=document.querySelector('#tempPill')||[...document.querySelectorAll('button')].find(x=>/temporary/i.test(x.textContent||''));b.click();});
  await p.waitForTimeout(250);
  got=await read();
  assert.equal(got.text,'Temporary chat; nothing here is saved.','temporary footer: '+got.text);
  await p.close();
 }
 console.log('PASS composer footer is one state-driven line, the focus ring is neutral, and the scope shows in the field at 1280x900 and 480x800');
 await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
