const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('node:assert/strict');
(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']});
const root=process.env.CHATIFY_TEST_URL;
const p=await b.newPage({viewport:{width:1280,height:900}});
// The build page is the visitor's own builder now: it offers an app of their own
// and carries none of the shared configuration editor.
await p.goto(root+'/alpha/build.html');
await p.locator('#buildBrief').waitFor();
assert.equal(await p.locator('#configuration-state, #sec-model input[type=password]').count(),0,'build page carries no shared configuration editor');
assert.equal(await p.locator('script[src="/alpha/settingstop.js"]').count(),0,'build page loads no settings editor');
// The shared app's own configuration page stays read-only and exposes no editor.
await p.goto(root+'/alpha/settings.html');
await p.getByRole('heading',{name:'This shared app is read-only'}).waitFor();
assert.equal(await p.locator('input,textarea,select').count(),0,'read-only page exposes no editor field');
// Every write to the shared configuration fails closed with a reason.
for(const [api,body] of [['/alpha/api/settings',{settings:{model:'must-not-save'}}],['/alpha/api/provider/key',{provider:'openai',key:'fixture-no-real-key'}],['/alpha/api/prompts/save',{key:'answer',text:'must not save',on:true}],['/alpha/api/source-credentials',{openalex:'not-real'}]]){
 const r=await p.request.post(root+api,{data:body});
 assert.equal(r.status(),403,api+' is closed');
 assert.match((await r.json()).error,/read-only|admin|owner/i,api+' says why');
}
// Public config view admits the lock, hides key state, and offers a visitor a build.
const cfg=await (await p.request.get(root+'/alpha/api/config')).json();
assert.equal(cfg.configuration_readonly,true,'config admits read-only');
assert.ok(!('key_present' in cfg.provider),'provider key state is not exposed');
assert.equal(cfg.can_build,true,'a visitor session is offered its own build');
// Visitor-scoped reads need a visitor session
const anon=await b.newContext();
for(const api of ['/alpha/api/provider/status','/alpha/api/provider/key','/alpha/api/budget','/alpha/api/scopes']){
 const r=await anon.request.get(root+api);
 assert.equal(r.status(),403,api+' is closed without a visitor session');
}
const scopes=await anon.request.get(root+'/alpha/api/scopes');
assert.match((await scopes.json()).error,/Open the chat page first/,'scopes says how to start a session');
await anon.close();
// Public chat and health stay open
assert.equal((await p.request.get(root+'/alpha/api/health')).status(),200,'health stays open');
await p.goto(root+'/alpha/');await p.locator('#q').waitFor();
assert.equal((await p.request.get(root+'/alpha/api/scopes')).status(),200,'visitor reads open after the chat page sets the session');
await b.close();console.log('PASS shared read-only surface: settings.html stays a notice, build.html is the visitor builder, every shared configuration write fails closed with a reason, key state hidden, public chat and health open')})().catch(e=>{console.error(e);process.exit(1)});
