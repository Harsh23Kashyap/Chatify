const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
// His 19 Dec review, P1 item 6c: switching answers through Topics left the previous
// answer's Sources panel open with the wrong count and passage, while switching
// through Chats closed it. Opening a conversation from Topics must close it too.
(async()=>{
 const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
 const p=await b.newPage({viewport:{width:1024,height:664}});
 const root=process.env.CHATIFY_TEST_URL;
 await p.goto(root+'/');
 await p.locator('#q').waitFor();
 await p.fill('#q','What is Chatify?');
 await p.keyboard.press('Enter');
 await p.locator('.thread .srcs .s').first().waitFor({timeout:60000});
 await p.waitForTimeout(600);
 // Open the Sources panel from a citation on the current answer.
 await p.locator('.thread .srcs .s').first().click();
 await p.waitForTimeout(500);
 assert.ok(await p.locator('#app.src').count(),'sources panel is open before switching');
 // Switch to the Topics list and reopen the conversation from there.
 await p.locator('#history-topics').click();
 await p.waitForTimeout(700);
 const row=p.locator('#list .item').first();
 await row.waitFor();
 await row.click();
 await p.waitForTimeout(900);
 assert.equal(await p.locator('#app.src').count(),0,'opening a conversation from Topics closes the previous answer sources panel');
 assert.equal(await p.locator('#sources').isVisible(),false,'the stale sources pane is not left on screen');
 await b.close();
 console.log('PASS opening a conversation from Topics closes the previous answer sources panel');
})().catch(e=>{console.error(e);process.exit(1)});
