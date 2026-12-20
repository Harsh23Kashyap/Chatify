const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const p=await b.newPage({viewport:{width:1280,height:900}});
await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
await p.goto(process.env.CHATIFY_TEST_URL+'/');
await p.locator('#q').waitFor();
// Upload through the real API, then it must be selectable in Source scope.
await p.evaluate(async()=>{const r=await fetch('/api/uploads',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'chat.md',text:'Zebrafish lanterns glow over the harbor at dusk.'})});if(!r.ok)throw new Error('upload failed '+r.status)});
await p.locator('#scopeBtn').click();
const scope=p.locator('dialog.scope-dialog');await scope.waitFor();
assert.match(await scope.innerText(),/Collection: My uploads/);
assert.match(await scope.innerText(),/ready to search/);
await scope.getByRole('button',{name:/chat\.md/}).click();
await p.getByText('Only chat.md').waitFor();
await p.locator('#scopeChip').getByRole('button',{name:'Clear'}).click();
// Add sources lists the upload with a removal control.
await p.locator('#upload').click();
const box=p.getByRole('dialog',{name:'Add sources'});
await box.getByText('Added files').waitFor();
assert.match(await box.innerText(),/chat\.md[\s\S]*text characters/);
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
