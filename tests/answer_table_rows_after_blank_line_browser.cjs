// A table row must not escape the table because the answer put a blank line
// between rows. The 19 Dec review's FitChat answer kept its header and first
// row in the table and dropped the rest to paragraphs with literal pipes.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
const answer=[
 '| **Detail** | **Information** |','| --- | --- |',
 '| Moderate | 150 minutes [1] |','','| Vigorous | 75 minutes [1] |','',
 '| Spread | Across the week [1] |','','A closing sentence [1].'].join('\n');
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1280,height:900}});
 await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
 await p.route('**/api/chats*',r=>r.fulfill({json:[]}));
 await p.route('**/api/ask-stream',r=>r.fulfill({contentType:'application/x-ndjson',body:JSON.stringify({type:'done',data:{id:'t1',question:'Compare',answer,evidence:[{n:1,title:'Source',url:'https://example.invalid'}]}})+'\n'}));
 await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('.hero').waitFor();await p.waitForTimeout(500);
 await p.locator('#q').fill('Compare the guidance in a two-column table');await p.locator('#send').click();
 await p.locator('.answer-table').first().waitFor({timeout:15000});
 const rows=await p.locator('.answer-table tbody tr').count();
 assert.equal(rows,3,`the table kept ${rows} of its 3 body rows`);
 const leaked=await p.evaluate(()=>[...document.querySelectorAll('.a p')].filter(n=>n.textContent.includes('|')).map(n=>n.textContent));
 assert.deepEqual(leaked,[],'no table row leaked out as a paragraph with pipes: '+JSON.stringify(leaked));
 const closing=await p.evaluate(()=>[...document.querySelectorAll('.a p')].some(n=>n.textContent.includes('A closing sentence')));
 assert(closing,'the prose after the table still renders');
 await p.close();await b.close();console.log('PASS a blank line between table rows does not end the table')})().catch(e=>{console.error(e);process.exit(1)});
