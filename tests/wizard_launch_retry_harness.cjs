// Behavioral harness for the guided wizard's save-and-start retry (build.js).
// Runs build.js with a stub DOM + scripted fetch; no browser or network needed.
// Usage: node wizard_launch_retry_harness.cjs <retry-ticket|expired-review>
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const scenario=process.argv[2]||'retry-ticket';
const calls=[],probes=[];let saveN=0;
const elements=new Map();
function mkEl(sel){return trackClasses({sel,listeners:{},children:[],hidden:false,disabled:false,textContent:'',innerText:'',href:'',value:'',open:false,style:{},dataset:{},className:'',attrs:{},classes:new Set(),
 get firstElementChild(){return this.children[0]},
 addEventListener(t,f){this.listeners[t]=f},removeEventListener(){},append(...c){this.children.push(...c)},replaceChildren(...c){this.children=c},appendChild(c){this.children.push(c)},
 setAttribute(k,v){this.attrs[k]=String(v);if(k==='href')this.href=String(v)},removeAttribute(k){delete this.attrs[k];if(k==='href')this.href=''},getAttribute(k){return Object.prototype.hasOwnProperty.call(this.attrs,k)?this.attrs[k]:null},
 classList:{add(){},remove(){},toggle(){},contains(){return false}},querySelector(){return mkEl('q')},querySelectorAll(){return[]},
 click(){},focus(){},blur(){},scrollIntoView(){},closest(){return null},remove(){},dispatchEvent(){return true}});}
function qs(sel){if(!elements.has(sel))elements.set(sel,mkEl(sel));return elements.get(sel);}
function trackClasses(node){node.classes=new Set();node.classList={add:(...c)=>c.forEach(x=>node.classes.add(x)),remove:(...c)=>c.forEach(x=>node.classes.delete(x)),toggle(){},contains:c=>node.classes.has(c)};return node;}
global.window=global;
global.addEventListener=()=>{};
global.removeEventListener=()=>{};
global.document={getElementById:()=>null,querySelector:qs,querySelectorAll:sel=>/build-step$|build-screen/.test(sel)?Array.from({length:6},()=>mkEl(sel)):[] ,createElement:t=>mkEl(t),createTextNode:t=>({nodeValue:String(t),textContent:String(t)}),addEventListener(){},removeEventListener(){},body:mkEl('body'),documentElement:mkEl('html'),hidden:false,visibilityState:'visible'};
global.localStorage={getItem:()=>null,setItem(){},removeItem(){}};
global.sessionStorage={_d:{},getItem(k){return this._d[k]||null},setItem(k,v){this._d[k]=v},removeItem(k){delete this._d[k]}};
global.location={href:'',hash:'',reload(){},origin:'https://demo.test',pathname:'/build.html'};
const historyCalls=[];
global.history={replaceState(...a){historyCalls.push(a)},pushState(){}};
global.matchMedia=()=>({matches:false,addEventListener(){},removeEventListener(){}});
global.requestAnimationFrame=f=>setTimeout(f,0);
global.scrollTo=()=>{};
global.navigator={clipboard:{writeText:async()=>{}}};
function respond(ok,payload,status){return{ok,status:status||(ok?200:400),json:async()=>payload,text:async()=>JSON.stringify(payload)};}
global.fetch=async(url,opts={})=>{
 // Mirror the hosted base shim (chatify/server.py BASE_SHIM): it prefixes any
 // string URL starting with "/" that is not already under the app base.
 if(global.CC_APP_BASE&&typeof url==='string'&&url.charAt(0)==='/'){const b=global.CC_APP_BASE;if(url.indexOf(b+'/')!==0&&url!==b)url=b+url;}
 const body=opts.body?JSON.parse(opts.body):{};
 // Independent owner-default status reads do not belong to this harness's
 // mutation-order contract. Model their real GET payload without consuming a
 // save/launch scripted response; never hide default-clear POST mutations.
 if(String(url).endsWith('/api/settings/build/default')&&(!opts.method||opts.method==='GET'))return respond(true,{default:null});
 if(String(url).endsWith('/api/settings'))return respond(true,{settings:{provider:'mock'},can_build:true});
 if(String(url).endsWith('/api/provider/status'))return respond(true,{keys:{}});
 if(String(url).includes('/api/settings/versions')){
  // A read, not part of the mutation contract. The shared demo answers a read-only 403.
  if(scenario.startsWith('versions-readonly'))return respond(false,{error:'Shared gallery configuration is read-only. Public chat remains available.'},403);
  return respond(true,{versions:[]});
 }
 if(String(url).endsWith('/api/nerds')){
  return respond(true,{workspaces:[1,2,5,7,9].map(i=>({id:'ws-'+i,url:'/w/ws-'+i+'/',running:true}))});
 }
 if(/\/w\/[^/]+\/api\/config/.test(String(url))){
  // The step-5 liveness probe. Only this harness answers it deliberately.
  probes.push(String(url));
  return scenario==='workspace-unavailable'||scenario==='base-prefixed-dead'?respond(false,{error:'not found'},404):respond(true,{});
 }
 calls.push({url:String(url),body});
 if(!String(url).includes('/api/settings/build/'))return respond(true,{});
 const ep=String(url).split('/api/settings/build/')[1];
 if(scenario==='back-and-return'){
  if(ep==='draft')return respond(true,{id:'d1'});
  if(ep==='review')return respond(true,{ticket:'R9',config:{app:{title:'Garden'},appearance:{},api_suggestions:[]}});
  return respond(true,{});
 }
 if(scenario==='retry-ticket'){
  if(ep==='save')return respond(true,{launch_ticket:'L1'});
  if(ep==='launch'&&body.ticket==='L1')return respond(false,{error:'Preview could not start',retry_ticket:'L2'});
  if(ep==='launch'&&body.ticket==='L2')return respond(true,{workspace:'ws-1',title:'Garden',url:'/w/ws-1/'});
  return respond(false,{error:'unexpected '+ep});
 }
 if(scenario==='start-wires-url'){
  if(ep==='start')return respond(true,{id:'cccccccccccccccccccccccccccccccc',state:'running',calls:1,completed:0,total:30,parts:[]});
  if(ep==='job')return respond(true,{id:'cccccccccccccccccccccccccccccccc',state:'running',calls:1,completed:0,total:30,parts:[]});
  return respond(true,{});
 }
 if(scenario==='workspace-unavailable'||scenario==='workspace-live'){
  if(ep==='save')return respond(true,{launch_ticket:'L5'});
  if(ep==='launch'&&body.ticket==='L5')return respond(true,{workspace:'ws-5',title:'Garden',url:'/w/ws-5/'});
  return respond(false,{error:'unexpected '+ep});
 }
 if(scenario.startsWith('versions-readonly')){
  if(ep==='save')return respond(true,{launch_ticket:'L7'});
  if(ep==='launch'&&body.ticket==='L7')return respond(true,{workspace:'ws-7',title:'Garden',url:'/w/ws-7/'});
  return respond(false,{error:'unexpected '+ep});
 }
 if(scenario==='base-prefixed-live'||scenario==='base-prefixed-dead'){
  if(ep==='save')return respond(true,{launch_ticket:'L9'});
  if(ep==='launch'&&body.ticket==='L9')return respond(true,{workspace:'ws-9',title:'Garden',url:'/w/ws-9/'});
  return respond(false,{error:'unexpected '+ep});
 }
 if(scenario==='expired-review'){
  if(ep==='save'){saveN++;if(saveN===1)return respond(false,{error:'Review expired or unavailable'});}
  if(ep==='review')return respond(true,{ticket:'R2',config:{app:{title:'Garden'}}});
  if(ep==='save')return respond(true,{launch_ticket:'L3'});
  if(ep==='launch'&&body.ticket==='L3')return respond(true,{workspace:'ws-2',title:'Garden',url:'/w/ws-2/'});
  return respond(false,{error:'unexpected '+ep});
 }
 throw new Error('unknown scenario');
};
const baseScenario=scenario==='base-prefixed-live'||scenario==='base-prefixed-dead';
if(baseScenario){global.CC_APP_BASE='/chatify';global.location.origin='https://demo.test';}
const src=fs.readFileSync(path.join(__dirname,'..','chatify','web','build.js'),'utf8');
eval(src);
(async()=>{
 const save=qs('#reviewSave');assert(save.listeners.click,'wizard save button handler registered');
 if(scenario==='retry-ticket'||scenario==='expired-review')await save.listeners.click();
 if(scenario==='retry-ticket'){
  const eps=calls.map(c=>c.url.split('/api/settings/build/')[1]);
  assert.deepEqual(eps.slice(0,2),['save','launch'],'save then first launch attempt');
  assert.equal(calls[1].body.ticket,'L1');
  const err=qs('#reviewError');
  assert.equal(err.hidden,false,'error surfaced after failed start');
  assert.equal(save.textContent,'Retry opening preview','retry action is labeled');
  assert(err.textContent.includes('Your app was saved'),'save state shown: '+err.textContent);
  await save.listeners.click();
  const launches=calls.filter(c=>c.url.endsWith('/launch'));
  assert.equal(launches.length,2,'second click retries the start, not the save');
  assert.equal(launches[1].body.ticket,'L2','retry uses the server re-issued ticket');
  assert.equal(calls.filter(c=>c.url.endsWith('/save')).length,1,'no second save with a consumed review ticket');
  await new Promise(setImmediate);
  assert(qs('#yourappTitle').textContent.includes('is running'),'app shown running after retry');
  assert(sessionStorage._d.cc_build_ws.includes('ws-1'),'workspace persisted for restore');
 }
 if(scenario==='start-wires-url'){
  const start=qs('#buildStart');assert(start.listeners.click,'wizard build-start handler registered');
  await start.listeners.click();
  await new Promise(r=>setTimeout(r,50));
  assert(calls.some(c=>c.url.endsWith('/start')),'build start posted');
  assert(historyCalls.some(a=>String(a[2]).includes('?job='+'c'.repeat(32))),'job id written into the URL for resume: '+JSON.stringify(historyCalls));
 }
 if(scenario==='expired-review'){
  const eps=calls.map(c=>c.url.split('/api/settings/build/')[1]);
  assert.deepEqual(eps,['save','review','save','launch'],'expired review ticket re-reviews once then saves and starts');
  assert.equal(calls[2].body.ticket,'R2','second save uses the fresh review ticket');
  await new Promise(setImmediate);
  assert(qs('#yourappTitle').textContent.includes('is running'),'app shown running after recovery');
 }
 if(scenario==='back-and-return'){
  sessionStorage._d['cc_build_setup_v2:']=JSON.stringify({brief:'A gardening assistant',matchedBrief:'A gardening assistant',sources:['local_files']});
  qs('#buildBrief').value='A gardening assistant';
  qs('#buildToSources').listeners.click();
  qs('#buildStarter').listeners.click&&await qs('#buildStarter').listeners.click();
  await new Promise(r=>setTimeout(r,50));
  assert.equal(calls.filter(c=>c.url.endsWith('/review')).length,1,'review opened once');
  await qs('#reviewBack').listeners.click();
  assert.equal(qs('#buildReturnReview').hidden,false,'return-to-draft offered on Sources after Back');
  await qs('#buildReturnReview').listeners.click();
  await new Promise(r=>setTimeout(r,50));
  assert.equal(calls.filter(c=>c.url.endsWith('/review')).length,2,'return re-opens the review without a rebuild');
  assert.equal(calls.filter(c=>c.url.endsWith('/start')).length,0,'no new model build started');
 }
 if(scenario==='workspace-unavailable'){
  await save.listeners.click();
  await new Promise(r=>setTimeout(r,400));
  assert.equal(probes.length,1,'the workspace is probed once: '+JSON.stringify(probes));
  assert.equal(qs('#yourappTitle').textContent,'Garden is not available','a workspace that does not answer is not called running');
  assert.equal(qs('#yourappOpen').href,'','the dead open link loses its href');
  assert.equal(qs('#yourappOpen').getAttribute('aria-disabled'),'true','the dead open link is marked unavailable');
  assert.equal(qs('#iterPrompts').href,'','the dead configuration link loses its href');
  assert(qs('#yourappSub').textContent.includes('not answering'),'the reader is told why: '+qs('#yourappSub').textContent);
  assert(!/your saved data[^.]*unchanged/i.test(qs('#yourappSub').textContent),'the dead-workspace copy does not promise the saved data survived: '+qs('#yourappSub').textContent);
  // A5: an expired workspace gets a recovery panel, not dead links alone, and
  // every control that talks to the dead workspace is switched off.
  assert.equal(qs('#yourappExpired').hidden,false,'expired panel shown for a dead workspace');
  assert.equal(qs('#iterBuilder').disabled,true,'full Configuration button disabled for a dead workspace');
  assert.equal(qs('#checkSources').disabled,true,'evidence check disabled for a dead workspace');
  assert.equal(typeof qs('#expiredRestart').listeners.click,'function','restart-from-draft action wired');
  assert.equal(typeof qs('#expiredDownload').listeners.click,'function','download ZIP action wired');
  assert.equal(typeof qs('#expiredRecheck').listeners.click,'function','recheck action wired');
 }
 if(scenario.startsWith('versions-readonly')){
  if(scenario==='versions-readonly-workspace'){
   await save.listeners.click();
   await new Promise(r=>setTimeout(r,200));
  }
  await qs('#publishBack').listeners.click();
  await new Promise(r=>setTimeout(r,150));
  const box=qs('#versionList');const p=box.children[0];assert(p,'the versions panel rendered a message');
  const flat=((p.textContent||'')+((p.children||[]).map(c=>(c.textContent||'')).join('')));
  assert(!/read-only/i.test(flat),'the shared-gallery sentence is not printed in the builder: '+flat);
  if(scenario==='versions-readonly-workspace'){
   const link=(p.children||[]).find(c=>c.href);
   assert(link,'a link to the workspace builder is offered: '+flat);
   // The versions-panel link now carries #versions so it opens the builder on the
   // Versions step instead of step 1 (build.js loadVersions()). The workspace
   // launch link (#yourappOpen) is deliberately unchanged and still carries ws.url
   // with no fragment, which the workspace-live and base-prefixed-live scenarios pin.
   assert.equal(link.href,'/w/ws-7/build.html#versions','the versions link opens the builder on the Versions step inside the workspace');
  } else {
   assert.equal(p.textContent,'Versions are saved in a workspace when you start one. Nothing has been saved for this app yet.','the no-workspace wording is used when there is nothing to link to');
  }
 }
 if(baseScenario){
  await save.listeners.click();
  await new Promise(r=>setTimeout(r,400));
  assert.equal(probes.length,1,'the workspace is probed once, not skipped: '+JSON.stringify(probes));
  assert.equal(probes[0],'https://demo.test/w/ws-9/api/config','the probe reaches the workspace itself, not the app prefix: '+probes[0]);
  if(scenario==='base-prefixed-live'){
   assert.equal(qs('#yourappTitle').textContent,'Garden is running','a live workspace behind a base prefix is called running');
   assert.equal(qs('#yourappOpen').href,'/w/ws-9/','the open link keeps its href');
   assert.equal(qs('#yourappOpen').getAttribute('aria-disabled'),null,'no unavailable marking on a live workspace');
  } else {
   assert.equal(qs('#yourappTitle').textContent,'Garden is not available','a dead workspace behind a base prefix is not called running');
   assert.equal(qs('#yourappOpen').href,'','the dead open link loses its href');
   assert(qs('#yourappSub').textContent.includes('not answering'),'the reader is told why: '+qs('#yourappSub').textContent);
  }
 }
 if(scenario==='workspace-live'){
  await save.listeners.click();
  await new Promise(r=>setTimeout(r,400));
  assert.equal(probes.length,1,'the workspace is probed once: '+JSON.stringify(probes));
  assert.equal(qs('#yourappTitle').textContent,'Garden is running','a workspace that answers is called running');
  assert.equal(qs('#yourappOpen').href,'/w/ws-5/','the open link keeps its href');
  assert.equal(qs('#yourappOpen').getAttribute('aria-disabled'),null,'no unavailable marking on a live workspace');
  assert.equal(qs('#yourappExpired').hidden,true,'expired panel stays hidden for a live workspace');
 }
 console.log(JSON.stringify(calls.map(c=>c.url)));console.log('PASS',scenario,calls.map(c=>c.url.split('/').pop()+'('+(c.body.ticket||'')+')').join(' '));
})().catch(e=>{console.error(e);console.error('CALLS:',JSON.stringify(calls.map(c=>c.url)));process.exit(1)});
