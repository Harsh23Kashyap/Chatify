const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// B8: the chip and the overflow item are two views of one state. While a tool is working,
// both carry the same busy flag and the same working label; when it fails, both carry the
// same error text. Neither can drift from the other because one value feeds both.
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});try{
 for(const size of [{width:1280,height:900},{width:480,height:800}]){
  const p=await b.newPage({viewport:size});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  let release;const held=new Promise(r=>release=r);
  await p.route('**/api/actions',async r=>{await held;await r.fulfill({status:503,json:{error:'Fixture actions unavailable'}})});
  await p.goto(process.env.CHATIFY_TEST_URL+'/');
  await p.locator('#toolsToggle').waitFor();await p.waitForTimeout(300);
  await p.locator('#toolsToggle').click();
  await p.locator('#toolsActions').click();
  await p.waitForTimeout(200);
  const during=await p.evaluate(()=>{
    const chip=document.querySelector('#actionsBtn'),item=document.querySelector('#toolsActions');
    const trigger=document.querySelector('#toolsToggle');
    return {chipBusy:chip.getAttribute('aria-busy'),itemBusy:item.getAttribute('aria-busy'),chipText:chip.textContent.trim(),itemText:item.textContent.trim(),
      triggerBusy:trigger.getAttribute('aria-busy'),triggerText:trigger.textContent.trim(),triggerLabel:trigger.dataset.busyLabel};
  });
  assert.equal(during.chipBusy,'true','the chip shows busy while the tool works');
  assert.equal(during.itemBusy,'true','the menu item shows busy while the tool works');
  assert.equal(during.chipText,'Wait...','the chip shows the working label');
  assert.equal(during.itemText,during.chipText,'the menu item shows the same working label as the chip');
  assert.equal(during.triggerBusy,'true','the overflow trigger is busy while the tool works, since it is the control still on screen');
  assert.equal(during.triggerText,'\u2022\u2022\u2022','the trigger keeps its own label and width');
  assert.equal(during.triggerLabel,during.chipText,'the trigger carries the same working label as the chip, for assistive text');
  release();
  await p.waitForTimeout(600);
  const after=await p.evaluate(()=>{
    const chip=document.querySelector('#actionsBtn'),item=document.querySelector('#toolsActions');
    const trigger=document.querySelector('#toolsToggle');
    return {chipBusy:chip.getAttribute('aria-busy'),itemBusy:item.getAttribute('aria-busy'),chipErr:chip.getAttribute('data-error'),itemErr:item.getAttribute('data-error'),
      triggerBusy:trigger.getAttribute('aria-busy'),triggerText:trigger.textContent.trim(),triggerErr:trigger.getAttribute('data-error'),
      chipText:chip.textContent.trim(),itemText:item.textContent.trim()};
  });
  assert.equal(after.chipBusy,'false','the chip clears busy when the tool finishes');
  assert.equal(after.itemBusy,'false','the menu item clears busy when the tool finishes');
  assert.ok(after.chipErr&&/Fixture actions unavailable/.test(after.chipErr),'the chip carries the error text: '+after.chipErr);
  assert.equal(after.itemErr,after.chipErr,'the menu item carries the same error text as the chip');
  assert.equal(after.triggerBusy,'false','the trigger clears busy');
  assert.equal(after.triggerText,'\u2022\u2022\u2022','the trigger goes back to its own label');
  assert.equal(after.triggerErr,after.chipErr,'the trigger carries the same error text');
  assert.equal(after.chipText,'Actions','the chip returns to its own label when the tool finishes');
  assert.equal(after.itemText,'Actions','the menu item returns to its own label when the tool finishes');
  await p.close();
 }
 console.log('PASS the chip and the overflow item show one state: same busy, same working label, same error, at 1280x900 and 480x800');
 await b.close();
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
