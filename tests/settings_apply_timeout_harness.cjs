// Behavioral harness for Configuration -> Apply and the provider timeout field.
// Runs chatify/web/settings.js with a stub DOM + scripted fetch; no browser, no network.
// Usage: node settings_apply_timeout_harness.cjs <persists|conflict-retries|write-fails>
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const scenario=process.argv[2]||'persists';
const elements=new Map(), writes=[], stateReads=[], created=[];
function mkEl(sel){const n={sel,listeners:{},children:[],hidden:false,disabled:false,value:'',textContent:'',innerHTML:'',className:'',style:{setProperty(){},getPropertyValue(){return ''},removeProperty(){}},dataset:{},attrs:{},options:[],selectedIndex:0,checked:false,
 addEventListener(t,f){this.listeners[t]=f},removeEventListener(){},append(...c){this.children.push(...c)},replaceChildren(...c){this.children=c},appendChild(c){this.children.push(c)},
 setAttribute(k,v){this.attrs[k]=String(v)},removeAttribute(k){delete this.attrs[k]},getAttribute(k){return Object.prototype.hasOwnProperty.call(this.attrs,k)?this.attrs[k]:null},
 classList:{add(){},remove(){},toggle(){},contains(){return false}},querySelector(){return mkEl('q')},querySelectorAll(){return[]},closest(){return null},
 click(){if(this.listeners.click)return this.listeners.click.call(this,{preventDefault(){}})},focus(){},blur(){},scrollIntoView(){},remove(){},dispatchEvent(){return true},
 getClientRects(){return[]},offsetParent:null,insertAdjacentHTML(){},cloneNode(){return mkEl(this.sel)},after(){},before(){},prepend(){},insertBefore(){},matches(){return false},hasAttribute(k){return Object.prototype.hasOwnProperty.call(this.attrs,k)}};return n}
function qs(sel){if(!elements.has(sel))elements.set(sel,mkEl(sel));return elements.get(sel)}
global.window=global;
global.addEventListener=()=>{};global.removeEventListener=()=>{};
const domReady=[];
global.document={getElementById:id=>qs('#'+id),querySelector:qs,querySelectorAll:()=>[],createElement:t=>{const n=mkEl(t);created.push(n);return n},createTextNode:t=>({nodeValue:String(t),textContent:String(t)}),addEventListener(t,f){if(t==='DOMContentLoaded'||t==='load')domReady.push(f)},removeEventListener(){},dispatchEvent(){return true},body:mkEl('body'),documentElement:mkEl('html'),hidden:false,visibilityState:'visible'};
global.__fire=async t=>{for(const f of domReady)await f();};
global.localStorage={getItem:()=>null,setItem(){},removeItem(){}};
global.sessionStorage={getItem:()=>null,setItem(){},removeItem(){}};
global.location={href:'',hash:'',reload(){},origin:'https://demo.test'};
global.history={replaceState(){},pushState(){}};
global.matchMedia=()=>({matches:false,addEventListener(){},removeEventListener(){}});
global.requestAnimationFrame=f=>setTimeout(f,0);
global.setTimeout=setTimeout;global.clearTimeout=clearTimeout;
global.scrollTo=()=>{};
global.navigator={clipboard:{writeText:async()=>{}}};
global.CCDialog={confirm:async()=>true};
global.CustomEvent=class{constructor(t,o){this.type=t;this.detail=o&&o.detail}};
global.MutationObserver=class{observe(){}disconnect(){}takeRecords(){return[]}};
global.IntersectionObserver=class{observe(){}disconnect(){}};
global.ResizeObserver=class{observe(){}disconnect(){}};
global.getComputedStyle=()=>({getPropertyValue:()=>''});
function respond(ok,payload,status){return{ok,status:status||(ok?200:400),json:async()=>payload,text:async()=>JSON.stringify(payload)}}
const settings={provider:'openai',model:'gpt-4o-mini',base_url:'',temperature:0.2,max_output_tokens:4096,top_k:4,query_rewrite:false};
global.fetch=async(url,opts={})=>{
 const u=String(url), body=opts.body?JSON.parse(opts.body):{};
 if(u.endsWith('/api/configuration-state')){
  if(!opts.method){stateReads.push(true);return respond(true,{config:{provider:{type:'openai',model:'gpt-4o-mini',timeout:120}},revision:stateReads.length===1?'r1':'r2',restart_required:false})}
  writes.push(body);
  if(scenario==='conflict-retries'&&writes.length===1)return respond(false,{error:'Workspace changed. Reload Configuration before saving.'},409);
  if(scenario==='write-fails')return respond(false,{error:'Only the app owner can save configuration'},403);
  return respond(true,{revision:'r2',restart_required:true});
 }
 if(u.endsWith('/api/settings')){return respond(true,{settings:Object.assign({},settings,{timeout:120}),can_edit:true,can_build:true,providers:['openai']})}
 if(u.includes('/api/provider/status'))return respond(true,{keys:{}});
 if(u.includes('/api/provider/models'))return respond(true,{models:['gpt-4o-mini'],note:''});
 if(u.includes('/api/theme'))return respond(true,{theme:{mode:'light',light:{},dark:{}},meta:{default:{title:'Forest',light:{},dark:{}},presets:{},enums:{},fonts:{system:'System'}}});
 if(u.includes('/api/states'))return respond(true,{states:[]});
 if(u.includes('/api/config'))return respond(true,{app:{title:'Garden',tagline:'Answers',examples:[],footer:'',placeholder:'Ask'},sources:[],can_edit:true});
 return respond(true,{});
};
let src=fs.readFileSync(path.join(__dirname,'..','chatify','web','settings.js'),'utf8');
src=src.replace('init().then(','global.__initPromise=init(); global.__initPromise.then(');
eval(src);
process.on('unhandledRejection',e=>console.error('BOOT REJECT:',e&&e.message||e));
process.on('unhandledRejection',e=>console.error('BOOT REJECT:',e&&e.message||e));
(async()=>{
 // settings.js exposes the timeout writer and the sentence it produces, so this
 // harness tests the behaviour Apply depends on without a full browser.
 const applySrc=fs.readFileSync(path.join(__dirname,'..','chatify','web','settings.js'),'utf8');
 assert(/saveProviderTimeout\(timeoutInput\.value\)/.test(applySrc),'Apply writes the timeout the reader typed');
 assert(/extra=providerTimeoutNote\(r\)/.test(applySrc),'Apply reports through the one shared sentence');
 const save=global.CCProviderTimeoutSave, note=global.CCProviderTimeoutNote;
 assert(save,'the timeout writer is exported for tests');
 assert(note,'the timeout sentence is exported for tests');
 const r=scenario==='unchanged'?null:await save('121');
 if(scenario==='persists'){
  assert.equal(writes.length,1,'the timeout is written once through the configuration path');
  assert.equal(writes[0].config.provider.timeout,121,'the write carries the typed timeout');
  assert.equal(writes[0].revision,'r1','the write carries the revision read immediately before it');
  const n=note(r);
  assert(n.includes('Provider timeout saved'),'a saved timeout is reported saved: '+n);
  assert(n.includes('Restart this workspace'),'a saved timeout says it needs a restart: '+n);
 }
 if(scenario==='conflict-retries'){
  assert.equal(writes.length,2,'a revision conflict is retried once');
  assert.equal(writes[0].revision,'r1');assert.equal(writes[1].revision,'r2','the retry re-reads the revision');
  assert(note(r).includes('Provider timeout saved'),'the retry succeeds: '+note(r));
 }
 if(scenario==='write-fails'){
  assert.equal(r.ok,false,'a rejected write is reported as not saved');
  assert.equal(r.stored,120,'the failure carries the value the workspace still holds');
  assert.equal(writes.length,1,'a non-conflict failure is not retried');
  const n=note(r);
  assert(n.includes('Provider timeout did not save'),'the sentence names the field that did not save: '+n);
  assert(!n.includes('Provider timeout saved'),'the sentence never claims it saved');
  assert(n.includes('120'),'the sentence states the value the workspace holds: '+n);
 }
 if(scenario==='unchanged'){
  const r2=await save('120');
  assert.equal(writes.length,0,'an unchanged value is not written');
  assert.equal(note(r2),'','an unchanged value adds no sentence');
 }
 console.log('PASS',scenario,'writes='+writes.length);process.exit(0);
})().catch(e=>{console.error(e);console.error('WRITES:',JSON.stringify(writes));process.exit(1)});
