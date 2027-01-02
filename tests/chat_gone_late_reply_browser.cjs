// A "chat not found" reply is about the chat the request was made for. If the
// reader has already started a new chat by the time it lands, the reply must be
// dropped: a brand new chat that opens carrying the gone note is a lie about the
// chat on screen, and it happened whenever a slow reply beat the click.
const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
async function exportSavedChat(p) {
  // The streaming placeholder also has class "a", before a chat ID exists.
  await p.locator('#thread .a:not(#live)').first().waitFor({timeout:30000});
  const request=p.waitForRequest('**/api/export?*');
  await p.locator('#exportChat').click();
  await request;
}
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_EXECUTABLE||'/usr/bin/google-chrome',args:['--no-sandbox']});
 // 1. The slow reply lands after the reader has moved on: nothing may be marked.
 {const p=await b.newPage({viewport:{width:1024,height:800}});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  let release;
  const movedOn=new Promise(resolve=>{release=resolve});
  await p.route('**/api/export?*',async r=>{await movedOn;await r.fulfill({status:404,json:{error:'chat not found'}})});
  await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('#q').waitFor();
  await p.locator('#q').fill('What is Chatify?');await p.locator('#send').click();
  const finished=p.waitForEvent('requestfinished',r=>r.url().includes('/api/export?'));
  await exportSavedChat(p);
  await p.locator('#newChat').click();
  await p.locator('#thread .row').first().waitFor({state:'detached'});
  release();
  await finished;
  await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(resolve)));
  assert.equal(await p.locator('.chat-gone-note').count(),0,'a late not-found reply must not mark the new chat gone');
  assert.equal(await p.getByText(/no longer on the server/i).count(),0,'and it must not say so about the new chat');
  assert.equal(await p.locator('#q').inputValue(),'','the new chat starts empty');
  await p.close()}
 // 2. The same reply while the chat is still on screen still marks it.
 {const p=await b.newPage({viewport:{width:1024,height:800}});
  await p.addInitScript(()=>localStorage.setItem('cc_tour','1'));
  await p.route('**/api/export?*',async r=>{await new Promise(x=>setTimeout(x,300));await r.fulfill({status:404,json:{error:'chat not found'}})});
  await p.goto(process.env.CHATIFY_TEST_URL+'/');await p.locator('#q').waitFor();
  await p.locator('#q').fill('What is Chatify?');await p.locator('#send').click();
  await exportSavedChat(p);
  await p.getByText(/no longer on the server/i).waitFor({timeout:10000});
  assert.equal(await p.locator('.chat-gone-note').count(),1,'the chat that is still on screen is marked gone');
  await p.close()}
 await b.close();console.log('PASS gone note only for the chat on screen: late reply dropped after New chat, same-chat reply still marks')})().catch(e=>{console.error(e);process.exit(1)});
