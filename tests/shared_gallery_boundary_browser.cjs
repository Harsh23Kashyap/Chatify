const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
async function checkStaticLayouts(page, root) {
  await page.setViewportSize({width:1024,height:640});
  await page.goto(root+'/');
  const cards=page.locator('a.g-card');
  assert.equal(await cards.count(),2);
  const bounds=await cards.evaluateAll(links=>links.map(link=>{
    const desc=link.querySelector('.g-tag'), action=link.querySelector('.g-open');
    const rect=link.getBoundingClientRect();
    return {x:rect.x,y:rect.y,clipped:link.scrollWidth>link.clientWidth,
      descSize:getComputedStyle(desc).fontSize,descOpacity:getComputedStyle(desc).opacity,
      label:link.getAttribute('aria-label'),text:action.textContent.trim(),
      arrowCount:link.querySelectorAll('.g-arrow').length,
      arrowInAction:action.querySelector('.g-arrow').getBoundingClientRect().width>0};
  }));
  assert.equal(bounds[0].y,bounds[1].y);
  assert(bounds[0].x<bounds[1].x,'the cards form two columns');
  for(const card of bounds){
    assert(!card.clipped);
    assert.equal(card.descSize,'14px');
    assert.equal(card.descOpacity,'1');
    assert.equal(card.text,card.label);
    assert.equal(card.arrowCount,1);
    assert(card.arrowInAction);
  }

  const search=page.locator('#gallerySearch');
  await search.fill('Plain Beta');
  assert.equal(await page.locator('.g-card:visible').count(),1);
  assert.equal(await page.locator('.g-starter:visible').count(),1);
  await search.clear();
  assert.equal(await page.locator('.g-card:visible').count(),2);

  await page.goto(root+'/alpha/settings.html');
  const gate=page.getByRole('navigation',{name:'Available actions'}).getByRole('link');
  const centers=await gate.evaluateAll(links=>links.map(link=>{
    const {y,height}=link.getBoundingClientRect();
    return y+height/2;
  }));
  assert.equal(centers.length,3);
  assert(Math.max(...centers)-Math.min(...centers)<1,'gate actions share a row');
  assert.equal(await page.locator('header .brand img').count(),1);
  assert.equal(await page.getByRole('link',{name:'Back to public chat'}).getAttribute('href'),'/alpha/');

  await page.goto(root+'/alpha/run-locally.html');
  const steps=page.locator('.rl-step');
  assert.deepEqual(await steps.getByRole('heading').allTextContents(),
    ['1. Install uv','2. Start Chatify','3. Open Chatify']);
  assert(await steps.evaluateAll(elements=>elements.every(el=>el.getBoundingClientRect().bottom<=innerHeight)));
  const install=steps.first();
  assert.deepEqual(await install.locator('.rl-cmd:visible code').evaluateAll(nodes=>nodes.map(node=>node.id)),['uvInstallUnix']);
  await page.getByLabel('Windows PowerShell').check();
  assert.deepEqual(await install.locator('.rl-cmd:visible code').evaluateAll(nodes=>nodes.map(node=>node.id)),['uvInstallWindows']);
  for(const command of await page.locator('.rl-cmd').all()){
    const id=await command.locator('code').getAttribute('id');
    assert.equal(await command.getByRole('button',{name:'Copy',includeHidden:true}).getAttribute('data-copy'),id);
  }
  await page.setViewportSize({width:430,height:800});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Run locally does not clip');
}
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'/usr/bin/google-chrome',args:['--no-sandbox']}),a=await b.newContext({viewport:{width:1280,height:960},reducedMotion:'reduce'}),other=await b.newContext({viewport:{width:1280,height:960}});const p=await a.newPage(),q=await other.newPage();await a.route('https://**',r=>r.abort());await other.route('https://**',r=>r.abort());
const root=process.env.CHATIFY_TEST_URL;
await checkStaticLayouts(p,root);
await p.setViewportSize({width:1280,height:960});
await p.goto(root+'/');await p.getByRole('link',{name:'Open public chat',exact:true}).waitFor();await p.screenshot({path:require('path').join(process.env.CHATIFY_TEST_OUTPUT||'/tmp','chatify-shared-boundary-gallery.png')});await p.goto(root+'/alpha/settings.html');await p.getByRole('heading',{name:'This shared app is read-only'}).waitFor();assert.equal(await p.locator('input,textarea,button').count(),0);assert.equal(await p.getByRole('link',{name:'Open public chat'}).getAttribute('href'),'/alpha/');await p.screenshot({path:require('path').join(process.env.CHATIFY_TEST_OUTPUT||'/tmp','chatify-shared-boundary-notice.png')});await p.getByRole('link',{name:'Open public chat'}).click();await p.locator('#q').waitFor();await p.waitForFunction(()=>document.querySelector('#noteText').textContent.includes('app building are read-only'));for(let i=0;i<11;i++)await p.getByRole('button',{name:'Next',exact:true}).click();await p.getByRole('heading',{name:'Run your own app',exact:true}).waitFor();assert.ok((await p.locator('.cc-tour').innerText()).includes('app building and imports are read-only'));await p.screenshot({path:require('path').join(process.env.CHATIFY_TEST_OUTPUT||'/tmp','chatify-lock-copy-tour.png')});await p.getByRole('button',{name:'Skip',exact:true}).click();assert.equal(await p.locator('.cc-tour').count(),0);await p.reload();await p.locator('#q').waitFor();assert.equal(await p.locator('.cc-tour').count(),0);assert.equal((await(await p.request.get(root+'/alpha/api/theme')).json()).can_edit,false);const denied=await p.request.post(root+'/alpha/api/prompts/save',{data:{key:'question_check',text:'must not save'}});assert.equal(denied.status(),403);const budget=await p.request.get(root+'/alpha/api/budget');assert.equal(budget.status(),403);
await p.locator('#q').fill('What is Alpha App?');await p.getByRole('button',{name:'Send',exact:true}).click();await p.waitForFunction(()=>document.querySelector('#thread .a')&&!document.querySelector('#live'),null,{timeout:15000});assert.ok((await p.locator('#thread .a').innerText()).includes('Docs about Alpha App'));assert.ok(!(await p.locator('#thread .a').innerText()).includes('Returned record metadata'));assert.ok(!(await p.locator('#thread .a').innerText()).includes('Passage:'));await p.screenshot({path:require('path').join(process.env.CHATIFY_TEST_OUTPUT||'/tmp','chatify-shared-boundary-public-chat.png')});const chats=await(await p.request.get(root+'/alpha/api/chats')).json();assert.equal(chats.length,1);
await q.goto(root+'/alpha/');await q.locator('#q').waitFor();assert.deepEqual(await(await q.request.get(root+'/alpha/api/chats')).json(),[]);await q.goto(root+'/alpha/settings.html');await q.getByRole('heading',{name:'This shared app is read-only'}).waitFor();assert.equal((await q.request.post(root+'/alpha/api/provider/key',{data:{provider:'openai',key:'fixture-no-real-key'}})).status(),403);
console.log('PASS actual local gallery proxy: bothvisitorssharedwrites403, readonlynoticepixels/publicchatmockanswer, pervisitorchat isolation, keymanagementread/writeclosed. tour dismissal and same-browser reload persist despite shared guide write403. Zero externalprovider/source calls.');await b.close()})().catch(e=>{console.error(e);process.exit(1)});
