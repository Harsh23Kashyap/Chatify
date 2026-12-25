const{chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright'),assert=require('assert');(async()=>{const b=await chromium.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox']}),p=await b.newPage();await p.addInitScript(()=>{localStorage.setItem('cc_tour','1')});
await p.route('**/api/config',async r=>{const res=await r.fetch();const j=await res.json();j.provider=Object.assign({},j.provider,{type:'openai',model:'gpt-4o-mini',key_present:false});await r.fulfill({response:res,json:j})});
for(const v of [{width:1024,height:664},{width:390,height:844}]){await p.setViewportSize(v);await p.goto((process.env.CHATIFY_TEST_URL||'http://127.0.0.1:18827')+'/');await p.waitForTimeout(1400);
const bar=p.locator('#keyBar');
if(v.width>480){assert(await bar.count()===0,'the header carries the no-key state at '+v.width+', so the full-width banner is gone');}
else{assert(await bar.count()===1,'a narrow window, where the header hides the status, keeps the readiness banner at '+v.width);assert((await bar.innerText()).includes('No API key is available in this session'),'readiness bar wording at '+v.width+': '+(await bar.innerText()));}const badge=await p.locator('#modelBadge').innerText();assert(badge.includes('no key'),'badge does not show the missing key at '+v.width+': '+badge);
if(v.width>480){const bb=await p.locator('#modelBadge').boundingBox();assert(bb&&bb.height>0,'the header status is visible at '+v.width);}
else{const bb=await bar.boundingBox();assert(bb&&bb.height>0,'readiness bar not visible at '+v.width);}await p.screenshot({path:'/downloads/provider-readiness-'+v.width+'.png'});}
await b.close();console.log('PASS providerreadiness/barbeforefirstsend/badgewarning/1024x664/390x844')})().catch(e=>{console.error(e);process.exit(1)});
