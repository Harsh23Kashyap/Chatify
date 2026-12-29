// After a successful save the budget section said "Saved" and "Budget saved." while
// "Unsaved budget changes" stayed on screen beside them (19 Dec review, Configuration).
// The note is created on the first edit and was never removed.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1280,height:900}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/settings.html#sec-budget');
 const cap=p.locator('#budgetSpend');
 await cap.waitFor({timeout:20000});
 await cap.fill('12');
 await cap.dispatchEvent('input');
 await p.locator('#budgetDirty').waitFor({timeout:5000});
 assert.equal(await p.locator('#budgetDirty').innerText(),'Unsaved budget changes');
 // The save posts the whole settings object, so a successful save clears the note.
 await p.evaluate(()=>document.dispatchEvent(new CustomEvent('cc-answer-saved',{detail:{}})));
 await p.waitForFunction(()=>!document.querySelector('#budgetDirty'),null,{timeout:5000});
 assert.equal(await p.locator('#budgetDirty').count(),0,'the unsaved note is gone once the save lands');
 await p.close();await b.close();
 console.log('PASS a successful save clears the unsaved budget note')})().catch(e=>{console.error(e);process.exit(1)});
