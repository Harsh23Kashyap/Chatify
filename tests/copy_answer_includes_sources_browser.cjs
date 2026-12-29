// A copied answer kept its bracketed markers but lost the cards that explain them, so
// "[1]" identified nothing once pasted (19 Dec review, copy spot check). Copy now
// carries a Sources list with each title and URL.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
const turn={id:'t1',question:'Where does it meet?',answer:'It meets on Tuesday at 8:15 AM [1].',
 evidence:[{n:1,title:'Willow Walk Club notes',url:'https://example.invalid/willow'}]};
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const ctx=await b.newContext({viewport:{width:1280,height:900},permissions:['clipboard-read','clipboard-write']});
 const p=await ctx.newPage();
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:turn})+'\n'}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('.hero').waitFor();await p.waitForTimeout(500);
 await p.locator('#q').fill('Where does the club meet?');await p.locator('#send').click();
 const copy=p.locator('button.copy').first();
 await copy.waitFor({timeout:20000});
 await copy.click();
 await p.waitForFunction(()=>/copied/i.test(document.querySelector('.copy-status')?.textContent||''),null,{timeout:10000});
 const text=await p.evaluate(()=>navigator.clipboard.readText());
 assert(text.includes('Tuesday at 8:15 AM [1]'),'the answer is copied: '+text.slice(0,120));
 assert(text.includes('Sources'),'the copy names a sources list: '+text.slice(0,200));
 assert(text.includes('[1] Willow Walk Club notes'),'the source title travels with the marker');
 assert(text.includes('https://example.invalid/willow'),'the source URL travels too');
 await ctx.close();await b.close();
 console.log('PASS copying an answer carries its sources')})().catch(e=>{console.error(e);process.exit(1)});
