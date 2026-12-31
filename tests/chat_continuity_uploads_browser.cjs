const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1280,height:900}});
await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
await p.goto(process.env.CHATIFY_TEST_URL+'/');
await p.locator('#q').waitFor();
// Upload through the real API, then it must be selectable in Source scope.
await p.evaluate(async()=>{const r=await fetch('/api/uploads',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'chat.md',text:'Zebrafish lanterns glow over the harbor at dusk.'})});if(!r.ok)throw new Error('upload failed '+r.status)});
await p.evaluate(()=>{const b=document.querySelector('#scopeBtn');if(b.offsetWidth>0)b.click();else{document.querySelector('#toolsToggle').click();document.querySelector('#toolsScope').click()}});
const scope=p.locator('dialog.scope-dialog');await scope.waitFor();
assert.match(await scope.innerText(),/Collection: My uploads/);
assert.match(await scope.innerText(),/ready to search/);
await scope.getByRole('button',{name:/chat\.md/}).click();
await p.getByText('Only chat.md').waitFor();
await p.locator('#scopeChip').getByRole('button',{name:'Clear'}).click();
// Temporary chats must not offer saved uploads as a selectable scope. If the
// reader opens Add sources anyway, make the persistence boundary explicit.
await p.locator('#tempPill').click();
await p.waitForFunction(()=>document.querySelector('#tempPill').getAttribute('aria-pressed')==='true');
await p.evaluate(()=>{const b=document.querySelector('#scopeBtn');if(b.offsetWidth>0)b.click();else{document.querySelector('#toolsToggle').click();document.querySelector('#toolsScope').click()}});
const temporaryScope=p.locator('dialog.scope-dialog');await temporaryScope.waitFor();
assert.doesNotMatch(await temporaryScope.innerText(),/Collection: My uploads|chat\.md/,'saved uploads do not appear as a temporary-chat scope');
assert.match(await temporaryScope.innerText(),/Saved uploads stay out of temporary chats/);
await temporaryScope.getByRole('button',{name:'Add files or web page'}).click();
const temporaryAddSources=p.getByRole('dialog',{name:'Add sources'});
assert.match(await temporaryAddSources.innerText(),/Added sources are saved, but not used in temporary chats\./);
await temporaryAddSources.getByRole('button',{name:'Done',exact:true}).click();
await p.locator('#tempPill').click();
await p.waitForFunction(()=>document.querySelector('#tempPill').getAttribute('aria-pressed')!=='true');
// Add sources lists the upload with a removal control.
await p.locator('#upload').click();
const box=p.getByRole('dialog',{name:'Add sources'});
await box.getByText('Added files').waitFor();
// The list is filled from /api/uploads after the dialog opens, so the heading is
// there before the row is. Wait for the row itself, bounded, rather than reading
// the dialog's text the moment it appears.
const fileRow=box.locator('.source-upload-list .source-upload-row').filter({hasText:'chat.md'}).first();
try{await fileRow.waitFor({timeout:15000})}catch{throw new Error('waited 15s for the chat.md row in the Add sources list; the dialog showed instead: '+JSON.stringify((await box.innerText()).slice(0,600)))}
assert.match(await fileRow.innerText(),/chat\.md[\s\S]*text characters/);
await box.getByRole('button',{name:'Remove chat.md'}).click();
await box.getByText('No files added yet.').waitFor();
await box.getByRole('button',{name:'Done',exact:true}).click();
// Continuity: answer a question, then the saved list comes back empty
// (session changed). The open chat must be reconciled, not silently stranded.
await p.locator('#q').fill('What is Chatify?');
await p.locator('#send').click();
await p.locator('#thread .row .a').first().waitFor({timeout:30000});
await p.waitForFunction(()=>document.querySelectorAll('#list .item').length>0);
await p.locator('#q').fill('keep this unsent draft');
await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
await p.locator('#history-topics').click();
await p.locator('#history-chats').click();
const missing=p.locator('.history-missing');await missing.waitFor();
assert.match(await missing.innerText(),/isn't in your saved list/);
await missing.getByRole('button',{name:'Start a new chat'}).click();
await p.waitForFunction(()=>document.querySelector('#chatTitle').textContent==='New chat');
assert.equal(await p.locator('#q').inputValue(),'keep this unsent draft');
await b.close();console.log('PASS upload in source scope + list/removal, missing-visible-chat reconciliation keeps draft')})().catch(e=>{console.error(e);process.exit(1)});
