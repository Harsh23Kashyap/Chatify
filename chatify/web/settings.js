(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const NAMES = { mock: "Demo", ollama: "Ollama", openai: "OpenAI", claude: "Claude", gemini: "Gemini", openai_compatible: "Other", minimax: "MiniMax", mimo: "Xiaomi MiMo", deepseek: "DeepSeek", groq: "Groq", openrouter: "OpenRouter", mistral: "Mistral" };
let autoTimer = 0, testBlocked = false, cur = {}, savedAnswer = null, settingsReady = false, canEdit = false, theme = null, saved = null, meta = null, editMode = "light";
const token = localStorage.getItem("cc_token") || "";
async function api(path, body) {
  const h = { "Content-Type": "application/json" }; if (token) h.Authorization = "Bearer " + token;
  const r = await fetch(path, body === undefined ? { headers: h } : { method: "POST", headers: h, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "Request failed"); return d;
}
window.CCSavedFeedback=(button,label)=>{button._savedLabel=label;clearTimeout(button._savedTimer);button.classList.add('save-confirmed');button.textContent='✓ Saved';button._savedTimer=setTimeout(()=>{button.classList.remove('save-confirmed');if(button.textContent==='✓ Saved')button.textContent=label},1400)};
const say = (t, err) => { const m = $("#msg"); m.textContent = t; m.className = "msg" + (err ? " err" : ""); };
const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props)) { if (v === undefined || v === null) continue; if (k === "class") e.className = v; else if (k === "text") e.textContent = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v); } for (const c of kids.flat()) if (c != null) e.append(c.nodeType ? c : document.createTextNode(c)); return e; };

// Active sample and disclosure feedback stops when the visitor asks for less motion.
const sampleMotionMedia=matchMedia("(prefers-reduced-motion:reduce)");
const stopSampleMotion=()=>{if(!sampleMotionMedia.matches&&!["none","calm"].includes(document.documentElement.dataset.motion))return;const host=$("#pvextra");host?._headingAnimation?.cancel();host?.querySelectorAll(".cc").forEach(row=>row._statusAnimation?.cancel());document.querySelectorAll("#seg,#presets,details.grp>.fields,.connection-status-icon,.loaded-source-overview>p,.emoji-tile,.cs-btn").forEach(node=>node._revealMotion?.cancel())};
function revealMotion(node,frames,timing){node._revealMotion?.cancel();node._revealMotion=node.animate(frames,timing);stopSampleMotion()}
sampleMotionMedia.addEventListener("change",stopSampleMotion);
new MutationObserver(stopSampleMotion).observe(document.documentElement,{attributes:true,attributeFilter:["data-motion"]});

/* ---------- model section (unchanged behaviour) ---------- */
function draw() {
  $("#model").value = cur.model || "";const picker=$("#modelPick"),matched=[...picker.options].some(o=>o.value===cur.model);picker.value=matched?cur.model:OTHER;$("#base").value = cur.base_url || ""; $("#temp").value = cur.temperature; $("#outputLimit").value=cur.max_output_tokens||4096; $("#topk").value = cur.top_k; $("#rewrite").checked = !!cur.query_rewrite;
  $("#tv").textContent = (+cur.temperature).toFixed(2); $("#kv").textContent = cur.top_k; sliderVisuals();
  document.querySelectorAll("#seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.p === cur.provider)));
  buildChips();
  provExtras();
  const gated = !canEdit || !settingsReady;
  for (const id of ["model", "apikey", "keysave", "keyclear", "modelPick", "refreshModels", "testconn", "base", "temp", "outputLimit", "topk", "rewrite", "apply", "load", "saveLook", "resetAll", "imp", "exportApp", "checkDocs", "saveBudget"]) {
    const field = $("#" + id);
    if (gated) { field.disabled = true; continue; }
    // #load follows the chosen saved setup (syncDeleteLook); draw() must not re-enable it.
    if (id === "load") continue;
    field.disabled = false;
  } $("#testconn").disabled = !canEdit || testBlocked || $("#testconn").dataset.running==="true";
}
// Endpoint overrides belong to one provider, never silently migrate across providers.
function switchProvider(provider, model = "") {
  const current = read();
  cur = { ...current, provider, model, base_url: current.provider === provider ? current.base_url : "" };
}
const read = () => ({ provider: cur.provider, model: chosenModel(), base_url: $("#base").value.trim(), temperature: +$("#temp").value, max_output_tokens:+$("#outputLimit").value, top_k: +$("#topk").value, query_rewrite: $("#rewrite").checked });
// provider.timeout is an app-file field (a data-workspace-field), not part of the
// answers payload read() builds. Apply is the control a reader reaches for after
// typing it, so Apply writes it through the revision-carrying configuration path
// and, if that write cannot land, says so instead of leaving a value on screen
// that the workspace never stored.
async function saveProviderTimeout(value) {
  if (value === null || value === undefined || String(value).trim() === "") return { ok: true, skipped: true };
  const want = Number(value);
  if (!Number.isFinite(want)) return { ok: false, reason: "the value is not a number" };
  for (let attempt = 0; attempt < 2; attempt++) {
    const state = await api("/api/configuration-state");   // fresh revision, read immediately before the write
    const stored = state.config && state.config.provider ? state.config.provider.timeout : undefined;
    if (Number(stored) === want) return { ok: true, unchanged: true, stored };
    const next = JSON.parse(JSON.stringify(state.config));
    next.provider = next.provider || {};
    next.provider.timeout = want;
    try {
      await api("/api/configuration-state", { config: next, revision: state.revision });
      return { ok: true, stored: want };
    } catch (e) {
      const msg = String((e && e.message) || "the workspace rejected the change");
      if (attempt === 1 || !/change|revision|reload/i.test(msg)) return { ok: false, reason: msg, stored };
    }
  }
  return { ok: false, reason: "the workspace kept changing" };
}

function providerTimeoutNote(r) {
  if (!r || r.skipped || r.unchanged) return "";
  if (r.ok) return " Provider timeout saved. Restart this workspace to apply it.";
  return " Provider timeout did not save: " + r.reason + ". It still reads " + (r.stored === undefined || r.stored === null ? "the previous value" : String(r.stored)) + ".";
}
window.CCProviderTimeoutSave = saveProviderTimeout;
window.CCProviderTimeoutNote = providerTimeoutNote;

let recommendationPrior=null;
function selectRecommendation(provider,model){recommendationPrior={...read()};switchProvider(provider,model);draw();loadModels(true).then(pvFollow);const host=$("#recommendationUndo")||el("div",{id:"recommendationUndo",class:"recommendation-undo",role:"status"});host.replaceChildren(el("span",{text:"Recommendation selected for unsaved answer settings."}),el("button",{type:"button",class:"go ghost",text:"Return to previous model settings",onclick:()=>{if(!recommendationPrior)return;cur={...recommendationPrior};recommendationPrior=null;draw();loadModels(true).then(pvFollow);host.remove();say("Previous model settings restored. Nothing was saved.")}}));$("#sec-model").append(host)}

/* ---------- key, model picker, connection test ---------- */
let keyInfo = {}, modelNote = "";
const OTHER = "__other__";
async function provExtras() {
  const p = cur.provider, k = keyInfo[p] || { needed: !['mock','ollama','openai_compatible'].includes(p), has: false, unknown:true };
  $("#keybox").hidden = p === "mock" || p === "ollama"; { const bl = $("#base").closest("label"); if (bl) bl.hidden = !(p === "ollama" || p === "openai_compatible" || cur.base_url); }
  $("#keyh").textContent = p === "openai_compatible" ? "Only if your server asks for one. Stored on this server only, never shown again." : "Stored on this server only, never shown again.";
  $("#apikey").placeholder = k.has ? "Saved key available. Enter only to replace it." : "Paste a key to save privately";
  const ks = $("#keystate"); ks.className = "keystate" + (k.has ? " ok" : "");
  ks.textContent = k.unknown ? 'Key status unavailable. Check access before testing.' : k.has ? (k.source === "env" ? "Key found in an environment variable." : "A key is saved.") : (k.needed ? "Not filled (no API key saved)." : "No key needed.");
  { const tc = $("#testconn"), blocked = !!(k.needed && !k.has); testBlocked = blocked; tc.disabled = blocked || !canEdit || tc.dataset.running==="true"; tc.title = blocked ? "Save a key first, then test it" : ""; if (blocked) $("#testres").textContent = "Save a key first, then test."; else if ($("#testres").textContent === "Save a key first, then test.") $("#testres").textContent = ""; }
  $("#keyclear").hidden = k.source !== "saved"; $("#apikey").value = "";
  ollamaPanel();
  await loadModels(false);
}
// Shortlist only IDs returned by the provider; never invent a model name.
function modelShortlist(provider, models) {
  const all=[...new Set(models)].filter(x=>typeof x==="string");
  const usable=all.filter(id=>provider==="openai" ? /^gpt-(?:4(?:[.-]|o)|[56](?:[.-]|$))/i.test(id)&&!/(audio|transcribe|tts|realtime|image|search|codex|instruct)/i.test(id) : provider==="gemini" ? /gemini/i.test(id)&&!/(embedding|image|tts|robotics|computer-use)/i.test(id) : provider==="claude" ? /claude/i.test(id) : true);
  const ranked=usable.sort((a,b)=>{const snapshot=x=>/(?:20\d{2}[-]?\d{2}[-]?\d{2})/.test(x)?1:0;return snapshot(a)-snapshot(b)||b.localeCompare(a,undefined,{numeric:true})});
  if (provider === "openai") {
    // Mix latest flagships with smaller models and GPT-4, rather than ten costly variants.
    const priority=["gpt-6.1-sol","gpt-6-sol","gpt-6-luna","gpt-6-astra","gpt-5.6-sol","gpt-5-mini","gpt-5-nano","gpt-4.1","gpt-4.1-mini","gpt-4o-mini"];
    const picks=priority.filter(id=>usable.includes(id));
    return [...picks,...ranked.filter(id=>!picks.includes(id))].slice(0,10);
  }
  return ["gemini","claude"].includes(provider) ? ranked.slice(0,10) : all;
}
let modelRequest=0;
async function loadModels(force) {
  const request=++modelRequest,sel=$("#modelPick"),p=cur.provider,base=$("#base").value.trim();
  const m=cur.model||"";let list=[],note="",suggestions=[];sel.setAttribute("aria-busy","true");
  if(m&&sel.value!==OTHER){if(![...sel.options].some(o=>o.value===m))sel.append(el("option",{value:m,text:m}));sel.value=m;}
  $("#modelh").textContent=p==="mock"?"The demo answers without a model.":"Loading model names…";
  $("#refreshModels").disabled=true;
  try { const r=await api("/api/provider/models",{provider:p,base_url:base});list=r.models||[];note=r.note||"";suggestions=r.suggestions||[]; } catch(e){note=e.message;}
  if(request!==modelRequest||p!==cur.provider)return;sel.removeAttribute("aria-busy");const currentModel=cur.model||"";
  const help=$("#modelh");let sources=document.getElementById("modelSuggestionSources");if(!sources){sources=el("small",{id:"modelSuggestionSources"});help.after(sources)}sources.replaceChildren();
  const available=list.length;list=modelShortlist(p,list);const fallback=!list.length&&suggestions.length>0;sel.replaceChildren();
  for(const n of list)sel.append(el("option",{value:n,text:n}));
  const documentedSources=new Set();if(fallback)for(const example of suggestions){if(example.source&&!documentedSources.has(example.source)){documentedSources.add(example.source);const sourceLabel=example.source_label||new URL(example.source).hostname+new URL(example.source).pathname.replace(/\/$/,""),a=el("a",{href:example.source,target:"_blank",rel:"noopener noreferrer",text:"Model documentation: "+sourceLabel});sources.append(el("span",{class:"model-doc-source"},a,document.createTextNode(" · Checked "+example.checked)));}const o=el("option",{value:example.id,text:example.id});o.title=example.description||"";sel.append(o)}
  sel.append(el("option",{value:OTHER,text:list.length?"Other (type a name)":"Type a model name"}));
  sel.value=list.includes(currentModel)||fallback&&suggestions.some(x=>x.id===currentModel)?currentModel:OTHER;
  const demo=p==="mock",typed=!demo&&sel.value===OTHER;
  sel.hidden=demo||!list.length&&!fallback;$("#refreshModels").hidden=demo;
  const ml=document.querySelector("label[for=modelPick]");if(ml)ml.hidden=demo;
  const kr=sel.closest(".keyrow");if(kr)kr.hidden=demo;
  $("#model").hidden=!typed;if(typed)$("#model").value=currentModel;
  $("#refreshModels").disabled=!canEdit;modelNote=note;
  $("#modelh").textContent=demo?"The demo answers without a model.":fallback?"Suggested models, not verified for your account.":note?note+" You can still enter a model name below.":list.length?list.length+" chat models shown ("+available+" returned). Choose one or enter another name.":"No chat model names were returned. Enter a model name below.";
  help.title=note;
  pvFollow();
}
function sliderVisuals(){
  const t=document.getElementById("temperatureViz"), d=document.getElementById("sourcesViz");
  if(t)t.style.setProperty("--heat",Math.max(0,Math.min(1,+$("#temp").value/2)));
  if(d){const n=Math.min(5,Math.max(1,Math.ceil(+$("#topk").value/4)));d.replaceChildren(...Array.from({length:n},(_,i)=>el("i",{style:"--layer:"+i})));}
}
function pickChanged() { const v = $("#modelPick").value; const typed = v === OTHER; $("#model").hidden = !typed; if (!typed) { $("#model").value = v; cur.model = v; } }
const chosenModel = () => ($("#modelPick").getAttribute("aria-busy")==="true" ? cur.model||"" : $("#modelPick").value === OTHER ? $("#model").value.trim() : $("#modelPick").value);
const BRAND = { openai: ["#10a37f", "O"], claude: ["#d97757", "C"], gemini: ["#4285f4", "G"], ollama: ["#2b2b2b", "Ol"], deepseek: ["#4d6bfe", "D"], groq: ["#f55036", "Gq"], mistral: ["#fa520f", "M"], minimax: ["#e0245e", "Mx"], mimo: ["#ff6900", "Mi"], openrouter: ["#6467f2", "Or"], mock: ["#8a94a3", "\u2022"], openai_compatible: ["#5b6b7f", "+"] };
const TOP = ["openai", "claude", "gemini", "deepseek", "ollama"];
let chipsMore = false, chipList = [];
const LOGOS = ["openai", "claude", "gemini", "deepseek", "ollama", "groq", "mistral", "openrouter", "minimax", "mimo"];
function mark(p) { if (LOGOS.includes(p)) { const img=el("img", { class: "plogo", src: "/logos/" + p + ".svg", alt: "", width: "20", height: "20" }); img.addEventListener("error",()=>{const b=BRAND[p] || ["#667",p[0]];img.replaceWith(el("span",{class:"pm",style:"background:"+b[0],"aria-hidden":"true",text:b[1]}))},{once:true});return img; } const b = BRAND[p] || ["#667", (NAMES[p] || p)[0]]; return el("span", { class: "pm", style: "background:" + b[0], "aria-hidden": "true", text: b[1] }); }
function buildChips(list) {
  if (list) chipList = list; const seg = $("#seg"),existing=new Map([...seg.querySelectorAll("[data-p]")].map(b=>[b.dataset.p,b]));
  const top = TOP.filter((p) => chipList.includes(p)), rest = chipList.filter((p) => !top.includes(p));
  // Keep the active provider visible without reopening a collapsed list.
  if (!top.includes(cur.provider) && chipList.includes(cur.provider)) top.push(cur.provider);
  const extra = rest.filter(p => !top.includes(p));
  const buttons=[];
  for (const p of top.concat(chipsMore ? extra : [])) {
    let b=existing.get(p);
    if(!b){b=el("button",{type:"button","data-p":p,role:"radio"},mark(p),el("span",{class:"provider-name",text:NAMES[p]||p}),el("span",{class:"provider-selected","aria-hidden":"true",text:"✓"}));b.addEventListener("click",()=>{if(canEdit){switchProvider(p);$("#testres").textContent="";$("#testres").className="testres";draw();pvFollow();}});}
    b.setAttribute("aria-checked",String(p===cur.provider));buttons.push(b);
  }
  if(extra.length){const m=el("button",{type:"button",class:"chipmore","aria-expanded":String(chipsMore)},chipsMore?"Show fewer":"Show more");m.addEventListener("click",()=>{chipsMore=!chipsMore;buildChips();if(chipsMore&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!['calm','none'].includes(theme.motion))revealMotion(seg,[{opacity:.75},{opacity:1}],{duration:160,easing:"ease-out"});});buttons.push(m);}
  for(const old of [...seg.children])if(!buttons.includes(old))old.remove();
  buttons.forEach((button,i)=>{if(seg.children[i]!==button)seg.insertBefore(button,seg.children[i]||null)});
}
/* ---------- local model suggestions (Ollama) ---------- */
let hwView = "simple";
/* Cloud picks, checked against the providers' own model pages on 12 Oct 2026:
   developers.openai.com/api/docs/models and ai.google.dev/gemini-api/docs/models */
const CLOUD_PICKS = [
  { p: "openai", id: "gpt-4.1-mini", name: "GPT-4.1 mini", why: "Smaller, low-latency model for instruction following and tool use." },
  { p: "gemini", id: "gemini-3.5-flash-lite", name: "Gemini 3.5 Flash-Lite", why: "Low-latency model for document parsing and simple extraction." },
]; const testLog = [];
let localHardwareSnapshot=null;
async function ollamaPanel(viewOnly=false) {
  viewOnly=viewOnly===true;
  const box = $("#ollamabox"); if (activeSec !== "model") return; box.hidden = false; box.dataset.loaded = "1";
  const retainedActions=new Map([...box.querySelectorAll(".mact[data-model]")].filter(n=>viewOnly||n.dataset.pending==="true").map(n=>[n.dataset.model,n]));
  const previousHardware=localHardwareSnapshot,previousCards=box.querySelector(".ocards"),hasCards=!!previousCards;
  const barKey = n => n.closest(".ocard")?.dataset.model ? "model:"+n.closest(".ocard").dataset.model : n.className || n.parentElement.className;
  const previousBars = new Map([...box.querySelectorAll(".memory-total>div,.memory-fit i,.budget-track i")].map(n=>[barKey(n),n.style.width]));
  box.querySelector(".local-refresh-status")?.remove();if(!viewOnly){const loading=el("div",{class:"h local-refresh-status",role:"status",text:"Looking at this computer..."});if(hasCards)box.append(loading);else box.replaceChildren(loading);box.setAttribute("aria-busy","true");}
  let r; try { r = viewOnly&&localHardwareSnapshot?localHardwareSnapshot:await api("/api/hardware?base_url=" + encodeURIComponent($("#base").value.trim()));localHardwareSnapshot=r; } catch (e) { box.dataset.loaded="";box.removeAttribute("aria-busy");box.querySelector(".local-refresh-status")?.remove();const error=el("div",{class:"local-suggestion-error"},el("div",{class:"h",text:e.message}),el("button",{type:"button",class:"mini",text:"Retry local suggestions",onclick:ollamaPanel}));if(retainedActions.size||hasCards){box.querySelector(".local-suggestion-error")?.remove();box.append(error)}else{box.replaceChildren(el("b",{text:"Suggested local models"}),error)} return; }
  box.removeAttribute("aria-busy");box.querySelector(".local-refresh-status")?.remove();box.querySelector(".local-suggestion-error")?.remove();
  if (canEdit && cur.provider==="ollama") { $("#sec-model .ollama-setup")?.remove();const setup=el("section",{class:"ollama-setup"});$("#sec-model").prepend(setup);drawOllamaSetup(setup); }
  if(!viewOnly&&hasCards&&JSON.stringify(previousHardware)===JSON.stringify(r))return;
  const hw = r.hardware, rec = r.recommendation, det = hwView === "tech";
  const tabs = el("div", { class: "seg mini", role: "radiogroup", "aria-label": "Detail level" });
  for (const [v, t] of [["simple", "Simple"], ["tech", "Details"]]) tabs.append(el("button", { type: "button", role: "radio", "aria-checked": String(hwView === v), onclick: () => { hwView = v; ollamaPanel(true);box.querySelector('[role="radio"][aria-checked="true"]')?.focus(); } }, t));
  const head = el("div", { class: "ohead" }, el("b", { text: "Suggested local models" }), tabs);
  const cards = el("div", { class: "ocards" });
  if (!rec.picks.length) cards.append(el("div", { class: "h", text: rec.note || "No suggestion available." }));
  rec.picks.forEach((p) => {
    const c = el("div", { class: "ocard fit-" + p.fit }, el("div", { class: "otag", text: p.label }), el("b", { text: p.name }), el("div", { class: "h", text: p.note }),
      el("div", { class: "fitchip " + p.fit }, el("i"), p.fit_why));
    if (det) c.append(el("div",{class:"model-metrics"},el("div",{class:"metric-head"},el("span",{text:"Memory budget"}),el("b",{text:p.uses_pct+"%"})),el("div",{class:"budget-track",role:"img","aria-label":p.uses_pct+"% of memory budget used, 85% fit limit"},el("i",{style:"width:"+Math.max(0,Math.min(100,p.uses_pct))+"%"}),el("span",{style:"left:85%"})),el("div",{class:"metric-foot"},el("b",{text:p.needs_gb+" GB needed"}),el("span",{text:rec.budget_gb+" GB budget"})),el("div",{class:"metric-row"},el("span",{},"↓ Download",el("b",{text:p.download_gb+" GB"})),el("span",{class:"speed",text:"Estimated speed: "+p.speed})),el("small",{class:"model-tag",text:p.tag})));
    c.append(el("div", { class: "oact" }, retainedActions.get(p.tag)||modelAction(p.tag, p.installed)));
    c.dataset.model=p.tag;cards.append(c);
  });
  for(const [tag,action] of retainedActions)if(!rec.picks.some(p=>p.tag===tag))cards.append(el("div",{class:"ocard download-retained"},el("b",{text:tag}),el("p",{class:"h",text:"Download started earlier. Updated suggestions do not change this job."}),el("div",{class:"oact"},action)));
  let displayedCards=cards;
  if(viewOnly&&previousCards){
    const existing=new Map([...previousCards.querySelectorAll(".ocard[data-model]")].map(c=>[c.dataset.model,c]));
    for(const next of cards.children){const old=existing.get(next.dataset.model);if(!old)continue;old.querySelector(".model-metrics")?.remove();const metrics=next.querySelector(".model-metrics");if(metrics)old.insertBefore(metrics,old.querySelector(".oact"));old.querySelector(".oact").replaceChildren(...next.querySelector(".oact").children);next.replaceWith(old)}
    previousCards.replaceChildren(...cards.children);displayedCards=previousCards;
  }
  box.replaceChildren(head, displayedCards);if(viewOnly){displayedCards.classList.remove("local-view-enter");void displayedCards.offsetWidth;displayedCards.classList.add("local-view-enter");}
  if (r.others && r.others.length) {
    const d = el("details", { class: "grp" }, el("summary", { text: "See other models" }), el("div", { class: "oother" }, r.others.map((o) => el("div", { class: "orow" }, el("span", { class: "fitdot " + o.fit }), el("span", { class: "oname", text: o.name }), el("span", { class: "h", text: o.why })))));
    box.append(d);
  }
  if (det) {
    const total=hw.gpu && hw.vram_gb ? hw.vram_gb : hw.ram_gb, pct=Math.max(0,Math.min(100,rec.budget_gb/Math.max(.1,total)*100));
    const graph=el("section",{class:"memory-graph","aria-label":"Model memory budget"},el("h3",{text:"Model memory budget"}),el("div",{class:"memory-label"},el("b",{text:total+" GB "+(hw.apple_silicon?"shared memory":hw.gpu?"GPU memory":"RAM")}),el("span",{text:hw.os+" · "+hw.cores+" CPU cores"})),el("div",{class:"memory-total",role:"img","aria-label":rec.budget_gb+" GB model budget, "+Math.max(0,total-rec.budget_gb).toFixed(1)+" GB reserve"},el("div",{class:"memory-available",style:"width:"+pct+"%;padding:"+(pct===0?0:4)+"px",text:""}),el("div",{class:"memory-reserve",style:"width:"+(100-pct)+"%;padding:"+(pct===100?0:4)+"px",text:""})),el("div",{class:"memory-legend"},el("span",{text:rec.budget_gb+" GB model budget"}),el("span",{text:Math.max(0,total-rec.budget_gb).toFixed(1)+" GB reserve"})),el("small",{text:rec.budget_why}),el("h4",{text:"Estimated fit inside that budget"}),el("div",{class:"memory-fit",role:"img","aria-label":"85% estimated fit ceiling"},el("i",{style:"width:"+(rec.budget_gb>0?85:0)+"%"})),el("div",{class:"memory-label"},el("b",{text:rec.limit_gb+" GB fit ceiling"}),el("span",{text:rec.budget_gb+" GB budget"})),el("div",{class:"memory-thresholds"},el("span",{text:"Comfortable ≤60%"}),el("span",{text:"Fits ≤85%"}),el("span",{text:"Doesn't fit >85%"})),el("small",{text:"Includes about 1.5 GB for conversation overhead. Estimates, not measured free RAM. Context size, concurrent requests and background apps can change actual usage. Fit is not a guarantee."}),el("p",{text:"Ollama: "+(r.ollama_running?"running · "+(r.installed||[]).length+" models installed":"not reachable")}),el("small",{text:hw.os+" "+hw.arch}),el("small",{text:"Memory source: "+(hw.memory_source||"system hardware report from the computer running Chatify")}));
    if (rec.budget_gb === 0) graph.prepend(el("p",{text:"No safe model memory budget detected. Use a hosted provider or a larger computer."}));
    if(!viewOnly&&previousHardware&&JSON.stringify([previousHardware.hardware.ram_gb,previousHardware.hardware.vram_gb,previousHardware.recommendation.budget_gb,previousHardware.recommendation.limit_gb])!==JSON.stringify([hw.ram_gb,hw.vram_gb,rec.budget_gb,rec.limit_gb])){graph.classList.add("local-estimate-changed")}box.append(graph);
  }
  else box.append(el("div", { class: "h", text: "Rough estimate from " + hw.ram_gb + " GB of memory" + (hw.gpu ? " and your " + hw.gpu : "") + ". Choose Details to see the math." }));
  if (rec.note && rec.picks.length) box.append(el("div", { class: "h", text: rec.note }));
  if (!viewOnly && previousHardware && !matchMedia("(prefers-reduced-motion:reduce)").matches && !["none","calm"].includes(theme.motion)) {
    for (const bar of box.querySelectorAll(".memory-total>div,.memory-fit i,.budget-track i")) {
      const before = previousBars.get(barKey(bar)), after = bar.style.width;
      if (!before || before === after) continue;
      const animation = bar.animate([{width:before},{width:after}],{duration:160,easing:"ease-out"});
      const media = matchMedia("(prefers-reduced-motion:reduce)");
      const stop = () => { if (media.matches || document.documentElement.dataset.motion === "none") animation.cancel(); };
      const observer = new MutationObserver(stop);
      observer.observe(document.documentElement,{attributes:true,attributeFilter:["data-motion"]});media.addEventListener("change",stop);
      const clean = () => {observer.disconnect();media.removeEventListener("change",stop);};
      animation.addEventListener("finish",clean,{once:true});animation.addEventListener("cancel",clean,{once:true});
    }
  }
}
document.getElementById('seg').addEventListener('keydown',e=>{if(!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp','Home','End'].includes(e.key))return;const buttons=[...e.currentTarget.querySelectorAll('[data-p]')],i=buttons.indexOf(document.activeElement);if(i<0)return;e.preventDefault();const next=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(['ArrowRight','ArrowDown'].includes(e.key)?1:-1)+buttons.length)%buttons.length;const provider=buttons[next].dataset.p;buttons[next].click();document.querySelector('#seg [data-p="'+provider+'"]')?.focus()});
function modelAction(tag, installed) {
  const wrap = el("div", { class: "mact","data-model":tag });
  const use = () => { selectRecommendation("ollama", tag);loadModels(true).then(() => { const pick=$("#modelPick");pick.value=[...pick.options].some(o=>o.value===tag)?tag:OTHER;$("#model").value=tag;pickChanged();pvFollow(); }); };
  if (installed) { wrap.append(el("span", { class: "okt", text: "Installed" }), el("button", { type: "button", class: "mini", onclick: use }, "Use this model")); return wrap; }
  const bar = el("div", { class: "pbar", hidden: "",role:"progressbar","aria-label":"Local model download","aria-valuemin":"0","aria-valuemax":"100" }, el("i")), msg = el("span", { class: "h",role:"status" });
  const btn = el("button", { type: "button", class: "mini dl", disabled: canEdit ? undefined : "" }, "Download");
  let pullId="";const cancel=el("button",{type:"button",class:"mini",text:"Cancel download",hidden:"",onclick:async()=>{cancel.disabled=true;msg.textContent="Cancelling...";try{await api("/api/ollama/pull/cancel",{id:pullId})}catch(e){cancel.disabled=false;msg.textContent=e.message}}});
  btn.addEventListener("click", async () => {
    wrap.dataset.pending="true";btn.disabled = true;btn.textContent="Preparing..."; bar.hidden = false;bar.firstChild.style.width="0%";bar.removeAttribute("aria-valuenow");bar.setAttribute("aria-valuetext","Preparing download review");msg.className="h";msg.textContent = "Starting...";
    try {
      const plan=await api('/api/ollama/pull/review',{model:tag,base_url:$("#base").value.trim()});
      const reviewText='Download '+plan.model+'?\n\nApproximate download: '+(plan.download_gb_estimate??'unknown')+' GB. Free disk: '+plan.free_disk_gb+' GB. Memory estimate: '+(plan.memory_need_gb_estimate??'unknown')+' GB; fit: '+plan.fit+'.\n'+plan.location_note+'\n'+plan.notice;
      if(!(await CCDialog.confirm(reviewText,{title:'Review download',okText:'Download'}))){btn.disabled=false;btn.textContent="Download";bar.hidden=true;msg.textContent='Download not started.';return}
      const { id } = await api('/api/ollama/pull/execute',{ticket:plan.ticket,confirmed:true});
      pullId=id;btn.textContent="Downloading...";cancel.hidden=false;cancel.disabled=false;
      for (;;) {
        await new Promise((r) => setTimeout(r, 700));
        const st = await api("/api/ollama/pull?id=" + id);
        const progress=Math.max(0,Math.min(100,Number(st.pct)||0)),known=st.progress_known!==false;btn.textContent=known?progress+"% of part":"Downloading...";bar.firstChild.style.width = known?progress+"%":"0%";if(known)bar.setAttribute("aria-valuenow",String(progress));else bar.removeAttribute("aria-valuenow");bar.setAttribute("aria-valuetext",known?progress+(st.progress_scope==="current download part"?"% of current download part":"% downloaded"):"Progress not reported yet"); msg.textContent = st.error || (st.done ? "Done" : (st.status || "Downloading") + (known?" " + st.pct + "%"+(st.progress_scope==="current download part"?" of current part":""):". Progress not reported yet."));if(!st.error&&!st.done&&Number.isFinite(st.downloaded_bytes)&&Number.isFinite(st.total_bytes)&&st.total_bytes>0){const amount=n=>n>=1e9?(n/1e9).toFixed(2)+" GB":n>=1e6?(n/1e6).toFixed(1)+" MB":Math.round(n/1e3)+" KB";msg.textContent+=" · "+amount(st.downloaded_bytes)+" of "+amount(st.total_bytes)+(st.progress_scope==="current download part"?"":" (current download part)")}
        if(st.cancelled&&st.done){cancel.hidden=true;bar.hidden=true;btn.disabled=false;btn.textContent="Retry download";msg.textContent="Cancelled. Retry rechecks the model; Ollama decides whether partial files can be reused.";break}
        if (st.error) { cancel.hidden=true; btn.disabled = false; btn.textContent = "Try again"; bar.hidden = true; msg.className = "h bad"; break; }
        if (st.done) { if(localHardwareSnapshot){for(const pick of localHardwareSnapshot.recommendation.picks)if(pick.tag===tag)pick.installed=true;localHardwareSnapshot.installed=[...new Set([...(localHardwareSnapshot.installed||[]),tag])]}cancel.hidden=true;wrap.replaceChildren(el("span", { class: "okt", text: "Installed" }), el("button", { type: "button", class: "mini", onclick: use }, "Use this model"),el("small",{class:"h",text:"Download complete. Select Use this model to change your unsaved answer settings."})); break; }
      }
    } catch (e) { cancel.hidden=true; btn.disabled = false;btn.textContent="Try again"; bar.hidden = true; msg.textContent = e.message; msg.className = "h bad"; }finally{delete wrap.dataset.pending}
  });
  wrap.append(btn, cancel, bar, msg); return wrap;
}
function syncDeleteLook(){const name=$("#states").value,btn=$("#del");btn.disabled=!name||!canEdit;$("#load").disabled=!name||!canEdit;$("#load").title=!canEdit?"Sign in as the workspace owner to restore a saved setup.":!name?"Choose a saved setup first.":"Restore the selected saved setup after confirmation.";btn.textContent=name?'Delete "'+name+'"':'Choose a saved look to delete';}
async function states() {
  const data = await api("/api/states"), s=data.states; const sel = $("#states"); sel.replaceChildren();
  sel.append(el("option", { value: "", text: "Choose a saved setup…" })); s.forEach((n) => sel.append(el("option", { value: n, text: n })));sel.value=data.current||"";syncDeleteLook();
}

/* ---------- look: every setting, with a plain explanation ---------- */
const C = (k, label, help) => ({ key: k, label, help, type: "color", colors: true });
const SECTIONS = [
  { id: "wording", icon: "Aa", tone: "green", title: "Wording", sub: "The words people read", help: "Leave a box empty to keep the default text from the app file.", fields: [
    { key: "txt_title", label: "App name", help: "Shown in the top bar, the welcome screen and the browser tab.", type: "text", ph: "Blank uses the app default" },
    { key: "txt_tagline", label: "Welcome line", help: "The sentence under the name on an empty chat.", type: "text", ph: "Blank uses the app default" },
    { key: "txt_examples", label: "Example questions", help: "One per line (up to 8). They appear as buttons on an empty chat.", type: "area", ph: "What is the source for this claim?\nWhich sources disagree, and why?" },
    { key: "txt_placeholder", label: "Question box hint", help: "The grey text inside the question box.", type: "text", ph: "Ask a question" },
    { key: "txt_hint", label: "Small line under the box (left)", help: "A short reminder under the question box.", type: "text" },
    { key: "txt_disclaimer", label: "Small line under the box (right)", help: "For example a disclaimer.", type: "text" },
    { key: "txt_sidebar", label: "Sidebar heading", help: "The title above your chat list.", type: "text", ph: "Conversations" },
    { key: "txt_footer", label: "Sidebar footer note", help: "Text at the bottom of the sidebar.", type: "text" } ] },
  { id: "branding", icon: "\u25A3", tone: "blue", title: "Logo and imagery", sub: "Branding, not wording", help: "The logo and its watermark are pictures, not text. The logo blends into the page, and both can be turned off.", fields: [
    { key: "logo_watermark", label: "Subtle logo watermark", help: "Optional background mark. It does not cover chat text and can be turned off.", type: "toggle" },
    { key: "logo", label: "Logo", help: "Optional. Choose a picture; it blends into the page.", type: "logo" },
  ] },
  { id: "colors", icon: "\u25D0", tone: "blue", title: "Colors", sub: "Every color, for light and dark", help: "Pick which set you are editing with the Light / Dark switch. The mode setting decides which set people see.", modeTabs: true, fields: [
    { key: "mode", label: "Which set to show", help: "Light, dark, or follow the person's device. Visitors can still flip it with the sun/moon button.", type: "select" },
    C("brand", "Main color", "Titles, your messages, buttons and links."),
    C("accent", "Accent color", "The send button and small highlights."),
    C("bg", "Page background", "Behind everything."),
    C("surface", "Cards and chat area", "The big panel the chat sits on."),
    C("ink", "Text", "Main reading color."),
    C("muted", "Soft text", "Captions and hints."),
    C("line", "Lines", "Borders and dividers."),
    C("sidebar", "Sidebar", "Background of the chat list."),
    C("bot", "Assistant message", "Background of the answers."),
    C("you", "Your avatar", "Background behind your initial."),
    C("danger", "Warning color", "Errors and delete.") ] },
  { id: "background", icon: "\u25A6", tone: "purple", title: "Background", sub: "The page behind the chat", help: "Pick a style, then optionally lay a pattern over it.", fields: [
    { key: "bg_style", label: "Background style", help: "Plain color is the default. Image accepts a local picture or an HTTPS link.", type: "select" },
    { key: "bg_color2", label: "Gradient second color", help: "Used by the gradient style.", type: "color" },
    { key: "bg_angle", label: "Gradient angle", help: "Direction of the gradient in degrees.", type: "range", unit: "\u00B0" },
    { key: "bg_image", label: "Image link", help: "https link to a picture, shown softly behind everything.", type: "text", ph: "https://..." },
    { key: "pattern", label: "Pattern", help: "A repeating texture over the background.", type: "select" },
    { key: "pattern_color", label: "Pattern color", help: "Leave on automatic to use the text color.", type: "color", clearable: true },
    { key: "pattern_opacity", label: "Pattern strength", help: "How visible the pattern is.", type: "range", unit: "%" },
    { key: "pattern_size", label: "Pattern size", help: "Spacing of the pattern in pixels.", type: "range", unit: "px" } ] },
  { id: "fonts", icon: "T", tone: "green", title: "Fonts", sub: "How words look", help: "Fonts load from Google Fonts. Offline, the fallback is a similar system font.", fields: [
    { key: "font", label: "Body font", help: "Used for messages and buttons.", type: "select", fonts: true },
    { key: "heading_font", label: "Heading font", help: "Used for titles and the welcome name.", type: "select", fonts: true },
    { key: "custom_font", label: "Custom Google font name", help: "Two steps: type the family name exactly as on fonts.google.com, then pick Custom in the font list above. If the font cannot load, a similar system font is shown and the selection is kept.", type: "text", ph: "e.g. Merriweather" },
    { key: "font_size", label: "Text size", help: "Makes all text larger or smaller.", type: "range", unit: "%" },
    { key: "line_height", label: "Line spacing", help: "Space between lines of text.", type: "range", unit: "%" } ] },
  { id: "shape", icon: "\u25A2", tone: "blue", title: "Shape and spacing", sub: "Corners, shadows, message style", help: "Small changes here make the whole app feel different.", fields: [
    { key: "radius", label: "Corner roundness", help: "0 is sharp. 100 is the default. Up to 160 is rounder.", type: "range", unit: "%" },
    { key: "density", label: "Spacing", help: "Compact: more on screen. Cozy: balanced reading. Roomy: more space between controls.", type: "select" },
    { key: "shadow", label: "Shadow", help: "Depth of the main panel.", type: "select" },
    { key: "bubble", label: "Message style", help: "Soft: filled bubbles. Flat: no bubble for answers. Outline: thin borders.", type: "select" } ] },
  { id: "emoji", icon: "\u263A", tone: "purple", title: "Emojis and icons", sub: "Avatars and buttons", help: "Choose an emoji. Empty choices use app defaults. The welcome emoji appears only on an empty chat, so it is not shown in the sample conversation. Use app default to reset.", fields: [
    { key: "emoji_bot", label: "Assistant avatar", help: "Next to every answer.", type: "emoji", ph: "Optional" },
    { key: "emoji_you", label: "Your avatar", help: "Next to your messages.", type: "emoji", ph: "Optional" },
    { key: "emoji_hero", label: "Welcome emoji", help: "On an empty chat. Falls back to the assistant avatar.", type: "emoji", ph: "Optional" },
    { key: "emoji_send", label: "Send button", help: "Replaces the arrow.", type: "emoji", ph: "Optional" },
    { key: "emoji_attach", label: "Attach button", help: "Replaces the paperclip.", type: "emoji", ph: "Optional" },
    { key: "emoji_temp", label: "Temporary chat button", help: "Replaces the clock icon.", type: "emoji", ph: "Optional" } ] },
  { id: "motion", icon: "\u21BB", tone: "green", title: "Motion", sub: "Animations and speed", help: "Turn animation down if it feels busy. Visitors whose device asks for less motion always get none.", fields: [
    { key: "motion", label: "Amount of motion", help: "Full: all effects. Subtle: quick and quiet. Calm: no decorative motion, stable reading. None: nothing moves. Your device's reduced-motion setting always overrides Full.", type: "select" },
    { key: "entrance", label: "New message effect", help: "How messages appear.", type: "select" },
    { key: "speed", label: "Animation speed", help: "100% is normal animation speed. Higher percentages play faster.", type: "range", unit: "%" },
    { key: "hover_lift", label: "Lift items on hover", help: "Buttons and chips rise slightly under the mouse.", type: "toggle" } ] },
  { id: "layout", icon: "\u25EB", tone: "blue", title: "Layout", sub: "Where things sit", help: "Arrange the screen to suit how you work.", fields: [
    { key: "sidebar", label: "Sidebar position", help: "Left, right, or hidden until you press the menu button.", type: "select" },
    { key: "sidebar_width", label: "Sidebar width", help: "In pixels. You can also drag its edge in the chat.", type: "range", unit: "px" },
    { key: "chat_width", label: "Chat width", help: "Narrow: focused reading. Normal: balanced. Wide: more room for long answers. Full: all available space.", type: "select" },
    { key: "avatars", label: "Avatars", help: "Show or hide the small pictures next to messages.", type: "select" },
    { key: "you_align", label: "Your messages", help: "On the right like a phone, or on the left like a document.", type: "select" },
    { key: "composer", label: "Question box", help: "Inline: attached to the bottom bar. Floating: a card over the chat.", type: "select" },
    { key: "toolbar", label: "Top bar", help: "Hide it for a cleaner look. The Configuration page stays at /settings.html.", type: "select" },
    { key: "sources_panel", label: "Sources side panel", help: "The panel that opens when you click a source.", type: "toggle" } ] },
];
const LABELS = { mode: { light: "Light", dark: "Dark", auto: "Match the device" }, bg_style: { soft: "Soft glow (legacy)", solid: "Plain color", gradient: "Two-color gradient", image: "Image" },
  pattern: { none: "None", dots: "Dots", grid: "Grid", lines: "Lines", diagonal: "Diagonal", checker: "Checker", waves: "Waves", plus: "Plus signs" }, motion: { full: "Full", subtle: "Subtle", calm: "Calm", none: "None" },
  entrance: { fade: "Fade in", slide: "Slide up", pop: "Pop", none: "None" }, bubble: { soft: "Soft bubbles", flat: "Flat", outline: "Outline" }, density: { compact: "Compact", cozy: "Cozy", roomy: "Roomy" },
  sidebar: { left: "Left", right: "Right", hidden: "Hidden" }, chat_width: { narrow: "Narrow", normal: "Normal", wide: "Wide", full: "Full width" }, avatars: { show: "Show", hide: "Hide" },
  you_align: { right: "Right", left: "Left" }, shadow: { none: "None", soft: "Soft", strong: "Strong" }, composer: { inline: "Inline", floating: "Floating" }, toolbar: { show: "Show", hide: "Hide" } };
const FONTNAMES = { "dm-sans": "DM Sans", inter: "Inter", system: "System default", georgia: "Georgia", fraunces: "Fraunces", playfair: "Playfair Display", lora: "Lora", "space-grotesk": "Space Grotesk", nunito: "Nunito", poppins: "Poppins", jetbrains: "JetBrains Mono", mono: "System monospace", custom: "Custom (type a name below)" };

const PRESETS = {
  Forest: { font: "dm-sans", heading_font: "fraunces" },
  Ocean: { light: { brand: "#0b3d66", accent: "#7fd1f5", bg: "#eef6fb", surface: "#ffffff", ink: "#0f2231", muted: "#5b7285", line: "#d3e2ed", sidebar: "#e1eef7", bot: "#eef5fa", you: "#cfe3f1" }, dark: { brand: "#7fc4f0", accent: "#7fd1f5", bg: "#0a1620", surface: "#0f1f2c", ink: "#e6f1f8", muted: "#8aa4b6", line: "#1e3446", sidebar: "#12263a", bot: "#142a3b", you: "#22425a" }, font: "inter", heading_font: "inter", bg_style: "gradient", bg_color2: "#d8ecf8", radius: 120 },
  Sunset: { light: { brand: "#7a2e1d", accent: "#ffb86b", bg: "#fff4ea", surface: "#fffaf5", ink: "#2b1810", muted: "#8a6a5c", line: "#f0d9c8", sidebar: "#fbe6d3", bot: "#fbeee2", you: "#f5d3b5" }, font: "poppins", heading_font: "playfair", bg_style: "gradient", bg_color2: "#ffd9c2", bg_angle: 135, radius: 140, pattern: "dots", pattern_opacity: 10 },
  Mono: { light: { brand: "#111111", accent: "#e5e5e5", bg: "#f4f4f4", surface: "#ffffff", ink: "#111111", muted: "#6b6b6b", line: "#dddddd", sidebar: "#eeeeee", bot: "#f3f3f3", you: "#e2e2e2", danger: "#aa2222" }, font: "jetbrains", heading_font: "jetbrains", bg_style: "solid", radius: 30, bubble: "outline", shadow: "none", pattern: "grid", pattern_opacity: 6 },
  Midnight: { mode: "dark", dark: { brand: "#b8a6ff", accent: "#ff8fd8", bg: "#0b0b17", surface: "#12122a", ink: "#ececff", muted: "#9a9ac4", line: "#27274a", sidebar: "#0f0f22", bot: "#181838", you: "#2a2a58" }, font: "space-grotesk", heading_font: "space-grotesk", bg_style: "gradient", bg_color2: "#1a1040", radius: 130, shadow: "strong", pattern: "dots", pattern_opacity: 14 },
  Paper: { light: { brand: "#3b2f23", accent: "#e0c48a", bg: "#f6efe0", surface: "#fbf7ec", ink: "#2a2118", muted: "#7d6e5c", line: "#e2d6bd", sidebar: "#eee3cc", bot: "#f1e8d3", you: "#e4d5b4" }, font: "lora", heading_font: "playfair", bg_style: "solid", radius: 40, bubble: "flat", shadow: "soft", pattern: "lines", pattern_size: 28, pattern_opacity: 8 },
};
const MORE_PRESETS = {
  Lavender: { light: { brand: "#4b3f8f", accent: "#cbbcff", bg: "#f6f3fc", surface: "#fdfcff", ink: "#221c3a", muted: "#6f688f", line: "#e2dcf2", sidebar: "#ece7f8", bot: "#f1edfa", you: "#ddd4f3" }, font: "nunito", heading_font: "fraunces", bg_style: "solid", radius: 60, bubble: "flat", shadow: "soft" },
  Slate: { light: { brand: "#2f3e4e", accent: "#9fb6c9", bg: "#f2f4f6", surface: "#ffffff", ink: "#182430", muted: "#66737f", line: "#d9dfe5", sidebar: "#e7ebef", bot: "#eef1f4", you: "#d5dde5" }, font: "inter", heading_font: "inter", bg_style: "solid", radius: 30, bubble: "flat", shadow: "none" },
  Terracotta: { light: { brand: "#9c4a2f", accent: "#e8b79a", bg: "#faf1ea", surface: "#fffaf6", ink: "#33201a", muted: "#8a6c60", line: "#ecd6c8", sidebar: "#f3e0d3", bot: "#f7e9de", you: "#ecc9b3" }, font: "lora", heading_font: "fraunces", bg_style: "solid", radius: 50, bubble: "flat", shadow: "soft" },
  Matcha: { light: { brand: "#4a5d23", accent: "#c9dc8a", bg: "#f4f6ea", surface: "#fbfcf5", ink: "#222a12", muted: "#6c7656", line: "#dde3c6", sidebar: "#e9eed6", bot: "#eff2df", you: "#d8e2b5" }, font: "dm-sans", heading_font: "playfair", bg_style: "solid", radius: 70, bubble: "flat", shadow: "soft" },
  Rose: { light: { brand: "#8a2f4d", accent: "#f2b5c8", bg: "#fcf2f5", surface: "#fffafb", ink: "#33161f", muted: "#8d6874", line: "#f0d6de", sidebar: "#f8e4ea", bot: "#f9e9ee", you: "#f0c9d5" }, font: "poppins", heading_font: "playfair", bg_style: "solid", radius: 80, bubble: "flat", shadow: "soft" },
  Nord: { mode: "dark", dark: { brand: "#88c0d0", accent: "#a3be8c", bg: "#20262f", surface: "#2a313c", ink: "#e5e9f0", muted: "#9aa5b8", line: "#3b4252", sidebar: "#252b35", bot: "#303846", you: "#3b4658" }, font: "inter", heading_font: "inter", bg_style: "solid", radius: 40, bubble: "flat", shadow: "none" },
  Ink: { mode: "dark", dark: { brand: "#f2f2f2", accent: "#d4af37", bg: "#0c0c0c", surface: "#151515", ink: "#f2f2f2", muted: "#a0a0a0", line: "#2a2a2a", sidebar: "#111111", bot: "#1b1b1b", you: "#2a2a2a" }, font: "lora", heading_font: "playfair", bg_style: "solid", radius: 20, bubble: "flat", shadow: "none" },
  Sand: { light: { brand: "#6b5a3e", accent: "#d9c7a0", bg: "#f7f3ea", surface: "#fdfbf6", ink: "#2b2619", muted: "#847a66", line: "#e6dfcc", sidebar: "#efe9d9", bot: "#f3eee0", you: "#e3d9bd" }, font: "georgia", heading_font: "georgia", bg_style: "solid", radius: 30, bubble: "flat", shadow: "none" }
};
/* How each tab is organised: [group title, [keys], collapsed-by-default] */
const GROUPS = {
  wording: [["Basics", ["logo", "logo_watermark", "txt_title", "txt_tagline"]], ["More wording", ["txt_examples", "txt_placeholder", "txt_hint", "txt_disclaimer", "txt_sidebar", "txt_footer"], true]],
  colors: [["Mode", ["mode"]], ["Colors", ["brand", "bg"]], ["More colors", ["accent", "surface", "sidebar", "ink", "muted", "line", "bot", "you", "danger"], true]],
  background: [["Style", ["bg_style", "bg_color2"]], ["More background options", ["bg_angle", "bg_image", "pattern", "pattern_color", "pattern_opacity", "pattern_size"], true]],
  fonts: [["Fonts", ["font", "heading_font"]], ["More font options", ["custom_font", "font_size", "line_height"], true]],
  shape: [["Shape", ["radius", "density"]], ["More shape options", ["shadow", "bubble"], true]],
  emoji: [["Icons (optional)", ["emoji_bot", "emoji_you", "emoji_send", "emoji_hero", "emoji_attach", "emoji_temp"], true]],
  motion: [["Motion", ["motion"]], ["More motion options", ["entrance", "speed", "hover_lift"], true]],
  layout: [["Layout", ["sidebar", "chat_width"]], ["More layout options", ["sidebar_width", "avatars", "you_align", "composer", "toolbar", "sources_panel"], true]]
};
const clone = (o) => JSON.parse(JSON.stringify(o));
const effectiveWording = () => {const a=window.CCLoadedApp?.app||{};return {txt_title:a.title,txt_tagline:a.tagline,txt_examples:(a.examples||[]).join("\n"),txt_footer:a.footer,txt_placeholder:"Ask a question",txt_hint:"Answers cite their sources. Check important facts.",txt_disclaimer:"Not a substitute for professional advice.",txt_sidebar:"Conversations"};};
const get = (f) => (f.colors ? theme[editMode][f.key] : theme[f.key] || effectiveWording()[f.key] || theme[f.key]);
const setv = (f, v) => { const empty=(document.getElementById("f-"+f.key)||document.getElementById("f-"+f.key+"-file"))?.closest(".field")?.querySelector(".empty-field");if(empty)empty.hidden=!!v;const source=(document.getElementById("f-"+f.key))?.closest(".field")?.querySelector(".value-source");if(source)source.hidden=!!v; if (f.colors) theme[editMode][f.key] = v; else theme[f.key] = v; changed(); };
let sendTimer = 0, lastPreviewMode = null, previewModeTimer = 0;
function pushPreview() {
  document.documentElement.dataset.motion=["calm","none"].includes(theme.motion)?"none":theme.motion;
  const t = clone(theme); const m = $("#pvmode .seg button[aria-checked=true], #pvmode button[aria-checked=true]"); t.mode = m ? m.dataset.m : t.mode;
  const frame=$("#pv");const reduced=matchMedia("(prefers-reduced-motion:reduce)").matches||["calm","none"].includes(t.motion);
  if(reduced){clearTimeout(previewModeTimer);frame.classList.remove("preview-changing")}
  else if(lastPreviewMode!==null&&lastPreviewMode!==t.mode){clearTimeout(previewModeTimer);frame.classList.add("preview-changing");previewModeTimer=setTimeout(()=>frame.classList.remove("preview-changing"),160)}
  lastPreviewMode=t.mode;
  const w = $("#pv").contentWindow; if (w) w.postMessage({ ccTheme: t }, location.origin);
  const w2 = $("#pv").contentWindow; if (w2 && w2.CCTheme) { /* same-origin: also apply the wording/emoji source */ w2.__ccPreviewReady = true; w2.CCTheme.apply(t); }
}
function updateVis() {
  if (!theme) return; const st = theme.bg_style, pt = theme.pattern;
  if(st==="image"){const imageGroup=document.querySelector("#f-bg_image")?.closest("details");if(imageGroup)imageGroup.open=true;}
  const show = { bg_color2: st === "gradient", bg_angle: st === "gradient", bg_image: st === "image", pattern_color: !!pt && pt !== "none", pattern_opacity: !!pt && pt !== "none", pattern_size: !!pt && pt !== "none" };
  document.querySelectorAll("[data-k]").forEach((e) => { if (e.dataset.k in show) e.hidden = !show[e.dataset.k]; });
}
let appearanceQueue=Promise.resolve(),appearancePending=0,presetUndo=null;
function offerPresetUndo(before,applied){presetUndo={before:clone(before),applied:JSON.stringify(applied)};let host=$("#presetUndo");if(!host){host=el("div",{id:"presetUndo",class:"recommendation-undo",role:"status"});$("#presetCurrent").after(host)}const button=el("button",{type:"button",class:"go ghost",text:"Undo preset",onclick:()=>{if(!presetUndo||JSON.stringify(theme)!==presetUndo.applied)return;const prior=presetUndo.before;presetUndo=null;host.remove();theme=clone(prior);editMode=theme.mode==="dark"?"dark":"light";setPvMode(editMode);drawLook();changed();say("Previous appearance restored. It saves automatically after a short pause.");(document.querySelector("#presets [aria-pressed=true]")||document.querySelector("#presets [data-preset]"))?.focus()}});host.replaceChildren(el("span",{text:"Previous appearance can be restored until you make another appearance change."}),button);}
function persistAppearance(snapshot){appearancePending++;const next=appearanceQueue.catch(()=>{}).then(()=>api("/api/theme",{theme:snapshot})).finally(()=>appearancePending--);appearanceQueue=next;return next}
function changed() {
  if(presetUndo&&JSON.stringify(theme)!==presetUndo.applied){presetUndo=null;$("#presetUndo")?.remove()}
  document.documentElement.dataset.motion=["calm","none"].includes(theme.motion)?"none":theme.motion;
  updateVis();syncPreset();
  clearTimeout(sendTimer);pushPreview(); pvExtra(); setTimeout(pvExtra, 350);
  const dirty = JSON.stringify(theme) !== JSON.stringify(saved)||appearancePending>0;
  $("#dirty").textContent = dirty ? "Unsaved changes" : "All changes saved"; $("#dirty").className = dirty ? "dirty" : ""; $("#savebar").classList.toggle("clean", !dirty);
  clearTimeout(autoTimer);const invalidAppearance=$("#look").querySelector("input[aria-invalid=true]");if(invalidAppearance)$("#dirty").textContent="Fix the marked appearance field. Nothing new is saved."; if (dirty && canEdit&&!invalidAppearance) autoTimer = setTimeout(async () => { if($("#look").querySelector("input[aria-invalid=true]"))return;const snap = clone(theme); $("#dirty").textContent="Saving..."; try { const response=await persistAppearance(snap);saved = clone(response.theme||snap); const d = $("#dirty"); if (JSON.stringify(theme) === JSON.stringify(saved)) { d.textContent = "All changes saved"; d.className = "save-confirmed";clearTimeout(d._savedTimer);d._savedTimer=setTimeout(()=>d.classList.remove("save-confirmed"),1400); $("#savebar").classList.add("clean"); say("Saved. The chat now uses it.");const confirmation=$("#msg");confirmation.classList.add("save-confirmed");clearTimeout(confirmation._savedTimer);confirmation._savedTimer=setTimeout(()=>confirmation.classList.remove("save-confirmed"),1400); } } catch (e) { $("#dirty").textContent="Save failed. Changes are not saved."; say(e.message, true); } }, 1500);
}
/* Logo: everything happens in the browser. The picture is shrunk, its plain background can be removed,
   and its edges are feathered so it melts into the page instead of sitting in a hard box. */
function logoControl(f, current) {
  let orig = null,logoRequest=0; const st = { feather: 25, strip: false };
  const prev = el("img", { class: "logoprev", alt: "Result", hidden: current ? undefined : "" }); if (current) prev.src = current;
  const before = el("img", { class: "logoprev", alt: "Original", hidden: "" }), onpage = el("div", { class: "logopage", hidden: current ? undefined : "" }), pgimg = el("img", { alt: "" }), pgname = el("span");
  onpage.append(pgimg, pgname); if (current) pgimg.src = current;
  const paintPage = () => { const c = theme.light || {}; onpage.style.background = c.bg || "#f8f4e9"; onpage.style.color = c.ink || "#222"; pgname.textContent = theme.txt_title || "Your app"; };
  paintPage();
  const stage = el("div", { class: "logostage", hidden: current ? undefined : "" }, el("figure", {}, before, el("figcaption", { text: "Original" })), el("figure", {}, prev, el("figcaption", { text: "After blending" })), el("figure", {}, onpage, el("figcaption", { text: "In your app" })));
  const file = el("input", { type: "file", accept: ".png,.jpg,.jpeg,.webp,.gif,image/*", id: "f-logo-file", "aria-label": "Choose a logo picture" }); file.style.cssText = "position:absolute;width:1px;height:1px;opacity:0;pointer-events:none"; const fileBtn = el("label", { class: "go ghost filebtn", for: "f-logo-file" }, "Choose a picture");
  const fe = el("input", { type: "range", min: "0", max: "50", value: "25", "aria-label": "Edge softness", disabled: "" });
  const rb = el("input", { type: "checkbox", disabled: "" });
  const note = el("div", { class: "h", role: "status", text: current ? "Choose a new picture to adjust it. Current logo stays until a replacement is ready." : "PNG, JPG, WebP or GIF. Add a picture to enable background removal and edge softness." });
  const rm = el("button", { type: "button", class: "mini", hidden: current ? undefined : "" }, "Remove");
  function render() {
    if (!orig) return; const max = 256, k = Math.min(1, max / Math.max(orig.width, orig.height));
    const w = Math.max(8, Math.round(orig.width * k)), h = Math.max(8, Math.round(orig.height * k));
    const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(orig, 0, 0, w, h);
    const im = x.getImageData(0, 0, w, h), d = im.data;
    const corner = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]].map(([cx, cy]) => { const i = (cy * w + cx) * 4; return [d[i], d[i + 1], d[i + 2]]; });
    const bg = [0, 1, 2].map((j) => corner.reduce((a, c2) => a + c2[j], 0) / 4);
    const edge = (st.feather / 100) * Math.min(w, h) / 2 || 0;
    for (let yy = 0; yy < h; yy++) for (let xx = 0; xx < w; xx++) {
      const i = (yy * w + xx) * 4; let a = d[i + 3] / 255;
      if (st.strip) { const dist = Math.hypot(d[i] - bg[0], d[i + 1] - bg[1], d[i + 2] - bg[2]); const t = Math.min(1, Math.max(0, (dist - 28) / 52)); a *= t * t * (3 - 2 * t); }
      if (edge > 0) { const e = Math.min(xx, yy, w - 1 - xx, h - 1 - yy); const t = Math.min(1, e / edge); a *= t * t * (3 - 2 * t); }
      d[i + 3] = Math.round(a * 255);
    }
    x.putImageData(im, 0, 0); let url = c.toDataURL("image/png");
    if (url.length > 280000) { c.width = 128; c.height = Math.round(128 * h / w); const y = c.getContext("2d"); y.drawImage(orig, 0, 0, c.width, c.height); url = c.toDataURL("image/png"); }
    prev.src = url; prev.hidden = false; pgimg.src = url; onpage.hidden = false; paintPage(); rm.hidden = false; setv(f, url);
  }
  file.addEventListener("change", () => {
    const fl = file.files[0]; if (!fl) return;file.value="";if(fl.size>20000000){note.textContent="That picture is over 20 MB. Choose a smaller one.";say(note.textContent,true);return}note.textContent="Reading "+fl.name+"...";
    const seq=++logoRequest;const im = new Image();
    im.onload = () => {if(seq!==logoRequest)return;orig = im; before.src = im.src; before.hidden = false; stage.hidden = false; fe.disabled = rb.disabled = false; note.textContent = "Soft edges and background removal run on this computer."; try{render();derive.disabled=false;note.textContent="Added "+fl.name+". Preview updated.";say(note.textContent)}catch(error){note.textContent="Could not process this picture: "+error.message;say(note.textContent,true)}; /* keep the object URL while the Original tile shows it */ };
    im.onerror=()=>{if(seq!==logoRequest)return;note.textContent="Could not decode "+fl.name+". Export it as PNG or JPG and try again.";say(note.textContent,true)};
    const reader=new FileReader();reader.onload=()=>{if(seq===logoRequest)im.src=reader.result};reader.onerror=()=>{if(seq!==logoRequest)return;note.textContent="Cannot read "+fl.name+". Download it from iCloud locally, then try again.";say(note.textContent,true)};reader.readAsDataURL(fl);
  });
  fe.addEventListener("input", () => { st.feather = +fe.value; render(); });
  rb.addEventListener("change", () => { st.strip = rb.checked; render(); });
  rm.addEventListener("click", async () => {if(!(await CCDialog.confirm("Remove this logo? Other appearance settings stay unchanged.",{title:"Remove logo?",okText:"Remove",danger:true})))return;++logoRequest;orig = null;derive.disabled=true;theme.logo_watermark=false; prev.classList.add("leave"); setTimeout(() => { prev.hidden = true; prev.classList.remove("leave"); }, 180); before.hidden = true; onpage.hidden = true; rm.hidden = true; fe.disabled = rb.disabled = true; file.value = ""; setv(f, ""); });
  const derive = el("button", {type:"button",class:"go ghost",disabled:current ? undefined : ""}, "Build colors from logo");
  derive.addEventListener("click", () => {
    if (!prev.src || !window.CCBrand) return;
    const image = new Image(); image.onload = () => {
      const canvas = document.createElement("canvas"); canvas.width = canvas.height = 64;
      const ctx = canvas.getContext("2d", {willReadFrequently:true}); ctx.drawImage(image,0,0,64,64);
      const seed = CCBrand.seed(ctx.getImageData(0,0,64,64).data);
      theme.light = CCBrand.palette(seed,false); theme.dark = CCBrand.palette(seed,true);
      changed(); paintPage();
      say("Light and dark palettes are ready in the preview. Text contrast is at least 4.5:1 on generated surfaces. Colors remain editable. Appearance saves automatically.");
    }; image.src = prev.src;
  });
  fe.addEventListener("input",()=>{const out=document.getElementById("logoSoftnessValue");if(out)out.textContent=fe.value});
  const box = el("div", { class: "logobox" });
  const take = (fl) => { if (!fl || !/^image\//.test(fl.type)) { say("Drop a PNG, JPG, WebP or GIF picture.", true); return; } const dt = new DataTransfer(); dt.items.add(fl); file.files = dt.files; file.dispatchEvent(new Event("change")); };
  let depth = 0; const over = (on) => box.classList.toggle("dragover", on);
  box.addEventListener("dragenter", (e) => { e.preventDefault(); depth++; over(true); });
  box.addEventListener("dragover", (e) => { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; });
  box.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; over(false); } });
  box.addEventListener("drop", (e) => { e.preventDefault(); depth = 0; over(false); take(e.dataTransfer.files[0]); });
  box.append(stage, el("div", { class: "logoctl" }, fileBtn, el("span", { class: "h dropnote", text: "or drag a picture here" }), file, el("label", { class: "check" }, rb, "Remove plain background"), el("label", { class: "h" }, "Edge softness (fades the image edges) ", el("output",{id:"logoSoftnessValue",text:fe.value}),fe), derive, el("span", {class:"h",text:"Replaces both palettes in the preview. Saves automatically; edit Colors for overrides. Logo also becomes the favicon."}), note, rm));
  return box;
}
const EMOJI_GROUPS={
 "Smileys":[["😀","grin happy"],["😃","smile"],["😄","laugh"],["😁","beaming"],["😂","joy tears"],["🥹","happy tears"],["😊","blush"],["😍","heart eyes love"],["🥰","love"],["😎","cool"],["🤓","nerd"],["🤔","thinking"],["🫡","salute"],["🤗","hug"],["🥳","party"],["🤯","mind blown"],["😴","sleep"],["😭","cry"],["😮","wow"],["😌","relief"]],
 "People":[["👋","wave hello"],["👍","thumbs up yes"],["👎","thumbs down no"],["👏","clap"],["🙌","celebrate"],["🙏","thanks please"],["💪","strong"],["🤝","handshake"],["🧑‍💻","developer"],["🧑‍🚀","astronaut"],["🕺","dance"],["🤖","robot assistant"]],
 "Nature":[["🐶","dog"],["🐱","cat"],["🦊","fox"],["🐼","panda"],["🐸","frog"],["🦋","butterfly"],["🌱","seedling plant"],["🌻","sunflower"],["🌈","rainbow"],["☀️","sun"],["🌙","moon"],["⭐","star"]],
 "Food":[["☕","coffee"],["🍵","tea"],["🍕","pizza"],["🍔","burger"],["🍎","apple"],["🥑","avocado"],["🍪","cookie"],["🎂","cake"]],
 "Objects":[["🚀","rocket launch"],["🎉","tada party"],["🎊","confetti"],["🔥","fire"],["💡","idea bulb"],["📚","books"],["📄","document"],["📎","attachment paperclip"],["💬","chat"],["🔍","search"],["🎯","target"],["⚡","lightning"],["✨","sparkles"],["🏆","trophy"]],
 "Symbols":[["❤️","heart love"],["💚","green heart"],["💛","yellow heart"],["💜","purple heart"],["✅","check done"],["❌","cross no"],["➕","plus"],["➡️","arrow right send"],["⬆️","arrow up send"],["♾️","infinity"]]
};
function emojiControl(f,id,v){
 const tile=el("button",{id,type:"button",class:"emoji-tile",disabled:canEdit?undefined:"","aria-label":"Choose "+f.label.toLowerCase(),title:"Choose "+f.label.toLowerCase()}),choose=el("button",{type:"button",class:"mini",text:"Change",disabled:canEdit?undefined:""}),box=el("div",{class:"emoji-control"},tile,choose);tile.value=v||"";
 const paint=(feedback=false)=>{tile.replaceChildren(theme[f.key]?CCEmoji.node(theme[f.key],theme[f.key+"_animated"],"",["calm","none"].includes(theme.motion)):(({emoji_bot:"🤖",emoji_you:"You",emoji_send:"↑",emoji_hero:"👋",emoji_attach:"📎",emoji_temp:"🕐"}[f.key])?CCEmoji.node(({emoji_bot:"🤖",emoji_you:"You",emoji_send:"↑",emoji_hero:"👋",emoji_attach:"📎",emoji_temp:"🕐"})[f.key],false):el("span",{class:"emoji-tile-fallback",text:"Use default"})));if(feedback&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion)){tile.getAnimations().forEach(a=>a.cancel());revealMotion(tile,[{opacity:.7,transform:"scale(.98)"},{opacity:1,transform:"scale(1)"}],{duration:140,easing:"ease-out"})}};paint();
 const open=()=>{
  const dialog=el("dialog",{class:"emoji-dialog","aria-label":"Choose "+f.label.toLowerCase()}),search=el("input",{type:"search",placeholder:"Search emoji","aria-label":"Search emoji"}),tabs=el("div",{class:"emoji-tabs"}),grid=el("div",{class:"emoji-grid"}),close=el("button",{type:"button",class:"mini",text:"Close"}),clear=el("button",{type:"button",class:"mini",text:"Use app default"});let group="Animated";const scopeNote=el("small",{class:"h emoji-scope",id:"emojiScope","aria-live":"polite"});const syncScope=()=>{const g=group.toLowerCase();search.placeholder="Search "+g+" emoji";search.setAttribute("aria-describedby","emojiScope");scopeNote.textContent="Searching "+group+" only. Each group keeps its own icons; switch tabs to search another group."};let categoryFade=null,opening=null;const motionMedia=matchMedia("(prefers-reduced-motion:reduce)"),stopMotion=()=>{if(motionMedia.matches||["none","calm"].includes(document.documentElement.dataset.motion)){opening?.cancel();categoryFade?.cancel()}};const motionWatch=new MutationObserver(stopMotion);motionWatch.observe(document.documentElement,{attributes:true,attributeFilter:["data-motion"]});motionMedia.addEventListener("change",stopMotion);let recent=[];try{recent=JSON.parse(localStorage.getItem('cc_emoji_recent')||'[]')}catch{}
  const draw=()=>{const q=search.value.trim().toLowerCase();grid.replaceChildren();const pairs=group==="Recent"?recent.map(x=>[x,"Recent choice"]):group==="Animated"?Object.entries(CCEmoji.assets).map(([e,a])=>[e,a.name.toLowerCase()]):EMOJI_GROUPS[group];for(const [e,n] of pairs.filter(([e,n])=>!q||n.includes(q)||e===q)){const animated=group==="Animated",b=el("button",{type:"button",class:"emoji-option",title:n,"aria-label":n,"aria-pressed":String(theme[f.key]===e&&!!theme[f.key+"_animated"]===animated),onclick:()=>{tile.value=e;recent=[e,...recent.filter(x=>x!==e)].slice(0,12);try{localStorage.setItem('cc_emoji_recent',JSON.stringify(recent))}catch{};theme[f.key+"_animated"]=animated;setv(f,e);paint(true);dialog.close();choose.focus()}});b.append(CCEmoji.node(e,animated,n,["calm","none"].includes(theme.motion)));grid.append(b)}if(!grid.children.length)grid.append(el("small",{class:"local-empty",role:"status",text:"No matching emoji in "+group+". Other groups keep their own icons."}));tabs.querySelectorAll("button").forEach(b=>{const active=b.textContent===group;b.setAttribute("aria-pressed",String(active));b.classList.toggle("selected",active)})};
  for(const name of ["Recent","Animated",...Object.keys(EMOJI_GROUPS)])tabs.append(el("button",{type:"button",class:"mini",text:name,onclick:()=>{if(group===name)return;group=name;syncScope();draw();if(categoryFade)categoryFade.cancel();if(!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion))categoryFade=grid.animate([{opacity:.65},{opacity:1}],{duration:120,easing:"ease-out"})}}));grid.addEventListener('keydown',e=>{if(!['ArrowRight','ArrowLeft','ArrowDown','ArrowUp'].includes(e.key))return;const bs=[...grid.querySelectorAll('button')],i=bs.indexOf(document.activeElement);e.preventDefault();bs[Math.max(0,Math.min(bs.length-1,i+(e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:e.key==='ArrowDown'?5:-5)))]?.focus()});search.addEventListener("input",draw);close.addEventListener("click",()=>dialog.close());clear.addEventListener("click",()=>{tile.value="";theme[f.key+"_animated"]=false;setv(f,"");paint(true);dialog.close();choose.focus()});dialog.addEventListener("close",()=>{motionWatch.disconnect();motionMedia.removeEventListener("change",stopMotion);opening?.cancel();if(categoryFade)categoryFade.cancel();dialog.remove();choose.focus()});dialog.append(el("div",{class:"emoji-head"},el("b",{text:"Choose an emoji"}),close),search,scopeNote,tabs,grid,el("small",{class:"h",text:"Noto Emoji by Google Fonts. Static icons are bundled for offline use; animated icons use CC BY 4.0 assets. Motion stops with Calm, None or reduced motion."}),clear);document.body.append(dialog);syncScope();draw();dialog.showModal();if(!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion))opening=dialog.animate([{opacity:0,transform:"scale(.98)"},{opacity:1,transform:"scale(1)"}],{duration:160,easing:"ease-out"});search.focus();
 };choose.addEventListener("click",open);tile.addEventListener("click",open);return box;
}

let fieldHelpId=0;const fieldHelpEntries=new Set();
function compactHelp(){
 for(const entry of fieldHelpEntries){if(!entry.btn.isConnected){entry.abort.abort();entry.tip.remove();fieldHelpEntries.delete(entry)}}
 document.querySelectorAll('.field>.h,.tile>.help,.tile>.h,.logoctl>.h,#sec-prompts>.help,#sec-code>.help,.stage .sbody>p.h,.workspace-fields .h,section label>span.h,.keyrow.testrow>p.h').forEach(help=>{
  const minHelp=help.closest('#sec-emoji')?1:48;if(help.closest('[data-k="custom_font"]')||help.dataset.compact||help.id||help.getAttribute('role')||help.hasAttribute('aria-live')||help.textContent.trim().length<minHelp)return;help.dataset.compact='1';const text=help.textContent;
  const host=help.closest('.field');let label=host?host.querySelector('.flabel'):(help.previousElementSibling?.querySelector('#budgetSpend')?help.previousElementSibling:help.parentElement.querySelector('.head b'));if(!label&&help.parentElement&&help.parentElement.tagName==='LABEL')label=help.parentElement;{const ex=label&&label.querySelector('.info-tip'),exEntry=ex&&[...fieldHelpEntries].find(e=>e.btn===ex);if(exEntry){exEntry.tip.append(el('div',{class:'info-pop-more',text}));help.replaceChildren();help.classList.add('compact-help');return}}const btn=el('button',{type:'button',class:'info-tip','aria-label':'More information','aria-expanded':'false'}),tip=el('div',{class:'info-pop',role:'tooltip',text,hidden:''});
  help.replaceChildren(tip);if(!label&&help.nextElementSibling?.matches('label.check')){help.nextElementSibling.append(btn)}else if(label?.querySelector('input')){const rsl=label.querySelector('.range-setting-label');if(rsl){rsl.append(btn)}else{const title=el('span',{class:'label-title'});while(label.firstChild&&label.firstChild.nodeType===3)title.append(label.firstChild);title.append(btn);label.prepend(title)}}else if(label&&label.tagName==='LABEL'&&label===help.parentElement){label.insertBefore(btn,help)}else if(help.parentElement?.classList.contains('keyrow')){const act=help.parentElement.querySelector('button,select,input');if(act){const wrap=el('span',{class:'keyrow-act'});act.replaceWith(wrap);wrap.append(act,btn)}else help.parentElement.append(btn)}else (label||help).append(btn);help.classList.add('compact-help');
  tip.id='field-help-'+(++fieldHelpId);btn.setAttribute('aria-describedby',tip.id);const abort=new AbortController();fieldHelpEntries.add({btn,tip,abort});
  let pinned=false,hoverTimer;const hide=()=>{clearTimeout(hoverTimer);tip.hidden=true;btn.setAttribute('aria-expanded','false')},show=()=>{clearTimeout(hoverTimer);if(!btn.isConnected||abort.signal.aborted)return;document.body.append(tip);tip.hidden=false;const r=btn.getBoundingClientRect(),w=Math.min(340,innerWidth-24);tip.style.width=w+'px';tip.style.left=Math.max(12,Math.min(r.left,innerWidth-w-12))+'px';tip.style.top=Math.max(12,Math.min(r.bottom+6,innerHeight-tip.offsetHeight-12))+'px';btn.setAttribute('aria-expanded','true')};
  abort.signal.addEventListener('abort',hide,{once:true});btn.addEventListener('click',()=>{pinned=!pinned;pinned?show():hide()});btn.addEventListener('mouseenter',()=>{hoverTimer=setTimeout(show,220)});btn.addEventListener('mouseleave',()=>{if(!pinned)hide()});btn.addEventListener('focus',show);btn.addEventListener('blur',()=>{pinned=false;hide()});btn.addEventListener('keydown',e=>{if(e.key==='Escape'){pinned=false;hide()}});window.addEventListener('scroll',()=>{pinned=false;hide()},{capture:true,signal:abort.signal});window.addEventListener('resize',()=>{pinned=false;hide()},{signal:abort.signal});

 });
}

function control(f) {
  const id = "f-" + (f.colors && f.key==="sidebar" ? "color-sidebar" : f.key); let input;
  if(f.key === "bg_image"){
    const marker=el("small",{class:"h empty-field",text:"(not filled)",hidden:get(f)?"":undefined}),syncMarker=()=>{marker.hidden=!!get(f);thumbnail.hidden=!get(f);if(get(f))thumbnail.src=get(f)};const thumbnail=el("img",{class:"background-picture-preview",alt:"Selected background picture",hidden:get(f)?undefined:"",src:get(f)||undefined});const link=el("input",{id,type:"text",value:/^data:image\//.test(get(f)||"")?"":get(f)||"",placeholder:"https://… or choose a picture","aria-label":f.label}),file=el("input",{type:"file",accept:"image/png,image/jpeg,image/webp","aria-label":"Background picture",disabled:canEdit?undefined:""});let imageRequest=0;const imageStatus=el("p",{class:"h",role:"status"});link.addEventListener("change",()=>{const seq=++imageRequest,value=link.value.trim();if(!value){link.setAttribute("aria-invalid","false");file.value="";setv(f,"");syncMarker();imageStatus.textContent="Background image removed.";return}if(!/^https:\/\//.test(value)&&!/^data:image\/jpeg;base64,/.test(value)){imageStatus.textContent="Use an HTTPS image address or choose a local picture. Previous background kept.";link.setAttribute("aria-invalid","true");return}imageStatus.textContent="Loading image...";const candidate=new Image();candidate.onload=()=>{if(seq!==imageRequest)return;link.setAttribute("aria-invalid","false");setv(f,value);syncMarker();imageStatus.textContent="Image ready. Preview updated."};candidate.onerror=()=>{if(seq!==imageRequest)return;link.setAttribute("aria-invalid","true");imageStatus.textContent="Image could not be loaded. Previous background kept. Check the address."};candidate.src=value});file.addEventListener("change",()=>{const chosen=file.files[0];if(!chosen)return;const seq=++imageRequest;file.value="";imageStatus.textContent="Reading "+chosen.name+"...";if(chosen.size>4000000){imageStatus.textContent="Choose a background picture under 4 MB. Previous background kept.";say(imageStatus.textContent,true);return}const im=new Image(),url=URL.createObjectURL(chosen);im.onload=()=>{if(seq!==imageRequest){URL.revokeObjectURL(url);return}const c=document.createElement("canvas"),scale=Math.min(1,1000/im.width,1000/im.height);c.width=Math.round(im.width*scale);c.height=Math.round(im.height*scale);c.getContext("2d").drawImage(im,0,0,c.width,c.height);const data=c.toDataURL("image/jpeg",.75);if(data.length>600000){imageStatus.textContent="Picture is too detailed. Choose a smaller one. Previous background kept.";say(imageStatus.textContent,true)}else{link.setAttribute("aria-invalid","false");link.value="";theme.bg_style="image";setv(f,data);syncMarker();imageStatus.textContent="Image ready. Preview updated.";say("Background picture added.")}URL.revokeObjectURL(url)};im.onerror=()=>{if(seq===imageRequest){imageStatus.textContent="That picture could not be read. Previous background kept.";say(imageStatus.textContent,true)}URL.revokeObjectURL(url)};im.src=url});return el("div",{class:"field"},el("div",{class:"flabel",text:"Background picture"}),el("div",{class:"h",text:"Choose a local picture or paste an HTTPS image link."}),link,file,thumbnail,marker,imageStatus);
  }
  const v = get(f);
  if (f.type === "color") {
    const swatch = el("input", { type: "color", id, value: v || "#888888", "aria-label": f.label }), hex = el("input", { type: "text", class: "hex", value: v || "", maxlength: "7", "aria-label": f.label + " hex code", placeholder: "automatic" });
    const syncSwatch=()=>swatch.style.setProperty("--swatch-color",swatch.value);syncSwatch();
    for(const n of [swatch,hex])n.addEventListener("focus",()=>showSelectedColor(f));
    swatch.addEventListener("input", () => { syncSwatch();hex.value = swatch.value; hex.setAttribute("aria-invalid","false");hex.setCustomValidity("");setv(f, swatch.value);showSelectedColor(f); });
    hex.addEventListener("input", () => { const valid=/^#[0-9a-fA-F]{6}$/.test(hex.value)||(f.clearable&&hex.value==="");hex.setAttribute("aria-invalid",String(!valid));hex.setCustomValidity(valid?"":"Use a six-digit hex color, for example #173f35"); if (/^#[0-9a-fA-F]{6}$/.test(hex.value)) { swatch.value = hex.value;syncSwatch(); setv(f, hex.value.toLowerCase()); } else if (f.clearable && hex.value === "") setv(f, "");if(valid)showSelectedColor(f); });
    input = el("div", { class: "colorrow" }, swatch, hex); if (f.clearable) input.append(el("button", { type: "button", class: "mini", onclick: () => { hex.value = "";hex.setAttribute("aria-invalid","false");hex.setCustomValidity("");setv(f, "");showSelectedColor(f); } }, "Auto"));
  } else if (f.type === "logo") {
    input = logoControl(f, v);
  } else if (f.type === "emoji") {
    input=emojiControl(f,id,v);
  } else if (f.type === "select") {
    input = el("select", { id }); if (f.fonts) input.dataset.fonts = "1"; const opts = f.fonts ? Object.keys(meta.fonts).concat("custom") : meta.enums[f.key];
    opts.forEach((o) => input.append(el("option", { value: o, text: f.fonts ? FONTNAMES[o] || o : (LABELS[f.key] || {})[o] || o })));
    input.value = v; input.addEventListener("change", () => { setv(f, input.value); if(f.key==="motion"){if(["calm","none"].includes(input.value))$("#pv")?.contentWindow?.ccStopPreviewMotion?.();const trigger=input.closest(".cs")?.querySelector(".cs-btn");if(trigger&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(input.value))revealMotion(trigger,[{outline:"2px solid #78917d",outlineOffset:"2px"},{outline:"2px solid transparent",outlineOffset:"2px"}],{duration:160,easing:"ease-out"});} if (f.key === "mode" && input.value !== "auto") { editMode = input.value; setPvMode(editMode); drawLook(); } });
  } else if (f.type === "range") {
    const [lo, hi] = meta.ranges[f.key], out = el("output", { text: v + (f.unit || "") });
    input = el("div", { class: "rangerow" }, el("input", { type: "range", id, min: lo, max: hi, value: v, "aria-label": f.label }), out, el("small", { class: "rng", text: lo + (f.unit || "") + " to " + hi + (f.unit || "") }));
    input.firstChild.addEventListener("input", (e) => { out.textContent = e.target.value + (f.unit || ""); setv(f, +e.target.value); });
  } else if (f.type === "toggle") {
    const state=el("span",{text:v?"On":"Off"}); input = el("label", { class: "check" }, el("input", { type: "checkbox", id }), state); input.firstChild.checked = !!v; input.firstChild.addEventListener("change", (e) => {state.textContent=e.target.checked?'On':'Off'; setv(f, e.target.checked)});
  } else if (f.type === "area") {
    input = el("textarea", { id, rows: "4", placeholder: f.ph || "(not filled)" }); input.value = v || ""; input.addEventListener("input", () => setv(f, input.value));
  } else {
    input = el(f.key.startsWith("txt_")&&!["txt_title","txt_placeholder","txt_sidebar"].includes(f.key)?"textarea":"input", { rows:f.key.startsWith("txt_")?"2":undefined,type: "text", id, placeholder: f.ph || "(not filled)", maxlength: f.type === "emoji" ? "8" : "300", class: f.type === "emoji" ? "emoji" : "" }); input.value = v || ""; input.addEventListener("input", () => setv(f, input.value)); input.addEventListener("blur", () => { const t = input.value.trim(); if (t !== input.value) { input.value = t; setv(f, t); } });
  }
  if (!canEdit) { if (input.matches("input,select,textarea,button")) input.disabled=true; input.querySelectorAll("input,select,textarea,button").forEach((x)=>x.disabled=true); }
  if (!canEdit && input.tagName === "SELECT") input.disabled = true;
  const field=el("div", { class: "field" }, el("label", { for: id, class: "flabel" }, f.label), el("span", { class: "h", text: f.help }), input);
  if(f.key.startsWith("txt_")&&effectiveWording()[f.key])field.append(el("small",{class:"h value-source",hidden:theme[f.key]?"":undefined,text:"Using app default; no saved override."}));
  if (["text","area","logo"].includes(f.type) && !v) field.append(el("small",{class:"h empty-field",text:"(not filled)"}));
  return field;
}
async function saveSection(s) {
  try {
    const base = clone(saved);
    for (const f of s.fields) { if (f.colors) { base.light[f.key] = theme.light[f.key]; base.dark[f.key] = theme.dark[f.key]; } else {base[f.key] = theme[f.key];if(f.type==="emoji")base[f.key+"_animated"]=theme[f.key+"_animated"];} }
    saved = clone((await persistAppearance(base)).theme); changed(); say(s.title + " saved. Other sections keep their last saved values.");
  } catch (e) { say(e.message, true); }
}
/* the preview follows the section being edited */
let activeSec = "presets";

function lum(h) { const m = /^#?([0-9a-f]{6})$/i.exec(h || ""); if (!m) return null; const v = [0, 2, 4].map((i) => { const c = parseInt(m[1].substr(i, 2), 16) / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); }); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; }
function ratio(a, b) { const x = lum(a), y = lum(b); if (x == null || y == null) return null; const hi = Math.max(x, y), lo = Math.min(x, y); return (hi + 0.05) / (lo + 0.05); }
const sampleFontRequests=new Map();
function loadSampleFont(key,custom,stacks){
  const spec=stacks[key],family=key==="custom"?custom.trim():spec?.[0]?.split(",")[0]?.replaceAll('"',"");
  if(spec&&!spec[1])return Promise.resolve(true);
  if(!family)return Promise.resolve(false);
  const request=key==="custom"?encodeURIComponent(family)+":wght@400;500;700":spec?.[1];
  if(!request)return Promise.resolve(false);
  if(sampleFontRequests.has(request))return sampleFontRequests.get(request);
  const work=new Promise(resolve=>{
    const link=el("link",{rel:"stylesheet",href:"https://fonts.googleapis.com/css2?family="+request+"&display=swap"});let settled=false;
    const done=ok=>{if(settled)return;settled=true;clearTimeout(timer);resolve(ok)};
    const timer=setTimeout(()=>done(false),6500);
    link.onerror=()=>done(false);link.onload=async()=>{try{done((await document.fonts.load('16px "'+family+'"')).length>0)}catch{done(false)}};
    document.head.append(link);
  });sampleFontRequests.set(request,work);return work;
}
function pvExtra() {
  const host = $("#pvextra"); if (!host) return;
  const sec = activeSec; host.hidden = !(sec === "colors" || sec === "fonts"); if (host.hidden) { return; }
  if (sec === "colors") {
    const c = (theme && theme[editMode]) || {};
    const pairs = [["Text on page", c.ink, c.bg], ["Text on cards", c.ink, c.surface], ["Soft text on page", c.muted, c.bg], ["Your bubble", c.ink, c.you], ["Reply bubble", c.ink, c.bot], ["Title color on page", c.brand, c.bg]];
    if(host.dataset.sample!=="colors"){
      host.dataset.sample="colors";
      host.replaceChildren(el("b",{text:"Colors and readability"}),el("div",{class:"crgrid"},...pairs.map(([n])=>el("div",{class:"cc"},el("span",{class:"crs"},"Aa"),el("span",{text:n}),el("span",{class:"rt"}),el("small",{class:"contrast-suggestion"})))),el("div",{class:"h",text:"WCAG AA for normal text requires 4.5:1. Ratios below that fail for normal-size text. Suggestions change text color only, against the displayed background. Apply a suggested hex value in Colors if you want it. Shared text roles affect several surfaces, so check all pairs again. Colors are never changed by this panel."}));
    }
    const quiet=matchMedia("(prefers-reduced-motion:reduce)").matches||["calm","none"].includes(theme.motion);
    pairs.forEach(([n,a,b],i)=>{
      const row=host.querySelectorAll(".cc")[i],sample=row.querySelector(".crs"),status=row.querySelector(".rt"),r=ratio(a,b),cls=r==null?"":r>=4.5?"green":r>=3?"blue":"red",text=r==null?"Not available":(r>=4.5?"Pass ":"Fail ")+r.toFixed(1)+":1";
      const changedStatus=status.textContent!==text||status.className!=="rt "+cls,hadStatus=!!status.textContent;
      sample.style.backgroundColor=b||"#fff";sample.style.color=a||"#000";
      row.title=n+(r==null?": ratio unavailable":r>=4.5?": easy to read":": too low for normal text");
      status.className="rt "+cls;status.textContent=text;
      const suggestion=row.querySelector(".contrast-suggestion");
      if(suggestion){
        const black=ratio("#000000",b),white=ratio("#ffffff",b),known=r!=null&&black!=null&&white!=null;
        suggestion.hidden=!(known&&r<4.5);
        if(known&&r<4.5){const color=black>=white?"#000000":"#ffffff",best=Math.max(black,white);suggestion.textContent="Try text "+color+": "+best.toFixed(1)+":1. Not applied.";suggestion.dataset.color=color;suggestion.dataset.ratio=String(best)}
        else{suggestion.textContent="";delete suggestion.dataset.color;delete suggestion.dataset.ratio}
      }
      if(quiet)row._statusAnimation?.cancel();
      if(changedStatus){row._statusAnimation?.cancel();if(hadStatus&&!quiet)row._statusAnimation=row.animate([{opacity:.65},{opacity:1}],{duration:160,easing:"ease-out"});}
    });
  } else {
    if(host.dataset.sample!=="fonts"){
      host.dataset.sample="fonts";
      host.replaceChildren(el("b",{text:"Font sample"}),el("div",{class:"fs-h",text:"How can I help today?"}),el("div",{class:"fs-b",text:"A good answer explains itself, then shows where it came from. 0123456789"}),el("div",{class:"h font-sample-status",role:"status"}));
    }
    const loader=$("#pv")?.contentWindow?.CCTheme,heading=host.querySelector(".fs-h"),body=host.querySelector(".fs-b"),status=host.querySelector(".font-sample-status");
    if(!loader)return;
    const custom=theme.custom_font||"",signature=JSON.stringify([theme.font,theme.heading_font,custom]),changedFamily=host.dataset.fontSelection!==signature,previousHeading=host.dataset.headingSelection;
    host.dataset.fontSelection=signature;
    const headingSignature=JSON.stringify([theme.heading_font,theme.heading_font==="custom"?custom:""]);
    const family=key=>key==="custom"&&custom?'"'+custom.replaceAll('"','')+'",system-ui,sans-serif':loader.fonts[key]?.[0]||"system-ui,sans-serif";
    heading.style.fontFamily=family(theme.heading_font);body.style.fontFamily=family(theme.font);
    heading.style.fontSize=(19*theme.font_size/100)+"px";body.style.fontSize=(13*theme.font_size/100)+"px";body.style.lineHeight=String(theme.line_height/100);
    const quiet=matchMedia("(prefers-reduced-motion:reduce)").matches||["calm","none"].includes(theme.motion);
    if(quiet)host._headingAnimation?.cancel();
    if(previousHeading&&previousHeading!==headingSignature){host._headingAnimation?.cancel();if(!quiet)host._headingAnimation=heading.animate([{opacity:.5},{opacity:1}],{duration:160,easing:"ease-out"});}
    host.dataset.headingSelection=headingSignature;
    if(changedFamily){
      const selected=[theme.font,theme.heading_font];
      status.textContent="Loading selected fonts... System fallback is shown until ready.";host.setAttribute("aria-busy","true");
      Promise.all(selected.map(key=>loadSampleFont(key,custom,loader.fonts))).then(results=>{
        if(host.dataset.sample!=="fonts"||host.dataset.fontSelection!==signature)return;
        host.setAttribute("aria-busy","false");
        status.textContent=results.every(Boolean)?"Selected fonts ready. Headline above, answer below.":"A selected font could not load. System fallback is shown; the selection is kept.";
      });
    }

  }
}
function pvFollow() {
  if (!theme) return;
  // Navigation updates the selected panel and its preview.
  window.CCPipelineFocus?.(activeSec);
  const setup=$("#sec-model .ollama-setup");if(setup)setup.hidden=cur.provider!=="ollama";
  const m = activeSec === "model", card = $("#pvmodel"), fr = $("#pv"), cap = $("#pvcap");
  const names = { presets: "Whole look", wording: "Wording", colors: "Colors", background: "Background", fonts: "Fonts", shape: "Shape and spacing", emoji: "Icons", motion: "Motion", layout: "Layout", model: "Model" };
  if (cap) cap.textContent = "Showing: " + (names[activeSec] || "Chat");
  // The icons sample is the one panel a reader has to inspect up close, so let the frame take focus there.
  if (fr) { const look = activeSec === "emoji"; fr.style.pointerEvents = look ? "auto" : ""; fr.tabIndex = look ? 0 : -1; }
  if (card.hidden === m) { (m ? card : fr).hidden = false; (m ? fr : card).hidden = true; if(!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion)) (m ? card : fr).animate([{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }], { duration: 180, easing: "ease-out" }); }
  { const pn = document.querySelector(".pvnote:not(#pvcap)"), ph = document.querySelector(".pvhead b"), pm = $("#pvmode"); if (pn) pn.hidden = m; if (ph) ph.textContent = m ? "Model status" : "Live preview"; if (pm) pm.hidden = m; }
  if (m) {
    const k = keyInfo[cur.provider] || {}, r = $("#testres"), st = r && r.classList.contains("ok") ? "ok" : (r && r.classList.contains("bad") ? "bad" : "");
    const keyTxt = k.source === "saved" ? "Key saved on this computer" : (k.source === "env" ? "Key from environment variable" : (k.needed === false ? "No key needed" : "No key yet"));
    if(!card.querySelector(".pvm-provider-name"))card.replaceChildren(el("div",{class:"pvm-top"},el("span",{class:"pvm-provider-logo"}),el("div",{},el("b",{class:"pvm-provider-name"}),el("div",{class:"pvm-row pvm-model-name"}))),el("div",{class:"pvm-row pvm-key-state"}),el("div",{class:"pvm-badge"}),el("div",{class:"pvm-row pvm-connection-state"}));
    const logo=card.querySelector(".pvm-provider-logo");if(logo.dataset.provider!==cur.provider){logo.replaceChildren(mark(cur.provider));logo.dataset.provider=cur.provider;}
    card.querySelector(".pvm-provider-name").textContent=NAMES[cur.provider]||cur.provider;
    card.querySelector(".pvm-model-name").textContent=chosenModel()||(cur.provider==="mock"?"Built-in demo, no model needed":"No model chosen yet");
    card.querySelector(".pvm-key-state").textContent=keyTxt;
    const badge=card.querySelector(".pvm-badge"),testing=r?.classList.contains("busy"),assumed=r?.dataset.assumed==="1";badge.className="pvm-badge "+(testing?"busy":st);badge.textContent=cur.provider==="mock"?"Offline demo":testing?"Testing connection":st==="ok"?(assumed?"Key ready":"Connected"):st==="bad"?"Not working":"Not tested yet";
    const detail=card.querySelector(".pvm-connection-state");detail.className="pvm-row pvm-connection-state "+st;detail.textContent=cur.provider==="mock"?"Built-in answers. No AI connection or paid calls.":assumed?"Key found on the host. Not tested with the provider yet.":((r?.innerText)||"Press Test connection to check the key and model.");

  }
  pvExtra();
  { let cp = $("#pvcloud"); if (!cp) { cp = el("div", { id: "pvcloud", class: "pvcloud" }); card.after(cp); }
    const stc = $("#testres")?.classList.contains("ok"); cp.hidden = !m || !!stc;
    if(m){
      if(!cp.querySelector(".cpick")){
        cp.replaceChildren(el("b",{text:"Suggested cloud models"}),...CLOUD_PICKS.map(c=>{
          const button=el("button",{type:"button",class:"mini",text:"Use"}),status=el("small",{class:"cloud-selection-status"}),row=el("div",{class:"cpick","data-model":c.id},mark(c.p),el("div",{class:"cpt"},el("b",{text:c.name}),el("span",{class:"h",text:c.why}),status),button);
          button.onclick=async()=>{if(!(await CCDialog.confirm("Select "+c.name+" for the unsaved answer settings? This changes the provider and model only. Keys stay unchanged; save answer settings when ready.",{title:"Select model?",okText:"Select"})))return;selectRecommendation(c.p,c.id);const tr=$("#testres");tr.textContent="";tr.className="testres";pvFollow();};return row;
        }),el("div",{class:"h"},"Taken from ",el("a",{href:"https://developers.openai.com/api/docs/models/gpt-4.1-mini",target:"_blank",rel:"noopener",text:"OpenAI"})," and ",el("a",{href:"https://ai.google.dev/gemini-api/docs/models",target:"_blank",rel:"noopener",text:"Google"})," model pages checked on 13 Oct 2026. Suggested for low latency, not measured comparisons or verified for your account. Use Refresh list after adding a key."));
      }
      CLOUD_PICKS.forEach(c=>{const row=[...cp.querySelectorAll(".cpick")].find(n=>n.dataset.model===c.id),selected=cur.provider===c.p&&chosenModel()===c.id,button=row.querySelector("button"),status=row.querySelector(".cloud-selection-status");button.disabled=selected||!canEdit;button.textContent=selected?"Selected":"Use";button.setAttribute("aria-pressed",String(selected));const k=keyInfo[c.p]||{};status.textContent=selected?(k.needed!==false&&!k.has?"Key needed. Not saved.":"Selected. Not saved."):"";});
    }
  }
  { const box = $("#ollamabox"); if (box) { const cpn = $("#pvcloud"); if (box.previousElementSibling !== cpn) cpn.after(box); box.hidden = !m; if (m && !box.dataset.loaded) ollamaPanel(); }
    let hist = $("#pvhist"); if (!hist) { hist = el("div", { id: "pvhist", class: "pvhist" }); card.parentNode.append(hist); }
    hist.hidden = !(m && testLog.length); hist.replaceChildren(el("b", { text: "Recent tests" }), ...testLog.map((x) => el("div", { class: "pvh-row" }, el("span", { class: "fitdot " + (x.ok ? "green" : "red") }), el("span", { text: x.p + (x.ok ? " worked" : " failed"),title:x.detail || "" }), el("span", { class: "h", text: x.t })))); }
}
function pvPop() { const f = document.getElementById("pv"); if (!f || matchMedia("(prefers-reduced-motion:reduce)").matches || ["calm","none"].includes(theme.motion)) return; f.animate([{ opacity: .75 }, { opacity: 1 }], { duration: 220, easing: "ease-out" }); }
let selectedColorField=null;
window.addEventListener("resize",()=>{if(selectedColorField)showSelectedColor(selectedColorField)});
function showSelectedColor(f){
  selectedColorField=f;
  const sec=document.getElementById('sec-colors'),bar=sec?.querySelector('.selected-color-summary');if(!bar)return;
  const value=get(f)||'',nav=document.getElementById('settingsNavTop');
  bar.style.top=((nav?.getBoundingClientRect().height||0)+8)+'px';bar.hidden=false;
  bar.querySelector('b').textContent=f.label+' · '+editMode+' theme';
  bar.querySelector('.selected-color-value').textContent=value||'App default';
  bar.querySelector('.selected-color-chip').style.backgroundColor=value||'transparent';
}
function syncColorEditor(sec) {
  sec.querySelectorAll('[data-m]').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.m===editMode)));
  const spec=SECTIONS.find(s=>s.id==='colors');
  for(const f of spec.fields.filter(f=>f.colors)){
    const swatch=sec.querySelector('#f-'+(f.colors&&f.key==='sidebar'?'color-sidebar':f.key));if(!swatch)continue;
    const value=get(f)||'';swatch.value=value||'#888888';swatch.style.setProperty('--swatch-color',swatch.value);const hex=swatch.closest('.colorrow')?.querySelector('.hex');if(hex){hex.value=value;hex.setAttribute("aria-invalid","false");hex.setCustomValidity("")}
  }
  if(selectedColorField)showSelectedColor(selectedColorField);
}
function drawLook() {
  const floating=$("#savebar");if(floating)$("main.card").append(floating);
  const root = $("#look"),extra=new Map([...root.querySelectorAll("section.tile")].map(sec=>[sec.id,[...sec.querySelectorAll(":scope > .workspace-fields")]])); root.replaceChildren();
  for (const s of SECTIONS) {
    const sec = el("section", { class: "tile", id: "sec-" + s.id });
    const head = el("div", { class: "head" }, el("span", { class: "ic " + s.tone, text: s.icon }), el("div", {}, el("b", { text: s.title }), el("small", { text: s.sub })), el("button", { type: "button", class: "mini reset", title: "Put this group back to the defaults", disabled: canEdit ? undefined : "", onclick: () => resetGroup(s) }, "Reset group"));
    head.querySelector("button.reset")?.remove();sec.append(head, el("div", { class: "help", text: s.help }));
    if (s.modeTabs) {
      const tabs = el("div", { class: "seg mini", role: "radiogroup", "aria-label": "Color set being edited" });
      for (const m of ["light", "dark"]) tabs.append(el("button", { type: "button", "data-m": m, role: "radio", "aria-checked": String(editMode === m), onclick: () => { editMode = m; syncColorEditor(sec); pushPreview(); } }, "Edit " + m + " theme"));
      sec.append(tabs);
      const selected=el('div',{class:'selected-color-summary',hidden:''},el('span',{class:'selected-color-chip','aria-hidden':'true'}),el('div',{},el('b'),el('span',{class:'selected-color-value'})));
      sec.append(selected);

    }
    const byKey = Object.fromEntries(s.fields.map((f) => [f.key, f])); const gs = GROUPS[s.id];
    if (!gs) { const grid = el("div", { class: "fields" }); s.fields.forEach((f) => grid.append(control(f))); sec.append(grid); }
    else {
      const used = new Set();
      for (const [title, keys, collapsed] of gs) {
        const fs = keys.map((k) => byKey[k]).filter(Boolean); if (!fs.length) continue; fs.forEach((f) => used.add(f.key));
        const grid = el("div", { class: "fields" + (fs.every((f) => f.type === "color") ? " colorlist" : "") }); fs.forEach((f) => { const c = control(f); if (c && c.dataset) c.dataset.k = f.key; grid.append(c); });
        if (collapsed) { const d = el("details", { class: "grp" }, el("summary", { text: title }), grid); d.addEventListener("toggle",()=>{if(d.open&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion))revealMotion(grid,[{opacity:0,transform:"translateY(4px)"},{opacity:1,transform:"none"}],{duration:160,easing:"ease-out"})}); sec.append(d); }
        else sec.append(el("div", { class: "grp" }, el("h4", { text: title }), grid));
      }
      const rest = s.fields.filter((f) => !used.has(f.key)); if (rest.length) { const g = el("div", { class: "fields" }); rest.forEach((f) => g.append(control(f))); sec.append(el("details", { class: "grp" }, el("summary", { text: "More options" }), g)); }
    }
    sec.append(el("div", { class: "secfoot" }, el("button", { type: "button", class: "go ghost", disabled: canEdit ? undefined : "", onclick: () => resetGroup(s) }, "Reset this section")));
    for(const panel of extra.get(sec.id)||[])sec.append(panel);
    root.append(sec);
  }
  buildMenu();if(selectedColorField)showSelectedColor(selectedColorField);
}
async function resetGroup(s) { if (!(await CCDialog.confirm(s.id==="wording"?"Reset App name, Welcome line, logo and all other wording to the app defaults? Other Appearance sections stay unchanged.":"Reset only " + s.title + " to the default? Other Appearance sections stay unchanged.",{title:"Reset section?",okText:"Reset",danger:true}))) return; const d = meta.default; for (const f of s.fields) { if (f.colors) theme[editMode][f.key] = d[editMode][f.key]; else {theme[f.key] = d[f.key];if(f.type==="emoji")theme[f.key+"_animated"]=d[f.key+"_animated"];} } drawLook(); changed(); const section=document.getElementById("sec-"+s.id);if(section){const notice=el("p",{class:"section-reset-confirmation",role:"status",text:s.title+" reset to defaults. Other sections unchanged."});section.querySelector(".secfoot").prepend(notice);section.querySelector(".secfoot button")?.focus({preventScroll:true});} }
function setPvMode(m) { document.querySelectorAll("#pvmode button").forEach((b) => { const selected = b.dataset.m === m; b.setAttribute("aria-checked", String(selected)); b.tabIndex = selected ? 0 : -1; }); }
function buildMenu() {
 const m=$("#menu");m.replaceChildren();document.body.classList.add("settings-tabs");let top=$("#settingsNavTop");if(!top){top=el("div",{id:"settingsNavTop"});$(".layout").before(top)}top.replaceChildren();
 const groups=[["start","Workspace",[["finish","Setup","Setup"],["portable","Load and share"],["workspace-list","Imported workspaces","Workspace"],["workspace-changes","Changes","Changes"],["workspace-backup","Backup","Backup"],["workspace-tests","Test questions","Test questions"],["workspace-deploy","Deploy plan","Deploy"],["search","Sources and APIs"]]],["config","Answers",[["model","Model and key"],["prompts","Prompts"],["code","Code helpers"]]],["frontend","Appearance",[["presets","Presets & setups"],...SECTIONS.map(s=>[s.id,s.title])]], ["manage","Maintenance",[["freshness","Document freshness"],["budget","Budget"]]]];
 const rail=el("div",{class:"category-tabs",role:"tablist","aria-label":"Configuration groups","aria-orientation":"horizontal"});top.append(rail);
 const panels=el("div",{class:"section-tabs"});m.append(panels);
 function showSection(id,link){
  if(document.body.classList.contains('simple')&&!['model','finish','presets','freshness'].includes(id))window.CCSettingsSetMode?.('advanced');
  document.body.classList.toggle("settings-workspace-operation",id.startsWith("workspace-"));
  if(id.startsWith("workspace-"))id="finish";
  document.querySelectorAll("#col>section.tile,#look>section.tile").forEach(n=>{n.classList.toggle("settings-active-panel",n.id==="sec-"+id)});
  $("#look").classList.toggle("settings-active-look",!!document.querySelector("#look #sec-"+id));
  document.body.classList.toggle("settings-appearance-active",link.closest(".nav-group").dataset.group==="frontend");
  const savebar=$("#savebar");if(savebar)$("#sec-"+id)?.append(savebar);
  document.body.dataset.settingsSection=id;activeSec=id;pvFollow();if(location.hash!==link.hash){if(window.ccRestoreNavigation)history.replaceState(null,"",link.hash);else history.pushState(null,"",link.hash)}
  const mobileSelect=document.getElementById("mobileSection");if(mobileSelect)mobileSelect.value=link.hash;
  m.querySelectorAll("a").forEach(n=>{n.classList.toggle("on",n===link);n.setAttribute("aria-current",n===link?"page":"false")});if(innerWidth<=760){const p=link.parentElement;p.scrollTo({left:Math.max(0,link.offsetLeft-p.offsetLeft-2),behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})}
 }
  // A restored deep-link scroll can leave a new panel above the sticky preview.
  // Bring its top below the same toolbar edge without moving an already visible panel.
 function alignOpenedPanel(id){requestAnimationFrame(()=>{if(innerWidth<=1180){const panel=document.getElementById('sec-'+id);if(panel?.getClientRects().length){const top=panel.getBoundingClientRect().top;if(top<16||top>innerHeight-80)window.scrollBy({top:top-16,behavior:'instant'})}return;}const panel=document.getElementById('sec-'+id),toolbar=document.querySelector('.pvhead');if(!panel||!toolbar||!panel.getClientRects().length)return;const gap=panel.getBoundingClientRect().top-toolbar.getBoundingClientRect().top;if(gap < -1)window.scrollBy({top:gap,behavior:'instant'})});}

 function showGroup(id){
  panels.querySelectorAll(".nav-group").forEach(n=>n.hidden=n.dataset.group!==id);
  rail.querySelectorAll("button").forEach(n=>{const on=n.dataset.group===id;n.setAttribute("aria-selected",String(on));n.tabIndex=on?0:-1});
 }
 for(const [id,title,items] of groups){
  const panel=el("div",{class:"nav-group","data-group":id,id:"settings-group-"+id,role:"tabpanel"});
  const tab=el("button",{type:"button",role:"tab","data-group":id,"aria-controls":panel.id,text:title,onclick:()=>{showGroup(id);const entry=document.body.classList.contains("simple")&&id==="config"?panel.querySelector('a[href="#sec-model"]'):panel.querySelector("a");entry.click()}});const tabMeta={start:['Workspace','App, sources & previews','M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z'],config:['Answers','Models & prompts','M4 4h16v12H9l-5 4z M8 8h8 M8 12h5'],frontend:['Appearance','Theme & wording','M12 3a9 9 0 1 0 0 18h2a2 2 0 0 0 0-4h-1a2 2 0 0 1 0-4h2a6 6 0 0 0 6-6c0-2-4-4-9-4z M7 8h.01 M11 6h.01 M7 13h.01'],manage:['Maintenance','Documents & limits','M4 11a8 8 0 1 1 2 7 M4 4v7h7 M12 7v5l3 2']}[id];tab.textContent='';const icon=el('span',{class:'tab-icon','aria-hidden':'true'});icon.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path pathLength="100" d="'+tabMeta[2]+'"/></svg>';tab.append(icon,el('span',{class:'tab-copy'},el('b',{text:title}),el('small',{text:tabMeta[1]})));rail.append(tab);
  const sectionHints={model:['AI','Provider and access'],search:['API','Search connections'],prompts:['Aa','Answer instructions'],code:['</>','Custom search logic'],finish:['01','Setup checklist'],portable:['↗','Import or export'],presets:['◐','Start with a theme'],freshness:['↻','Keep sources current'],budget:['$','Usage and limits']};
  for(const [section,label,workspace] of items){const meta=sectionHints[section]||[id==='frontend'?'◐':'↗',id==='frontend'?'Style your app':'Manage this workspace'];const link=el("a",{"data-workspace":workspace,"data-label":label,"aria-label":label,href:"#sec-"+section,onclick:e=>{e.preventDefault();if(window.CCSettingsTop)window.CCSettingsTop.set('manual');else{try{localStorage.setItem('cc_cfg_top_v1','manual')}catch(_){}}showGroup(id);if(workspace)document.dispatchEvent(new CustomEvent("cc-workspace-open",{detail:workspace}));showSection(section,e.currentTarget);alignOpenedPanel(section.startsWith("workspace-")?"finish":section)}});const sectionIcon=el('span',{class:'section-card-icon','aria-hidden':'true'});const paths={model:'M8 3h8v4h4v10h-4v4H8v-4H4V7h4z M9 10h.01 M15 10h.01 M9 14h6',search:'M10 4a6 6 0 1 0 0 12 6 6 0 0 0 0-12 M15 15l6 6',prompts:'M4 4h16v12H9l-5 4z M8 8h8 M8 12h5',code:'M8 6l-6 6 6 6 M16 6l6 6-6 6 M14 3l-4 18',finish:'M9 6h11 M9 12h11 M9 18h11 M4 6l1 1 2-2 M4 12l1 1 2-2 M4 18l1 1 2-2',portable:'M7 4L3 8l4 4 M3 8h13 M17 20l4-4-4-4 M21 16H8','workspace-list':'M3 7a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z','workspace-changes':'M12 20h9 M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z','workspace-backup':'M3 4h18v4H3z M5 8v11a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8 M10 12h4','workspace-tests':'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M9.1 9a3 3 0 0 1 5.8 1c0 2-3 2.5-3 4 M12 18h.01','workspace-deploy':'M22 2L11 13 M22 2l-7 20-4-9-9-4 20-7z',presets:'M12 2l10 6-10 6L2 8l10-6z M2 14l10 6 10-6',wording:'M4 7V5h16v2 M12 5v14 M9 19h6',colors:'M12 3s6 6.3 6 10.5A6 6 0 0 1 6 13.5C6 9.3 12 3 12 3z',background:'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z M8.5 10a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3 M21 15l-5-5-11 11',fonts:'M5 20L12 4l7 16 M7.5 14h9',shape:'M4 3h8v8H4z M16 12a5 5 0 1 0 0 10 5 5 0 0 0 0-10z',emoji:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20z M8 14s1.5 2 4 2 4-2 4-2 M9 9h.01 M15 9h.01',motion:'M13 2L3 14h9l-1 8 10-12h-9l1-8z',layout:'M4 4h16v16H4z M4 10h16 M10 10v10',freshness:'M21 12a9 9 0 1 1-2.6-6.3 M21 3v6h-6',budget:'M12 2v20 M17 5.5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6'};sectionIcon.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path pathLength="100" d="'+(paths[section]||'M4 5h16v14H4z M8 9h8 M8 13h5')+'"/></svg>';link.append(sectionIcon,el('span',{class:'section-card-copy'},el('b',{text:label}),el('small',{text:meta[1]})));panel.append(link)}panels.append(panel);
 }
 rail.addEventListener("keydown",e=>{if(!["ArrowDown","ArrowUp","ArrowLeft","ArrowRight","Home","End"].includes(e.key))return;e.preventDefault();const tabs=[...rail.querySelectorAll("button")],i=tabs.indexOf(document.activeElement),n=e.key==="Home"?0:e.key==="End"?tabs.length-1:(i+(["ArrowDown","ArrowRight"].includes(e.key)?1:-1)+tabs.length)%tabs.length;tabs[n].focus();tabs[n].click()});
 const mobileLabel=el("label",{class:"mobile-section-label",for:"mobileSection",text:"Go to a setting"}),mobileSelect=el("select",{id:"mobileSection","data-native":"true","aria-label":"Configuration section"});
 for(const [group,title] of groups){const optgroup=el("optgroup",{label:title});for(const link of panels.querySelectorAll('.nav-group[data-group="'+group+'"] a'))optgroup.append(el("option",{value:link.hash,text:link.dataset.label}));mobileSelect.append(optgroup)}
 mobileSelect.addEventListener("change",()=>{m.querySelector('a[href="'+mobileSelect.value+'"]')?.click();const section=document.querySelector('.settings-active-panel');section?.setAttribute('tabindex','-1');section?.focus({preventScroll:true});section?.scrollIntoView({block:'start',behavior:'instant'})});m.append(mobileLabel,mobileSelect);
 if(!window.ccSettingsPopstateBound){window.ccSettingsPopstateBound=true;window.addEventListener('popstate',()=>{const target=document.querySelector('#menu a[href="'+location.hash+'"]');if(target){window.ccRestoreNavigation=true;target.click();window.ccRestoreNavigation=false}})}const requested=m.querySelector('a[href="'+location.hash+'"]');if(requested&&document.body.classList.contains('simple')&&!['#sec-model','#sec-finish','#sec-presets','#sec-freshness'].includes(requested.hash))window.CCSettingsSetMode?.('advanced');const first=requested||m.querySelector(document.body.classList.contains('simple')?'a[href="#sec-model"]':'a[href="#sec-finish"]');showGroup(first.closest(".nav-group").dataset.group);showSection(first.hash.replace("#sec-",""),first);const activeWorkspace=document.getElementById("workspacePanel")?.dataset.activePanel;if(first.dataset.workspace&&(!activeWorkspace||(first.dataset.workspace!=="Setup"&&first.dataset.workspace!==activeWorkspace)))document.dispatchEvent(new CustomEvent("cc-workspace-open",{detail:first.dataset.workspace}));document.dispatchEvent(new CustomEvent("cc-settings-nav-ready"));if(location.hash.startsWith("#sec-"))alignOpenedPanel(document.body.dataset.settingsSection);
}
window.CCSettingsRefreshNavigation=buildMenu;
window.addEventListener("hashchange",()=>{if(theme)buildMenu()});
function presetTheme(p){const t=Object.assign(clone(meta.default),clone(p));t.light=Object.assign(clone(meta.default.light),p.light||{});t.dark=Object.assign(clone(meta.default.dark),p.dark||{});return t;}
function lookSignature(t){const n=clone(t);for(const k of Object.keys(n))if(k.startsWith("txt_")||k.startsWith("logo"))delete n[k];return JSON.stringify(Object.fromEntries(Object.entries(n).sort()));}
function syncPreset(){if(!theme||!meta)return;const name=Object.entries({...PRESETS,...MORE_PRESETS}).find(([n,p])=>lookSignature(presetTheme(p))===lookSignature(theme))?.[0];document.querySelectorAll("#presets [data-preset]").forEach(b=>{const on=b.dataset.preset===name;b.setAttribute("aria-pressed",String(on));b.classList.toggle("selected",on)});let note=$("#presetCurrent");if(!note){note=el("p",{id:"presetCurrent",class:"h",role:"status"});$("#presets").before(note)}note.textContent=name?"Current preset: "+name:"Current look: Custom";}
function buildPresets() {
  const box = $("#presets"); box.replaceChildren();
  let showMore = Object.entries({...PRESETS,...MORE_PRESETS}).slice(4).some(([n,p])=>lookSignature(presetTheme(p))===lookSignature(theme));
  const draw = () => { const previousCards=new Map([...box.querySelectorAll("[data-preset]")].map(b=>[b.dataset.preset,b]));box.replaceChildren();
  const all = showMore ? Object.assign({}, PRESETS, MORE_PRESETS) : Object.fromEntries(Object.entries(PRESETS).slice(0, 4));
  for (const [name, p] of Object.entries(all)) {
    const t = presetTheme(p);
    const c = t.mode === "dark" ? t.dark : t.light;
    const retained=previousCards.get(name);if(retained){box.append(retained);continue;}
    const b = el("button", { type: "button", class: "preset", "data-preset":name,"aria-pressed":"false", title: "Preview " + name + " colors before applying. No change until you choose Apply preset.", disabled: canEdit ? undefined : "" }, el("span", { class: "sw", style: `background:linear-gradient(135deg,${c.bg} 0 50%,${c.brand} 50% 75%,${c.accent} 75%)` }), el("span", { class: "pn" }, el("span", { text: name }), el("small", { text: (FONTNAMES[t.font] || t.font) + (t.heading_font && t.heading_font !== t.font ? " + " + (FONTNAMES[t.heading_font] || t.heading_font) : "") })));
    b.addEventListener("click", () => {const dialog=el("dialog",{class:"preset-dialog","aria-label":"Preview "+name+" preset"}),heading=el("h2",{text:name+" preset"}),sample=el("section",{class:"preset-dialog-sample",style:"background:"+c.bg+";color:"+c.ink+";border-color:"+c.line}),apply=el("button",{type:"button",class:"go blue",text:"Apply preset"}),cancel=el("button",{type:"button",class:"go ghost",text:"Cancel"});sample.append(el("h3",{text:"How can I help today?",style:"font-family:"+(document.querySelector('#pv')?.contentWindow?.CCTheme?.fonts[t.heading_font]?.[0]||"Georgia,serif")}),el("p",{text:"This sample shows the preset colors. No setting has changed.",style:"font-family:"+(document.querySelector('#pv')?.contentWindow?.CCTheme?.fonts[t.font]?.[0]||"system-ui,sans-serif")}),el("div",{class:"preset-dialog-palette"},...[c.brand,c.accent,c.bg,c.surface,c.ink].map(color=>el("span",{style:"background:"+color,"aria-label":color}))));dialog.append(heading,el("p",{text:"Applying replaces appearance settings only. Your wording, prompts, sources and keys stay unchanged. Appearance then saves automatically."}),sample,el("div",{class:"keyrow"},cancel,apply));dialog.addEventListener("close",()=>{dialog.remove();b.focus()});cancel.onclick=()=>dialog.close();apply.onclick=()=>{dialog.close();const scroll=scrollY,previousLook=clone(theme); const keep = ["txt_title", "txt_tagline", "txt_examples", "txt_placeholder", "txt_hint", "txt_disclaimer", "txt_sidebar", "txt_footer"]; for (const k of keep) t[k] = theme[k]; theme = t; editMode = theme.mode === "dark" ? "dark" : "light"; setPvMode(editMode); drawLook(); changed();offerPresetUndo(previousLook,theme);window.scrollTo({top:scroll,behavior:"instant"});requestAnimationFrame(()=>window.scrollTo({top:scroll,behavior:"instant"})); say("Preset \u201c" + name + "\u201d applied to the preview. Appearance saves automatically after a short pause.");};document.body.append(dialog);dialog.showModal();cancel.focus();dialog.append(el("small",{class:"h",text:"Fonts: "+(FONTNAMES[t.font]||t.font)+" / "+(FONTNAMES[t.heading_font]||t.heading_font)+". System fallback may be shown in this sample."}));});
    b.append(el("span",{class:"preset-selected","aria-hidden":"true",text:"✓"}));box.append(b);
  }
  const more = el("button", { type: "button", class: "preset more", "aria-expanded": showMore ? "true" : "false" }, showMore ? "Fewer presets" : "More presets");
  more.addEventListener("click", () => { showMore = !showMore; draw();syncPreset();if(showMore&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!["calm","none"].includes(theme.motion))revealMotion(box,[{opacity:.75},{opacity:1}],{duration:160,easing:"ease-out"}); });
  box.append(more); };
  draw();syncPreset();
}
function appearanceValid(){const bad=$("#col").querySelector(".field input[aria-invalid=true]");if(!bad)return true;say("Fix the marked appearance field before saving.",true);bad.scrollIntoView({block:"center",behavior:"instant"});bad.focus();return false}
async function init() {
  const c = await api("/api/config"); window.CCLoadedApp = c; $("#lead").textContent = "Editing " + c.app.title + ". " + (c.app.tagline ? c.app.tagline.replace(/[.!?]$/, "") + ". " : "") + "Keys stay on the server that runs this app."; $("#h").textContent = c.app.title + " configuration"; document.title = c.app.title + " configuration";
  const overview = el("details", {class:"loaded-app",id:"loadedApp"}, el("summary", {text:"Loaded workspace: " + c.app.title}), el("p", {text:c.app.tagline || ""}), el("small", {text:"Sources: " + c.sources.map(x=>x.label || x.id).join(", ")}));
  $("#lead").after(overview);
  if (c.generated_workspace) {
    const takeHome = el("button", { type: "button", class: "go", text: "Take this app home" });
    const note = el("p", { class: "h", role: "status", text: "Download saved settings, sources and drafts without keys or chats." });
    takeHome.onclick = () => window.downloadWorkspace(takeHome, note);
    overview.after(takeHome, note);
  }
  const sourceOverview=el("div",{class:"loaded-source-overview",role:"status"});window.CCSourceOverview=sourceOverview;
  const sourceNames={local_files:"Local documents",http_json:"Custom API",pubmed:"PubMed",arxiv:"arXiv",python:"Python helper",web_search:"Web search",wikipedia:"Wikipedia",crossref:"Crossref",openalex:"OpenAlex"};
  /* Reachability is per source: say which sources were live-checked instead of repeating an untested claim beside a checked card. */
  let liveChecks={},liveDay='';
  const checkable=['wikipedia','arxiv','pubmed','crossref','openalex'];
  const loadLiveChecks=async()=>{try{const st=await api('/api/workspace/status');const rows=(st&&st.last_live&&st.last_live.results)||[];liveChecks=Object.fromEntries(rows.filter(r=>r&&r.item).map(r=>[r.item,r]));liveDay=st.last_live.at?new Date(st.last_live.at*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'}):''}catch{liveChecks={};liveDay=''}};
  const reachabilityNote=(sources,saved)=>{
    const base=saved?'Saved to the app file. Restart this workspace to apply these sources.':'Sources from the loaded app file.';
    const names=[...new Set((sources||[]).map(s=>s.type).filter(t=>checkable.includes(t)))];
    const checked=names.filter(t=>liveChecks[t]),missing=names.filter(t=>!liveChecks[t]);
    const label=t=>sourceNames[t]||t;
    if(!checked.length)return base+' Reachability has not been tested. Optional web searches below do not replace these sources.';
    return base+' Live check'+(liveDay?' '+liveDay:'')+': '+checked.map(label).join(', ')+'.'+(missing.length?' Not checked yet: '+missing.map(label).join(', ')+'.':'')+' Optional web searches below do not replace these sources.';
  };
  const sourceSummary=(sources,saved=false)=>{
    let title=sourceOverview.querySelector('b'),note=sourceOverview.querySelector('small');if(!title){title=el('b');note=el('small');sourceOverview.append(title,note)}title.textContent=saved?'Saved workspace sources':'Configured workspace sources';
    const previous=new Map([...sourceOverview.querySelectorAll('p[data-source-id]')].map(n=>[n.dataset.sourceId,n])),scroll=window.scrollY;sourceOverview.querySelector('.no-workspace-sources')?.remove();
    for(const x of sources){const id=x.id||x.label,text=(x.label||x.id)+' · '+(sourceNames[x.type]||x.type||'Source');let row=previous.get(id),changed=!row||row.textContent!==text;if(!row)row=el('p',{'data-source-id':id});row.textContent=text;sourceOverview.insertBefore(row,note);previous.delete(id);if(changed&&saved&&!matchMedia('(prefers-reduced-motion:reduce)').matches&&!['calm','none'].includes(theme?.motion))revealMotion(row,[{opacity:.65},{opacity:1}],{duration:160,easing:'ease-out'})}
    previous.forEach(n=>n.remove());if(!sources.length)sourceOverview.insertBefore(el('p',{class:'no-workspace-sources local-empty',text:'No sources configured.'}),note);
    note.textContent=reachabilityNote(sources,saved);if(saved)window.scrollTo({top:scroll,behavior:'instant'});
  };await loadLiveChecks();sourceSummary(c.sources);
  document.addEventListener("cc-workspace-saved",e=>{if(e.detail?.config?.sources)sourceSummary(e.detail.config.sources,true)});
  const search=$("#sec-search");if(search)search.prepend(sourceOverview);
  const d = await api("/api/settings"); cur = d.settings; canEdit = d.can_edit; try { keyInfo = (await api("/api/provider/status")).keys || {}; } catch (e) { keyInfo = {}; }
  const th = await api("/api/theme"); theme = th.theme; document.documentElement.dataset.motion=["calm","none"].includes(theme.motion)?"none":theme.motion; meta = th.meta; window.CCBuilderEnums={...meta.enums,font:Object.keys(meta.fonts).concat("custom"),heading_font:Object.keys(meta.fonts).concat("custom")}; saved = clone(theme); canEdit = canEdit && th.can_edit !== false;
  const seg = $("#seg");
  buildChips(d.providers);
  draw(); savedAnswer=read(); await states(); buildPresets(); drawLook(); compactHelp();
  document.querySelectorAll("#pvmode button").forEach((b) => {
    b.addEventListener("click", () => { setPvMode(b.dataset.m); pushPreview(); });
    b.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const buttons = [...document.querySelectorAll("#pvmode button")];
      const index = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1 : (buttons.indexOf(b) + (["ArrowLeft", "ArrowUp"].includes(event.key) ? -1 : 1) + buttons.length) % buttons.length;
      buttons[index].click(); buttons[index].focus();
    });
  });
  $("#pv").addEventListener("load", () => { pushPreview(); });
  if (!canEdit) say("View only. Open this page on the computer running the app, or sign in as the admin, to change anything.");
  $("#temp").addEventListener("input", () => {$("#tv").textContent = (+$("#temp").value).toFixed(2);sliderVisuals()});
  $("#topk").addEventListener("input", () => {$("#kv").textContent = $("#topk").value;sliderVisuals()});
  $("#modelPick").addEventListener("change", pickChanged);
  // Key actions and Refresh rebuild the picker from cur.model. Keep typed edits.
  for(const id of ["base","temp","outputLimit"]){$("#"+id).addEventListener("input",()=>{$("#testres").className="testres";$("#testres").textContent="Model settings changed. Test this selection when ready.";pvFollow()})}
  $("#model").addEventListener("input", () => { if ($("#modelPick").value === OTHER) cur.model = $("#model").value.trim(); $("#testres").className="testres";$("#testres").textContent="Model changed. Test this selection when ready.";pvFollow(); });
  $("#refreshModels").addEventListener("click", () => loadModels(true));
  $("#keysave").addEventListener("click", async () => { if($("#keysave").dataset.running==="true")return;const provider=cur.provider;const v = $("#apikey").value.trim(); if (!v) { say("Paste a key first.", true); return; } $("#keysave").dataset.running="true";try { const r = await api("/api/provider/key", { provider, key: v }); keyInfo[provider] = r.key; if(cur.provider===provider&&$("#apikey").value.trim()===v)$("#apikey").value = ""; await provExtras(); say("Key saved privately in this workspace. Setup diagnostics completed; live validity is not checked.");
    document.dispatchEvent(new CustomEvent("cc-key-saved",{detail:{kind:"model",provider,diagnostics:r.diagnostics}})); } catch (e) { say(e.message, true); } finally {$("#keysave").dataset.running="false"} });
  $("#keyclear").addEventListener("click", async () => { if($("#keyclear").dataset.running==="true")return;$("#keyclear").dataset.running="true";const provider=cur.provider;try { const r = await api("/api/provider/key", { provider, clear: true }); keyInfo[provider] = r.key; await provExtras(); say("Key removed."); } catch (e) { say(e.message, true); } finally {$("#keyclear").dataset.running="false"} });
  $("#testconn").addEventListener("click",async()=>{
    const button=$("#testconn");if(button.dataset.running==="true")return;
    button.dataset.running="true";button.disabled=true;const restoreBusy=window.CCLoading?CCLoading.busy(button,"Testing..."):(button.textContent="Testing…",()=>{});
    const t=$("#testres"),provider=cur.provider,model=chosenModel(),base=$("#base").value.trim();
    t.className="testres busy";delete t.dataset.assumed;t.replaceChildren(el("span",{class:"connection-status-icon","aria-hidden":"true",text:"…"}),document.createTextNode("Testing..."));pvFollow();
    let ok=false,message="";
    try{const r=await api("/api/provider/test",{provider,model,base_url:base});ok=r.ok;message=r.message}catch(e){message=e.message}
    testLog.unshift({p:NAMES[provider]||provider,ok,detail:message,t:new Date().toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})});testLog.length=Math.min(testLog.length,5);
    if(cur.provider===provider&&chosenModel()===model&&$("#base").value.trim()===base){
      t.className="testres "+(ok?"ok":"bad");if(ok)t.textContent="Passed. "+message;else t.replaceChildren(el("span",{class:"connection-status-icon","aria-hidden":"true",text:"!"}),document.createTextNode("Failed. "+message));
      const tIco=t.querySelector(".connection-status-icon");if(tIco&&!matchMedia("(prefers-reduced-motion:reduce)").matches&&!['calm','none'].includes(theme.motion))revealMotion(tIco,[{opacity:0},{opacity:1}],{duration:160,easing:"ease-out"});
    } else if (t.classList.contains("busy")) { t.className="testres"; t.textContent="Model settings changed during the test. Test this selection when ready."; }
    button.dataset.running="false";button.disabled=!canEdit||testBlocked;restoreBusy();button.textContent="Test connection";pvFollow();
  });
  $("#apply").addEventListener("click", async function () {if(this.disabled)return;const label=this._savedLabel||this.textContent;let didSave=false;clearTimeout(this._savedTimer);this.classList.remove("save-confirmed");this.disabled=true;this.dataset.saving="true";this.textContent="Saving...";try {const submitted=read(),result=(await api("/api/settings", { settings: submitted })).settings;const edited=JSON.stringify(read())!==JSON.stringify(submitted);if(!edited){cur=result;savedAnswer={...submitted}}else{savedAnswer={...submitted}}recommendationPrior=null;$("#recommendationUndo")?.remove();document.dispatchEvent(new CustomEvent("cc-answer-saved",{detail:result}));localStorage.setItem("cc_config_changed", String(Date.now()));let extra="";const timeoutInput=document.querySelector('[data-workspace-field="provider.timeout"]');if(timeoutInput){const r=await saveProviderTimeout(timeoutInput.value);if(!r.ok&&r.stored!==undefined&&r.stored!==null)timeoutInput.value=String(r.stored);extra=providerTimeoutNote(r);}say((edited?"Previous answer settings saved. Newer edits are still unsaved.":"Applied. New questions use these settings. Edits to the app file itself, such as sources or prompts, take effect after a workspace restart.")+extra, extra.includes("did not save")); didSave=true; } catch (e) { say(e.message, true); }finally{const target=this.isConnected?this:$("#apply");if(target){target.disabled=!canEdit;target.dataset.saving="false";target.textContent=label;if(didSave)window.CCSavedFeedback(target,label);if(target.isConnected&&document.activeElement===document.body)target.focus()}} });
  $("#save").addEventListener("click", async function () {if(this.disabled)return;const setupName=$("#sname").value.trim().slice(0,60);if(!setupName){$("#sname").focus();return say("Enter a setup name first.",true);}if([...$("#states").options].some(o=>o.value===setupName)&&!(await CCDialog.confirm("Replace the saved setup named "+setupName+"?",{title:"Replace saved setup?",okText:"Replace"})))return;if(!appearanceValid())return;this.disabled=true;const label=this._savedLabel||this.textContent;let didSave=false;clearTimeout(this._savedTimer);this.classList.remove("save-confirmed");this.textContent="Saving...";try { $("#sname").removeAttribute("aria-invalid");const snapshot=clone(theme),response=await persistAppearance(snapshot);saved=clone(response.theme||snapshot);changed(); const n = (await api("/api/states/save", { name: setupName })).name; await states(); say("Saved as \u201c" + n + "\u201d."); didSave=true; } catch (e) { $("#sname").focus();$("#sname").setAttribute("aria-invalid","true");say(e.message, true); }finally{this.disabled=!canEdit;this.textContent=label;if(didSave)window.CCSavedFeedback(this,label)} });
  $("#states").addEventListener("change",syncDeleteLook);
  settingsReady=true;
  draw();
  document.dispatchEvent(new CustomEvent("cc-answer-ready"));
  $("#load").addEventListener("click", async function () {if(this.disabled)return;const n = $("#states").value; if (!n) return say("Choose a saved state first", true); if(!(await CCDialog.confirm("Restore this setup? It replaces the current appearance and model settings.",{title:"Restore setup?",okText:"Restore"})))return;const label=this.textContent;this.disabled=true;this.textContent="Restoring...";this.setAttribute("aria-busy","true");clearTimeout(autoTimer);try {await appearanceQueue.catch(()=>{});const restored = (await api("/api/states/load", { name: n })); cur = restored.settings; savedAnswer={...cur}; if(restored.theme){theme=restored.theme;saved=clone(theme);editMode=theme.mode==="dark"?"dark":"light";drawLook();changed();} draw(); localStorage.setItem("cc_config_changed", String(Date.now())); say("Loaded \u201c" + n + "\u201d."); } catch (e) { say(e.message, true); }finally{this.textContent=label;this.removeAttribute("aria-busy");syncDeleteLook()} });
  $("#del").addEventListener("click", async function () {if(this.disabled)return;const n = $("#states").value; if (!n) return say("Choose a saved look first", true); if (!(await CCDialog.confirm("Delete the saved look \"" + n + "\"?",{title:"Delete saved look?",okText:"Delete",danger:true}))) return;const label=this.textContent;this.disabled=true;this.textContent="Deleting...";this.setAttribute("aria-busy","true");try{await api("/api/states/delete", { name: n }); await states(); say("Deleted.");}catch(e){say(e.message,true)}finally{this.textContent=label;this.removeAttribute("aria-busy");syncDeleteLook()} });
  $("#saveLook").addEventListener("click", async function () {if(this.disabled||!appearanceValid())return;const returnFocus=document.activeElement===this;this.disabled=true;const label=this._savedLabel||this.textContent;let didSave=false;clearTimeout(this._savedTimer);this.classList.remove("save-confirmed");this.textContent="Saving...";try { const snapshot=clone(theme),response=await persistAppearance(snapshot);saved=clone(response.theme||snapshot);changed();say(JSON.stringify(theme)===JSON.stringify(saved)?"Appearance saved. The chat now uses it for everyone.":"Previous appearance edits saved. Newer edits are still unsaved."); didSave=true; } catch (e) { say(e.message, true); }finally{this.disabled=!canEdit;this.textContent=label;if(didSave)window.CCSavedFeedback(this,label);const target=this.isConnected?this:$("#saveLook"),focusLost=document.activeElement===document.body||document.activeElement===document.documentElement;if(target&&!target.disabled&&(returnFocus||focusLost))requestAnimationFrame(()=>{if(document.activeElement===document.body||document.activeElement===document.documentElement)target.focus({preventScroll:true})})} });
  $("#resetAll").addEventListener("click", async () => { if (!(await CCDialog.confirm("Reset only the look to the default? Prompts, sources, keys and helper drafts stay unchanged.",{title:"Reset look?",okText:"Reset",danger:true}))) return; theme = clone(meta.default); drawLook(); changed(); });
  const transferStatus=el("p",{id:"lookTransferStatus",class:"h",role:"status"});$("#exp").closest(".look-transfer").after(transferStatus);
  $("#exp").addEventListener("click",()=>{
    try{const blob=new Blob([JSON.stringify(theme,null,1)],{type:"application/json"}),url=URL.createObjectURL(blob),a=el("a",{href:url,download:"chatify-look.json"});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);transferStatus.textContent="Look file created. Download requested; check your downloads.";}catch(e){transferStatus.textContent="Look export failed. Try again.";}
  });
  $("#imp").addEventListener("change", async (e) => { const f = e.target.files[0]; if (!f) return; transferStatus.textContent="Checking look file...";try { const j = JSON.parse(await f.text());if(!j||Array.isArray(j)||typeof j!=="object"||!Object.keys(j).some(k=>k in meta.default))throw Error("Not a look file");for(const [k,v]of Object.entries(j)){if(k in meta.default&&!["light","dark"].includes(k)&&typeof v!==typeof meta.default[k])throw Error("Invalid field type");if(k in meta.enums&&!meta.enums[k].includes(v))throw Error("Invalid choice");if(k in meta.ranges&&(typeof v!=="number"||!Number.isFinite(v)||v<meta.ranges[k][0]||v>meta.ranges[k][1]))throw Error("Invalid number");if(["light","dark"].includes(k)&&(!v||Array.isArray(v)||typeof v!=="object"||Object.values(v).some(c=>typeof c!=="string"||!/^#[0-9a-f]{6}$/i.test(c))))throw Error("Invalid palette");}const t = Object.assign(clone(meta.default), j); t.light = Object.assign(clone(meta.default.light), j.light || {}); t.dark = Object.assign(clone(meta.default.dark), j.dark || {}); transferStatus.textContent="Look file valid. Waiting for your confirmation.";if(!(await CCDialog.confirm("Import this look? It replaces current appearance settings.",{title:"Import look?",okText:"Import"}))){transferStatus.textContent="Import cancelled. Appearance unchanged.";e.target.value="";return;} theme = t; drawLook(); changed(); transferStatus.textContent="Look imported into the preview. Appearance saves automatically after a short pause.";say(transferStatus.textContent); } catch (x) { transferStatus.textContent="That file is not a Chatify look file. Appearance unchanged.";say(transferStatus.textContent, true); } e.target.value = ""; });
}
// App export is separate from the saved-look JSON export.
document.getElementById("exportApp").addEventListener("click", async function () {
  if (!canEdit||!appearanceValid()) return;
  const status = document.getElementById("exportStatus");
  const includeKeys=document.getElementById("exportKeys").checked;
  // An unfinished provider switch (no model picked yet) cannot be saved, so it is not a
  // change the ZIP could be missing: comparing it would block export until the reader
  // picks a model they may not have chosen yet. Every other field still counts.
  const comparable=(v)=>{const c={...(v||{})};if(!c.model){delete c.provider;delete c.model;}return JSON.stringify(c)};
  const dirtyAnswer=typeof read==="function"&&typeof cur!=="undefined"&&comparable(read())!==comparable(savedAnswer||cur);
  const dirtyExtra=[...document.querySelectorAll(".workspace-fields-dirty")].some(n=>n.textContent.trim());
  if(dirtyAnswer||dirtyExtra||(typeof budgetDirty==="function"&&budgetDirty())){status.textContent="Save your unsaved changes before exporting, so the ZIP matches what is on screen.";return;}
  try {
    const checks=await api("/api/app-export-check");
    const excluded=checks.excluded.filter(x=>!(includeKeys&&/API keys/.test(x)));
    const text="Export readiness (offline checks only):\n\n"+checks.readiness.rows.filter(r=>["setup","warning","blocked"].includes(r.kind)).map(r=>r.item+": "+r.message).join("\n")+"\n\nNot included: "+excluded.join(", ")+"."+(includeKeys?"\n\nSaved API keys WILL be included because that box is ticked.":"")+"\n\nIncluded documents need your review before sharing. Download bundle?";
    if (!(await CCDialog.confirm(text,{title:"Download bundle?",okText:"Download"}))) return;
  } catch(e) { status.textContent=e.message;return; }
  this.disabled = true; status.textContent = "Preparing app export...";
  try {
    // Flush the current look so the ZIP matches the configuration on screen.
    clearTimeout(autoTimer);
    const snap = clone(theme);const persisted=await persistAppearance(snap);saved = clone(persisted.theme||snap);
    const headers = {};
    if (token) headers.Authorization = "Bearer " + token;
    if(includeKeys&&!(await CCDialog.confirm("This ZIP will contain saved API keys. Anyone receiving it can use them and incur costs. Only share privately with someone you trust. Include keys?",{title:"Include API keys?",okText:"Include keys",danger:true})))return;
    const response = await fetch("/api/app-export", includeKeys?{method:"POST",headers:{...headers,"Content-Type":"application/json"},body:JSON.stringify({include_keys:true,confirmed_sensitive_export:true})}:{ headers });
    if (!response.ok) { const error = await response.json(); throw new Error(error.error || "Export failed"); }
    const blob = await response.blob(), url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = "chatify-app.zip"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 60000);
    status.textContent = "App ZIP downloaded. Review the included documents before sharing.";
  } catch (error) { status.textContent = error.message; }
  finally { this.disabled = !canEdit; }
});

async function docsFreshness(force) {
  const box = $("#docsFreshness"),expanded=new Set([...$("#docsFreshness").querySelectorAll(".status-card")].filter(n=>n.querySelector("details")?.open).map(n=>n.querySelector("b")?.textContent));
  let loading=document.getElementById("docsLoading");box.classList.toggle("has-index-details",!!box.querySelector(".status-card"));if(!loading){loading=el("p",{id:"docsLoading",role:"status",text:"Checking local documents..."});box.prepend(loading)}
  box.setAttribute("aria-busy","true");try {
    const result = await api("/api/docs-freshness", force ? {} : undefined),scrollBeforeResult=window.scrollY;
    const counts=new Map([...box.querySelectorAll(".status-card")].map(n=>[n.querySelector("b")?.textContent,[...n.querySelectorAll(".index-count")].map(x=>x.dataset.count)]));box.replaceChildren();
    if (!result.sources.length) box.append(el("p",{text:"No local document folders configured. Add a local_files source in Sources and APIs."}),el("a",{href:"#sec-search",text:"Open Sources and APIs"}));
    for (const source of result.sources) {
      const checked = source.checked_at ? new Date(source.checked_at * 1000).toLocaleString() : "not checked";
      const line=el("div",{class:"status-card"},el("b",{text:source.label}),
        el("div",{class:"status-stats"},el("span",{class:"index-count", "data-count":String(source.documents),text:source.documents+" "+(source.documents===1?"document":"documents")}),el("span",{class:"index-count", "data-count":String(source.chunks),text:source.chunks+" "+(source.chunks===1?"passage":"passages")})),
        el("small",{title:source.checked_at?new Date(source.checked_at*1000).toISOString():"",text:"Last checked: "+checked}));
      if(source.last_check){const check=source.last_check;const stateLabel={updated:"Changes indexed",unchanged:"No document changes",failed:"Check failed"}[check.state];if(stateLabel)line.append(el("p",{text:stateLabel}));if(check.documents_scanned!==undefined)line.append(el("p",{text:check.documents_scanned+" documents scanned · "+check.added+" added · "+check.changed+" changed · "+check.removed+" removed"}),el("p",{text:"Passages: "+check.passages_before+" before, "+check.passages_after+" after"+(check.passages_added!==undefined?" · "+check.passages_added+" added · "+check.passages_removed+" removed":"")}))}line.append(el("p",{class:"freshness-state"},el("span",{class:"index-status-icon","aria-hidden":"true",text:source.error?"!":source.checked_at?"✓":"?"}),el("span",{text:source.error?"Needs attention":source.checked_at?"Index checked. Files may change before the next check.":"Not checked"})));
      if(source.error)line.append(el("p",{class:"bad",text:source.error}));
      else line.append(el("details",{open:expanded.has(source.label)?"":undefined},el("summary",{text:"Index details"}),el("small",{text:"Version "+source.revision.slice(0,12)+" · Checks on questions, at most every "+source.refresh_interval+" seconds"})));
      const previous=counts.get(source.label);if(previous)line.querySelectorAll(".index-count").forEach((n,i)=>{if(n.dataset.count!==previous[i])n.classList.add("index-count-changed")});box.append(line);
    }
    window.scrollTo({top:scrollBeforeResult,behavior:"instant"});
  } catch (error) {loading?.remove();box.prepend(el("p",{class:"bad",role:"alert",text:"Check failed: "+error.message+". Last known index details are kept below. Check the document folder and try again."}));}finally{box.setAttribute("aria-busy","false")}
}
$("#checkDocs").addEventListener("click", async function () {
  if (!canEdit||this.disabled) return; this.disabled = true;const label=this.textContent;this.textContent="Checking documents...";
  try { await docsFreshness(true); } finally { this.disabled = !canEdit;this.textContent=label; }
});

function budgetVisuals(){
 for(const id of ["budgetQuestions","budgetUser","budgetCalls","budgetSpend"]){
  const input=document.getElementById(id);if(!input)continue;const label=input.closest("label");
  let v=label.querySelector(".budget-viz");if(!v){v=el("small",{class:"budget-viz"});label.append(v)}
  if(input.getAttribute("aria-invalid")==="true"&&input.checkValidity()&&(id==="budgetSpend"||input.value.trim())){input.setAttribute("aria-invalid","false");const error=document.getElementById(id+"Error");if(error)error.hidden=true}
  v.textContent=id==="budgetSpend"?(input.value===""?"No local dollar cap":"Non-Demo model calls blocked"):(+input.value===0?"No daily limit":input.value+" per day");
 }
}
for(const id of ["budgetQuestions","budgetUser","budgetCalls","budgetSpend"]){const input=document.getElementById(id);if(!input)continue;const error=el("small",{id:id+"Error",class:"budget-field-error",hidden:"",text:id==="budgetSpend"?"Use a dollar amount from 0 to 1,000,000, with at most two decimal places. Blank means no local dollar cap.":"Use a whole number from 0 to 10,000,000. 0 means no daily limit."});input.after(error);input.setAttribute("aria-describedby",[input.getAttribute("aria-describedby"),error.id].filter(Boolean).join(" "));input.addEventListener("input",budgetVisuals)}
async function loadBudget(preserveEdits=false) {
  const before=["budgetQuestions","budgetUser","budgetCalls","budgetSpend"].map(id=>$("#"+id).value);const data = await api("/api/budget"), limits = data.limits;preserveEdits=preserveEdits||["budgetQuestions","budgetUser","budgetCalls","budgetSpend"].some((id,i)=>$("#"+id).value!==before[i]);
  if(!preserveEdits)$("#budgetQuestions").value = limits.daily_questions;
  if(!preserveEdits)$("#budgetUser").value = limits.user_daily_questions;
  if(!preserveEdits)$("#budgetCalls").value = limits.daily_model_calls;
  if(!preserveEdits)$("#budgetSpend").value = limits.spend_cap_usd === null ? "" : limits.spend_cap_usd; budgetVisuals();
  const q=data.used.question||0,m=data.used.model||0;
  $("#budgetStatus").replaceChildren(el("div",{class:"status-card"},el("b",{text:"Today's usage"}),
    el("div",{class:"status-stats"},el("span",{text:q+" "+(q===1?"question asked":"questions asked")}),el("span",{text:m+" "+(m===1?"model call attempted":"model calls attempted")})),
    el("small",{text:"A question counts once when it is accepted, whatever the answer does. A model call counts once each time the app asks the model, for every stage that calls it (rewrite, answer, checks, related questions); a call that fails still counts. These counts are local, not a provider invoice."}),
    el("small",{text:"Usage day: "+data.day+" · Resets at midnight UTC"}),el("details",{},el("summary",{text:"How dollar limits work"}),el("p",{text:data.spend_note}))));return preserveEdits;
}
// A saved message must not sit over a field the reader has since changed: an
// edit after a save replaces it with "Unsaved changes." until the next save.
let budgetSavedValues=null;
const budgetFieldIds=["budgetQuestions","budgetUser","budgetCalls","budgetSpend"];
function budgetDirty(){return budgetSavedValues!==null&&budgetFieldIds.some((id,i)=>$("#"+id).value!==budgetSavedValues[i])}
function markBudgetDirty(){
  const status=$("#budgetStatus");if(!status)return;
  status.querySelectorAll('p[role="status"]').forEach((p)=>p.remove());
  if(budgetDirty()&&!status.querySelector(".budget-unsaved"))status.prepend(el("p",{class:"budget-unsaved",role:"status",text:"Unsaved changes."}));
}
budgetFieldIds.forEach((id)=>{const n=$("#"+id);if(n){n.addEventListener("input",markBudgetDirty);n.addEventListener("change",markBudgetDirty)}});
$("#saveBudget").addEventListener("click", async function () {
  if (!canEdit||this.disabled) return;
  for(const id of ["budgetQuestions","budgetUser","budgetCalls","budgetSpend"]){const n=$("#"+id);if((id!=="budgetSpend"&&!n.value.trim())||!n.checkValidity()){n.setAttribute("aria-invalid","true");document.getElementById(id+"Error").hidden=false;$("#budgetStatus").textContent="Use a non-negative value within the shown limit; daily limits must be whole numbers.";n.reportValidity();return}n.setAttribute("aria-invalid","false");document.getElementById(id+"Error").hidden=true}
  this.disabled = true;const label=this._savedLabel||this.textContent;let didSave=false;clearTimeout(this._savedTimer);this.classList.remove("save-confirmed");this.textContent="Saving...";
  try {
    const submitted=["budgetQuestions","budgetUser","budgetCalls","budgetSpend"].map(id=>$("#"+id).value);await api("/api/budget", { budget: { daily_questions: Number($("#budgetQuestions").value),
      user_daily_questions: Number($("#budgetUser").value), daily_model_calls: Number($("#budgetCalls").value),
      spend_cap_usd: $("#budgetSpend").value === "" ? null : Number($("#budgetSpend").value) } });
    const edited=["budgetQuestions","budgetUser","budgetCalls","budgetSpend"].some((id,i)=>$("#"+id).value!==submitted[i]);const kept=await loadBudget(edited);budgetSavedValues=submitted.slice();document.dispatchEvent(new CustomEvent("cc-budget-saved",{detail:{kept}}));$("#budgetStatus").prepend(el("p",{role:"status",text:kept?"Previous budget edits saved. Newer edits are still unsaved.":"Budget saved."}));
    didSave=true;
  } catch (error) { $("#budgetStatus").textContent = error.message; }
  finally { this.disabled = !canEdit;this.textContent=label;if(didSave)window.CCSavedFeedback(this,label); }
});

let helpQueued=false;new MutationObserver(()=>{if(helpQueued)return;helpQueued=true;queueMicrotask(()=>{helpQueued=false;compactHelp()})}).observe(document.getElementById("look"),{childList:true,subtree:true});
$("#configGuide").addEventListener("click", () => CCTour.config(true));

async function drawOllamaSetup(host) {
  const requestSequence=host._setupRequest=(host._setupRequest||0)+1;
  host.dataset.poll='';
  host.replaceChildren(el('div',{class:'h',text:'Checking local Ollama...'}));
  try {
    const st=await api('/api/ollama/setup');
    if(!host.isConnected||host._setupRequest!==requestSequence)return;
    const titles={running:'Ollama is running',stopped:'Ollama is installed but stopped',not_detected:'Ollama not detected'};
    host.replaceChildren(el('h3',{text:'Set up Ollama'}),el('div',{class:'setup-status'},el('b',{text:titles[st.state]}),el('p',{class:'h',text:'On the computer running Chatify, not this phone.'})));
    const recheck=el('button',{type:'button',class:'mini',text:'Recheck',onclick:()=>drawOllamaSetup(host)});
    host.append(el('div',{class:'setup-row'},el('span',{text:'Computer'}),el('b',{text:st.system+' · '+st.arch})),el('div',{class:'setup-row'},el('span',{text:'Installer'}),el('b',{text:'Official Ollama'})));
    if(st.state==='running'){host.append(el('p',{text:'Choose a model separately below.'}),recheck);return;}
    const detail=el('details',{class:'setup-details'},el('summary',{text:'Installation details'}),el('p',{class:'h',text:st.disk_free_gb+' GB free disk. A connection error alone does not mean Ollama is missing. If installed elsewhere, start it and recheck.'}),el('p',{class:'h',text:'Review before installing. OS prompts stay on your computer. Models download separately.'}));
    if(!st.supported){host.append(el('a',{href:'https://ollama.com',target:'_blank',rel:'noopener',text:'Official Ollama site'}),recheck);return;}
    const action=st.state==='stopped'?'start':'install';
    host.append(el('button',{type:'button',class:'mini',text:action==='start'?'Review start':'Review installation',onclick:async()=>{
      try {
        const plan=await api('/api/ollama/setup/prepare',{action});
        if(!host.isConnected||host._setupRequest!==requestSequence)return;
        host.replaceChildren(el('h3',{text:action==='start'?'Start local Ollama':'Install Ollama?'}),el('p',{class:'h',text:'On this '+plan.system+' computer. '+plan.disk_free_gb+' GB free.'}));const more=el('details',{class:'setup-details'},el('summary',{text:'What changes'}),el('p',{class:'h',text:plan.changes}),el('p',{class:'h',text:plan.instructions}));host.append(more);
        if(action==='install')host.append(el('a',{href:plan.source,target:'_blank',rel:'noopener',text:'Official installer source'}),el('p',{class:'h',text:'No model download included. Installer size unknown; limit 2 GB.'}));
        const consent=el('input',{type:'checkbox'}),label=el('label',{class:'setup-consent'},consent,' I approve '+(action==='install'?'installing Ollama':'starting Ollama')+' on this computer.');
        const go=el('button',{type:'button',class:'mini',text:action==='install'?'Install Ollama':'Start Ollama',disabled:''});consent.onchange=()=>go.disabled=!consent.checked;
        go.onclick=async()=>{go.disabled=true;try{const {id}=await api('/api/ollama/setup/execute',{ticket:plan.ticket,confirmed:consent.checked});await pollOllamaSetup(host,id);}catch(e){host.append(el('p',{class:'testres bad',text:e.message}));}};
        host.append(label,go,el('button',{type:'button',class:'mini',text:'Not now',onclick:()=>drawOllamaSetup(host)}));
      }catch(e){if(host.isConnected&&host._setupRequest===requestSequence)host.append(el('p',{class:'testres bad',text:e.message}));}
    }}),recheck,detail);
  }catch(e){if(host.isConnected&&host._setupRequest===requestSequence)host.replaceChildren(el('p',{class:'h',text:e.message}));}
}
async function pollOllamaSetup(host,id){
  host.dataset.poll=id;
  const heading=el('h3',{text:'Ollama setup'}),message=el('p',{role:'status','aria-live':'polite','aria-atomic':'true'}),amount=el('p',{class:'h',hidden:''}),details=el('div'),cancelError=el('p',{class:'testres bad',role:'status','aria-live':'polite',hidden:''});
  const recheck=el('button',{type:'button',class:'mini',text:'Recheck local service',onclick:()=>drawOllamaSetup(host)}),retry=el('button',{type:'button',class:'mini',text:'Retry after fresh review',hidden:'',onclick:()=>drawOllamaSetup(host)}),cancel=el('button',{type:'button',class:'mini',text:'Cancel setup work',onclick:async()=>{if(cancel.disabled)return;const hadFocus=document.activeElement===cancel;cancel.disabled=true;cancelError.hidden=true;try{await api('/api/ollama/setup/cancel',{id})}catch(e){if(host.dataset.poll===id){cancelError.textContent=e.message;cancelError.hidden=false;cancel.disabled=false;if(hadFocus&&document.activeElement===document.body)cancel.focus()}}}});
  let resumeStatus=null,retryHadFocus=false;const statusRetry=el('button',{type:'button',class:'mini',text:'Retry setup status',hidden:'',onclick:()=>{if(resumeStatus){retryHadFocus=document.activeElement===statusRetry;statusRetry.disabled=true;resumeStatus();resumeStatus=null}}});
  host.replaceChildren(heading,message,amount,details,recheck,retry,cancel,cancelError,statusRetry);
  for(let i=0;i<310 && host.isConnected && host.dataset.poll===id;i++){
    let st;try{st=await api('/api/ollama/setup/status?id='+encodeURIComponent(id));}catch(e){if(!host.isConnected||host.dataset.poll!==id)return;message.textContent=e.message+' Setup status is unknown. Retry checks this same job; it does not start setup again.';statusRetry.hidden=false;statusRetry.disabled=false;await new Promise(resolve=>resumeStatus=resolve);continue;}
    if(!host.isConnected||host.dataset.poll!==id)return;
    const focusStatusRetry=document.activeElement===statusRetry||retryHadFocus&&document.activeElement===document.body;retryHadFocus=false;statusRetry.hidden=true;
    heading.textContent=st.state==='ready'?'Ollama is ready':'Ollama setup';message.textContent=st.message;
    amount.hidden=!st.downloaded_bytes;if(st.downloaded_bytes)amount.textContent=(st.downloaded_bytes/1048576).toFixed(1)+' MB downloaded'+(st.total_bytes?' of '+(st.total_bytes/1048576).toFixed(1)+' MB':' · total size unknown');
    if(st.sha256&&!details.querySelector('details'))details.append(el('details',{},el('summary',{text:'Downloaded installer fingerprint'}),el('small',{text:st.sha256})));
    if(st.page&&!details.querySelector('a'))details.append(el('a',{href:st.page,target:'_blank',rel:'noopener',text:'Official installation instructions'}));
    if(['ready','failed','needs_manual','cancelled'].includes(st.state)){const focusCancel=document.activeElement===cancel;cancel.hidden=true;retry.hidden=st.state==='ready';if(focusCancel||focusStatusRetry)recheck.focus();return;}
    if(focusStatusRetry)recheck.focus();
    await new Promise(r=>setTimeout(r,2000));
  }
}

init().then(() => { try { const ki = keyInfo[cur.provider] || {}; if (ki.source === "env") { const tr = $("#testres"); if (tr && !tr.textContent) { tr.dataset.assumed = "1"; tr.className = "testres"; tr.title = "Checked locally only: the host has a configured key. Use Test connection to verify it with the provider."; tr.textContent="Key present. Provider connection not tested."; pvFollow(); } } } catch (e) {} if (canEdit) { docsFreshness(false); loadBudget().catch((e) => { $("#budgetStatus").textContent = e.message; }); } updateVis(); setTimeout(updateVis, 500); }).catch((e) => {
  say(e.message, true);
  const error=el("section",{id:"settingsBootError",class:"settings-boot-error",role:"alert"},
    el("b",{text:"Configuration could not load"}),
    el("p",{text:e.message+". No changes were made. Reload to try again."}),
    el("button",{type:"button",class:"go",text:"Reload configuration",onclick:()=>location.reload()}));
  $("#lead").after(error);
}).finally(() => { window.CCSettingsBootReady=true; document.dispatchEvent(new CustomEvent("cc-settings-boot-ready")); });
window.CCSettingsSimple={state:()=>({...read(),ready:settingsReady,canEdit,savedAnswer,names:NAMES,key:keyInfo[cur.provider],savedModel:{model:savedAnswer?.model,provider:savedAnswer?.provider,key:keyInfo[savedAnswer?.provider]}}),select:provider=>{if(canEdit){switchProvider(provider);draw();pvFollow();}},discard:()=>{
  if(!canEdit||!savedAnswer||$('#apply').dataset.saving==='true')return false;
  cur={...cur,...savedAnswer};
  recommendationPrior=null;
  $('#recommendationUndo')?.remove();
  draw();
  loadModels();
  pvFollow();
  return true;
}};

})();


(function () { const upd = () => document.querySelectorAll("input[type=range]").forEach((r) => { const mn = +r.min || 0, mx = +r.max || 100; r.style.setProperty("--p", ((+r.value - mn) / (mx - mn) * 100) + "%"); }); document.addEventListener("input", upd); setInterval(upd, 400); upd(); })();

(function () {
  const mk = () => {
    const f = document.getElementById("f-font"), h = document.getElementById("f-heading_font");
    if (f && !document.getElementById("typeprev")) { const host = f.closest(".field") || f.parentElement; const d = document.createElement("div"); d.id = "typeprev"; d.className = "typeprev"; d.innerHTML = '<span class="tp-h">Heading sample</span><span class="tp-b">The quick brown fox jumps over the lazy dog.</span>'; host.parentElement.insertBefore(d, host.nextSibling); }
    const tp = document.getElementById("typeprev"); if (tp) { const sf = (sel) => { const key = sel && sel.value; const fonts = document.getElementById("pv")?.contentWindow?.CCTheme?.fonts; const custom = document.getElementById("f-custom_font")?.value.trim(); if (key === "custom" && custom) return JSON.stringify(custom) + ", system-ui, sans-serif"; return fonts?.[key]?.[0] || "system-ui, sans-serif"; }; const bf = sf(f), hf = sf(h); tp.querySelector(".tp-b").style.fontFamily = bf; tp.querySelector(".tp-h").style.fontFamily = hf || bf; }
    const sb = document.getElementById("f-sidebar"), cw = document.getElementById("f-chat_width");
    if (sb && !document.getElementById("layprev")) { const host = sb.closest(".field") || sb.parentElement; const d = document.createElement("div"); d.id = "layprev"; d.className = "layprev"; d.innerHTML = '<i class="lp-s"></i><i class="lp-c"></i>'; host.parentElement.insertBefore(d, host); }
    const lp = document.getElementById("layprev"); if (lp && sb) { lp.dataset.side = sb.value; lp.dataset.w = cw ? cw.value : ""; }
  };
  setInterval(mk, 500);
})();

document.addEventListener("click", (e) => { if (e.target && e.target.id === "resetLink") { const r = document.getElementById("resetAll"); if (r) r.click(); } });


// Keep the settings preview in place while properties update.
(function(){var m=document.querySelector('.menu');if(m){var on=function(){m.classList.toggle('end',m.scrollLeft+m.clientWidth>=m.scrollWidth-4)};m.addEventListener('scroll',on,{passive:true});on()}

})();

// Focused controls must not disappear under the sticky category bar.
document.addEventListener("focusin", e => {
  const control = e.target;
  if (!document.body.classList.contains("settings-tabs") || !(control instanceof HTMLElement) || !control.closest("#col") || !control.matches("input,textarea,button,select,summary,a")) return;
  requestAnimationFrame(() => {
    const bar = document.getElementById("settingsNavTop");
    if (!bar || control !== document.activeElement) return;
    const top = Math.max(0, bar.getBoundingClientRect().bottom) + 12, box = control.getBoundingClientRect();
    if (box.top < top || box.bottom > innerHeight - 16) control.scrollIntoView({block:"center",behavior:"instant"});
  });
});

// Native Tab can restore a CodeMirror selection below its nested scroll viewport.
// Keep that caret visible at browser zoom without moving unrelated controls.
(function(){
  let pending=false;
  function keepCaret(){
    const n=document.activeElement;
    if(!(n instanceof HTMLElement)||!n.matches('#col .cm-content'))return;
    const scroller=n.closest('.cm-scroller'),selection=getSelection();
    if(!scroller||!selection.rangeCount||!n.contains(selection.anchorNode))return;
    const caret=selection.getRangeAt(0).getClientRects()[0];if(!caret)return;
    const box=scroller.getBoundingClientRect(),nav=document.getElementById('settingsNavTop');
    const top=Math.max(0,box.top,nav?.getBoundingClientRect().bottom||0)+2;
    const bottom=Math.min(innerHeight,box.bottom)-2;
    if(caret.bottom>bottom)scroller.scrollTop+=caret.bottom-bottom;
    else if(caret.top<top)scroller.scrollTop-=top-caret.top;
    const fresh=selection.getRangeAt(0).getClientRects()[0];
    if(fresh&&fresh.bottom>innerHeight-2)window.scrollBy({top:fresh.bottom-innerHeight+2,behavior:'instant'});
    else if(fresh&&fresh.top<Math.max(0,nav?.getBoundingClientRect().bottom||0)+2)
      window.scrollBy({top:fresh.top-Math.max(0,nav?.getBoundingClientRect().bottom||0)-2,behavior:'instant'});
  }
  function queue(){
    // Correct the current selection before the next Tab can leave this editor.
    // Two animation frames alone can run after that Tab on a busy renderer.
    keepCaret();
    if(pending)return;
    pending=true;
    requestAnimationFrame(()=>requestAnimationFrame(()=>{pending=false;keepCaret()}));
  }
  // CodeMirror can resize its nested viewport after focus/selection settles.
  // Observe that viewport too, so delayed measurement cannot hide the caret.
  const caretResize=new ResizeObserver(()=>keepCaret());
  document.addEventListener('focusin',e=>{
    caretResize.disconnect();
    if(e.target.matches?.('#col .cm-content')){
      const scroller=e.target.closest('.cm-scroller');
      if(scroller)caretResize.observe(scroller);
      queue();
    }
  });
  document.addEventListener('selectionchange',()=>{if(document.activeElement?.matches?.('#col .cm-content'))queue()});
  // Native editor key handling can restore the caret after selectionchange.
  // Recheck after that key finishes, without intercepting Tab or changing text.
  for(const type of ['input','keyup'])document.addEventListener(type,e=>{
    if(e.target.matches?.('#col .cm-content'))queue();
  });
})();
