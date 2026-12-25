const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
// Brief A15: an upload must still be in the source scope after a reload, must be
// selectable there, and the answer must then be scoped to it. The closing list could
// not reproduce the missing upload, so this contract settles it either way.
const BASE=process.env.CHATIFY_TEST_URL||process.env.CHATIFY_URL||'http://127.0.0.1:8145';
const NAME='scope-after-reload.txt';
(async()=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'a15-'));
 const file=path.join(dir,NAME);
 fs.writeFileSync(file,'Kestrel House opens at 9am on weekdays. Kestrel House closes at 6pm. Weekend hours are 10am to 4pm.\n');
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 try{
  const p=await b.newPage({viewport:{width:1280,height:900}});
  await p.addInitScript(()=>{try{localStorage.setItem('cc_tour','1')}catch(e){}});
  await p.goto(BASE+'/');
  await p.locator('#q').waitFor();
  // 1. Upload the file through the app's own dialog.
  await p.locator('#upload').click();
  await p.locator('#sourceFiles').setInputFiles(file);
  await p.waitForFunction((n)=>document.body.innerText.includes(n),NAME,{timeout:20000});
  await p.keyboard.press('Escape').catch(()=>{});
  // 2. Reload: the upload has to survive as a server-side record, not a page variable.
  await p.reload();
  await p.locator('#q').waitFor();
  // 3. The scope chooser must still list it.
  await p.evaluate(()=>{const b=document.querySelector('#scopeBtn');if(b.offsetWidth>0)b.click();else{document.querySelector('#toolsToggle').click();document.querySelector('#toolsScope').click()}});
  await p.locator('dialog.scope-dialog').waitFor({timeout:20000});
  const chips=await p.locator('dialog.scope-dialog .chip').allInnerTexts();
  assert.ok(chips.some(t=>t.includes(NAME)),'the upload must be listed in Source scope after a reload: '+JSON.stringify(chips));
  // 4. Select it, and the composer must say the next answer is scoped.
  await p.locator('dialog.scope-dialog .chip', {hasText:NAME}).first().click();
  await p.locator('dialog.scope-dialog').waitFor({state:'detached',timeout:10000});
  const scopeChip=await p.locator('#scopeChip .scope-selected-label').innerText();
  assert.match(scopeChip,new RegExp(NAME.replace('.','\\.')),'the scope must name the uploaded file: '+scopeChip);
  // 5. Ask, and the answer must carry that scope.
  await p.fill('#q','When does Kestrel House open?');
  await p.locator('#send').click();
  await p.waitForFunction(()=>document.querySelector('#send').getAttribute('aria-label')!=='Stop',{timeout:30000});
  const scoped=await p.evaluate(()=>({chips:[...document.querySelectorAll('.meta .chip')].map(e=>e.textContent),body:document.body.innerText}));
  assert.ok(scoped.chips.some(t=>t.includes(NAME)),'the answer must record the scope it was asked under: '+JSON.stringify(scoped.chips));
  await p.screenshot({path:(process.env.CHATIFY_TEST_OUTPUT||'/tmp')+'/a15-scoped-after-reload.png'});
  console.log('upload scope after reload ok',JSON.stringify({listed:chips.filter(t=>t.includes(NAME)),scopeChip,answerChips:scoped.chips}));
 } finally { await b.close(); fs.rmSync(dir,{recursive:true,force:true}); }
})().catch(e=>{console.error(e);process.exit(1)});
