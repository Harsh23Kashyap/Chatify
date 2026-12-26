(() => {
"use strict";
const $ = (s, r = document) => r.querySelector(s);
const token = localStorage.getItem("cc_token") || "";
async function api(path, body) {
  const h = { "Content-Type": "application/json" }; if (token) h.Authorization = "Bearer " + token;
  const r = await fetch(path, body === undefined ? { headers: h } : { method: "POST", headers: h, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || "Request failed"); return d;
}
const el = (t, p = {}, ...k) => { const e = document.createElement(t); for (const [a, v] of Object.entries(p)) { if (v == null) continue; if (a === "class") e.className = v; else if (a === "text") e.textContent = v; else if (a.startsWith("on")) e.addEventListener(a.slice(2), v); else e.setAttribute(a, v); } e.append(...k.filter((x) => x != null)); return e; };
const link = (href, text) => el("a", { href, target: "_blank", rel: "noopener noreferrer", text });

/* Key guides. Every link and claim below was read from the provider's own pages on 5 Oct 2026. Steps are only written where the official page confirms them. */
const STEPS = ["Sign in on the key page.", "Create a key.", "Copy it and paste it here."];
const MODEL_GUIDES = {
  openai: { name: "OpenAI", url: "https://platform.openai.com/api-keys", help: "https://help.openai.com/en/articles/4936850", note: "Billed separately from ChatGPT.", steps: STEPS },
  claude: { name: "Claude", url: "https://console.anthropic.com/settings/keys", help: "https://platform.claude.com/docs/en/get-api-key", note: "Settings, then API keys.", steps: STEPS },
  gemini: { name: "Gemini", url: "https://aistudio.google.com/app/apikey", help: "https://ai.google.dev/gemini-api/docs/api-key", note: "Has a free usage tier.", steps: STEPS },
  groq: { name: "Groq", url: "https://console.groq.com/keys", help: "https://console.groq.com/docs/quickstart", note: "", steps: STEPS },
  mistral: { name: "Mistral", url: "https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key", help: "https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key", note: "Free mode needs no card.", steps: ["Follow Mistral's guide.", "Copy the key.", "Paste it here."] },
  minimax: { name: "MiniMax", url: "https://platform.minimax.io/docs/guides/quickstart-preparation", help: "https://platform.minimax.io/docs/guides/quickstart-preparation", note: "", steps: ["Register or sign in.", "Create a key.", "Copy it and paste it here."] },
  mimo: { name: "Xiaomi MiMo", url: "https://platform.xiaomimimo.com/console/api-keys", help: "https://mimo.mi.com/docs/en-US/quick-start/faq/api-integration", note: "", steps: ["Sign in to the console.", "Apply for a key.", "Copy it and paste it here."] },
  deepseek: { name: "DeepSeek", url: "https://api-docs.deepseek.com/", help: "https://api-docs.deepseek.com/", note: "Follow DeepSeek's docs to create a key.", steps: null },
  openrouter: { name: "OpenRouter", url: "https://openrouter.ai/collections/free-models", help: "https://openrouter.ai/collections/free-models", note: "Follow OpenRouter's site to create a key.", steps: null }
};
const NAME2ID = { OpenAI: "openai", Claude: "claude", Gemini: "gemini", Groq: "groq", Mistral: "mistral", MiniMax: "minimax", "Xiaomi MiMo": "mimo", DeepSeek: "deepseek", OpenRouter: "openrouter" };
const SEARCH = [
  { id: "brave", name: "Brave Search", pro: "Web results with source snippets.", free: "Requires an API key and an activated plan. Check current pricing before use.", url: "https://api-dashboard.search.brave.com/", docs: "https://api-dashboard.search.brave.com/documentation/services/web-search" },
  { id: "tavily", name: "Tavily", pro: "Short, clean snippets.", free: "Free: 1,000 credits a month.", url: "https://app.tavily.com/", docs: "https://docs.tavily.com/documentation/quickstart" },
  { id: "exa", name: "Exa", pro: "Finds pages by meaning.", free: "Free: $20 on signup, $10 a month.", url: "https://dashboard.exa.ai/api-keys", docs: "https://exa.ai/docs/reference/pricing" },
  { id: "firecrawl", name: "Firecrawl", pro: "Also reads whole pages.", free: "Free: 500 searches, no card.", url: "https://www.firecrawl.dev/app", docs: "https://docs.firecrawl.dev/billing" },
  { id: "parallel", name: "Parallel", pro: "Focused excerpts.", free: "Paid by use, about $5 per 1,000 searches. Free tier not confirmed.", url: "https://platform.parallel.ai/", docs: "https://docs.parallel.ai/getting-started/pricing" }
];

function whySvg() {
  const w = document.createElementNS("http://www.w3.org/2000/svg", "svg"); w.setAttribute("viewBox", "0 0 320 96"); w.setAttribute("class", "gsvg"); w.setAttribute("role", "img"); w.setAttribute("aria-label", "Your files and the live web both feed the answer");
  w.innerHTML = '<g fill="none" stroke="#66786f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="30" width="56" height="36" rx="18"/><path d="M62 42l30-18m-6-1l6-1 1 6"/><path d="M62 54l30 18m-6 1l6 1 1-6"/><rect x="96" y="8" width="84" height="30" rx="8"/><rect x="96" y="58" width="84" height="30" rx="8"/><path d="M180 23l34 20m-6-1l6 1-1 6"/><path d="M180 73l34-20m-6 1l6-1-1-6"/><rect x="216" y="28" width="98" height="40" rx="10"/><path d="M228 44h74m-74 10h50"/></g><g fill="#66786f" font-size="11.5" font-family="DM Sans,sans-serif"><text x="14" y="52">Ask</text><text x="106" y="27">Your files</text><text x="106" y="77">Live web</text><text x="226" y="21">Answer + sources</text></g>';
  return w;
}
function svgSteps() {
  const s = 'http://www.w3.org/2000/svg';
  const w = document.createElementNS(s, "svg"); w.setAttribute("viewBox", "0 0 300 60"); w.setAttribute("class", "gsvg"); w.setAttribute("role", "img"); w.setAttribute("aria-label", "Open the site, create a key, paste it here");
  w.innerHTML = '<g fill="none" stroke="#66786f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="12" width="52" height="36" rx="6"/><path d="M8 22h52"/><circle cx="14" cy="17" r="1.2"/><path d="M70 30h18m-5-5 5 5-5 5"/><circle cx="118" cy="26" r="9"/><path d="M127 30h24m-6 0v8m-7-8v6"/><path d="M168 30h18m-5-5 5 5-5 5"/><rect x="198" y="16" width="92" height="28" rx="14"/><path d="M212 30h4m6 0h4m6 0h4m6 0h4"/></g><g fill="#66786f" font-size="10.5" font-family="DM Sans,sans-serif"><text x="10" y="58">Open</text><text x="100" y="58">Create key</text><text x="224" y="58">Paste</text></g>';
  return w;
}
function stepsBlock(g) {
  const box = el("div", { class: "gbody" });
  box.append(svgSteps());
  if (g.note) box.append(el("p", { class: "h", text: g.note }));
  if (g.steps) box.append(el("ol", { class: "gsteps" }, ...g.steps.map((t) => el("li", { text: t }))));
  box.append(el("div", { class: "keyrow" }, link(g.url, "Open the key page"), g.help && g.help !== g.url ? link(g.help, "Official guide") : null));
  return box;
}

/* ---- Model tab: guide in the right panel ---- */
function modelGuide() {
  const box = el("div", { class: "gcard", id: "guidebox", hidden: "" });
  $("#pvbox").append(box);
  const draw = () => {
    const b = $("#seg button[aria-checked=true]"); const name = b ? b.textContent.trim() : ""; const id = NAME2ID[name]; const g = MODEL_GUIDES[id];
    const on = !$("#pvmodel").hidden && !!g; box.hidden = !on; if (!on) return;
    box.replaceChildren(el("b", { text: "How to get your " + g.name + " key" }), stepsBlock(g));
  };
  new MutationObserver(draw).observe($("#seg"), { subtree: true, attributes: true, attributeFilter: ["aria-checked"], childList: true });
  new MutationObserver(draw).observe($("#pvmodel"), { attributes: true, attributeFilter: ["hidden"] });
  draw();
}

/* ---- Prompts and Code tabs: replace the chat preview ---- */
function ctxBox() {
  const aside = el("aside", { class: "preview ctx", id: "ctxbox", hidden: "", "aria-label": "Helper panel" });
  $("#pvbox").after(aside); return aside;
}
const diffLines = (a, b) => { const A = a.split("\n"), B = b.split("\n"), sa = new Set(A), sb = new Set(B); return [...A.filter((x) => !sb.has(x)).map((x) => ["-", x]), ...B.filter((x) => !sa.has(x)).map((x) => ["+", x])]; };

function promptsPanel(host) {
  host.replaceChildren(el("div", { class: "pvhead" }, el("b", { text: "Try a prompt" })), el("p", { class: "h", text: "Run a step on a sample. Nothing is saved." }));
  const sel = el("select", { "aria-label": "Step to try" });
  const keys = [["answer", "Answer"], ["queries", "Search queries"], ["standalone", "Standalone question"], ["relevance", "Relevance filter"], ["faithfulness", "Support check"], ["followups", "Follow-ups"], ["question_check", "Question check"], ["summary", "Summary"]];
  keys.forEach(([k, t]) => sel.append(el("option", { value: k, text: t })));
  const q = el("input", { placeholder: "Sample question", "aria-label": "Sample question", value: "What are the main points in this document?" });
  const ps = el("textarea", { rows: "4", placeholder: "Sample passages (optional), one per line", "aria-label": "Sample passages" });
  const out = el("div", { class: "review", role: "status", "aria-live": "polite" });
  const stat = el("small", { class: "h" }); const diff = el("div", { class: "diff" });
  const area = () => $("#st-" + sel.value + " textarea");
  const info = () => { const a = area(); if (!a) return; const t = a.value; stat.textContent = t.length + " characters, about " + Math.ceil(t.length / 4) + " tokens"; const d = $("#st-" + sel.value + " textarea").dataset.def; };
  const defOf = async () => { const d = await api("/api/prompts"); return (d.stages.find((s) => s.key === sel.value) || {}).default || ""; };
  const show = async () => { info(); try { const def = await defOf(); const a = area(); const lines = a ? diffLines(def, a.value) : []; diff.replaceChildren(el("b", { text: "Change from the default" }), ...(lines.length ? lines.slice(0, 40).map(([m, x]) => el("div", { class: "dl " + (m === "+" ? "add" : "del"), text: m + " " + x })) : [el("div", { class: "h", text: "Same as the default." })])); } catch (e) { } };
  sel.addEventListener("change", show);
  document.addEventListener("input", (e) => { if (e.target.closest && e.target.closest(".stage")) show(); });
  const run = el("button", { type: "button", class: "go blue", text: "Run on sample", onclick: async () => { run.disabled = true;host.classList.add("ai-working");out.className = "review"; out.textContent = "Running..."; try { const r = await api("/api/prompts/test", { key: sel.value, text: area().value, question: q.value, passages: ps.value }); out.className = "review " + (r.ok ? "ok" : "bad"); out.textContent = r.ok ? r.output : r.error; } catch (e) { out.className = "review bad"; out.textContent = e.message; } run.disabled = false;host.classList.remove("ai-working"); } });
  host.append(sel, q, ps, run, out, stat, diff);
  const order = ["question_check", "standalone", "queries", "relevance", "answer", "faithfulness", "followups"]; show();
}

let keyStatus = {};
async function codePanel(host) {
  let state;
  try {state=await api("/api/websearch/status")}catch(e){host.textContent=e.message;return}
  const savedState=await api("/api/configuration-state");const liveState=await api("/api/workspace/status").catch(()=>null);const liveChecked={};for(const r of (liveState&&liveState.last_live&&liveState.last_live.results)||[])if(r&&r.item)liveChecked[r.item]=r;const liveAt=liveState&&liveState.last_live&&liveState.last_live.at||0;const liveDay=liveAt?new Date(liveAt*1000).toLocaleDateString(undefined,{day:"numeric",month:"short"}):"";const liveLine=r=>r.ok?(r.count===undefined?"Live check "+liveDay+": request completed.":"Live check "+liveDay+": "+(r.count?(r.count===1?"1 passage":r.count+" passages")+" returned.":"no passages returned.")):"Live check "+liveDay+": needs attention.";const savedWeb=(savedState.config?.sources||[]).filter(s=>s.type==="web_search");
  const selected=new Set(savedState.restart_required?savedWeb.flatMap(s=>s.providers||[s.provider]).filter(Boolean):state.source.providers||[]), libraries=new Set(state.catalog||[]);
  keyStatus=Object.fromEntries(state.providers.map(p=>[p.id,p.has_key]));
  let webOn=savedState.restart_required?savedWeb.length>0:!!state.source.on;
  const notice=el("p",{class:"h",role:"status"});
  const persistWeb=()=>api("/api/websearch/source",{on:webOn,providers:[...selected]});
  const persistLibraries=()=>api("/api/catalog",{types:[...libraries]});
  function guardToggle(input){input.addEventListener("click",e=>{if(input.getAttribute("aria-busy")==="true")e.preventDefault()})}
  function lockToggle(input){input.dataset.pendingChecked=String(input.checked);input.setAttribute("aria-busy","true");input.setAttribute("aria-disabled","true")}
  function unlockToggle(input){input.removeAttribute("aria-busy");input.removeAttribute("aria-disabled");delete input.dataset.pendingChecked}
  function togglePending(input){if(input.getAttribute("aria-busy")!=="true")return false;input.checked=input.dataset.pendingChecked==="true";return true}

  host.replaceChildren(el("div",{class:"head"},el("div",{},el("b",{text:"Sources and search keys"}),el("small",{text:"Your documents work without extra keys."}))),
    el("p",{class:"h",text:"Turn a service on, then add its key here. Missing keys pause that service, not your other sources. Keys are saved privately on this server."}));
  const webToggle=el("input",{type:"checkbox","aria-label":"Add live web results"});webToggle.checked=webOn;guardToggle(webToggle);
  webToggle.addEventListener("change",async()=>{if(togglePending(webToggle))return;const before=webOn;webOn=webToggle.checked;if(!selected.size){notice.textContent="Choose a service below first.";webOn=false;webToggle.checked=false;return}lockToggle(webToggle);try{await persistWeb();
    // Turning the setting on does not turn a service on: without a key the service stays
    // paused, so the saved notice has to name that prerequisite (19 Dec review, Birdwatching).
    const keyless=[...selected].filter(id=>!keyStatus[id]);
    notice.textContent=webOn&&keyless.length
      ? "Live web setting saved. "+(keyless.length===1?"The selected service has":"The selected services have")+" no API key yet, so "+(keyless.length===1?"it stays":"they stay")+" paused and answers will not use "+(keyless.length===1?"it":"them")+" until you save the key."
      : "Live web setting saved. Service connections have not been tested.";}catch(e){webOn=before;webToggle.checked=before;notice.textContent=e.message}finally{unlockToggle(webToggle)}});
  host.append(el("label",{class:"check sw"},webToggle," Add live web results to answers"),notice,el("h3",{text:"Web search"}));
  function service(id,name,library,keyfree,url){
    const set=library?libraries:selected;
    let has=keyfree||(library?!!(state.catalog_keys||{})[id]:!!keyStatus[id]);
    const cb=el("input",{type:"checkbox","aria-label":"Enable "+name});cb.checked=set.has(id);guardToggle(cb);
    const badge=el("span",{class:"source-key-badge"});const status=el("small",{class:"h",role:"status"});
    const card=el("section",{class:"source-key-card","data-source-provider":id});
    const input=el("input",{type:"password",autocomplete:"off",spellcheck:"false","aria-label":name+" API key",placeholder:has?"Saved key available (replace only)":"(not filled) - "+name+" API key"});
    const keyrow=el("div",{class:"keyrow source-inline-key"});const help=el("small",{class:"h"});const notes=el("details",{class:"source-key-notes"},el("summary",{text:"Key and setup notes"}),help);
    const refresh=()=>{card.dataset.state=!cb.checked?"disabled":!has?"missing":"untested";badge.textContent=keyfree?"Key-free":has?"Key saved":"Not filled (API key)";status.textContent=!cb.checked?"Off. Not enabled.":liveChecked[id]?liveLine(liveChecked[id]):has?"Enabled. Not tested.":"Selected. Paused until a key is saved.";if((keyfree||!cb.checked)&&keyrow.contains(document.activeElement))cb.focus();keyrow.hidden=keyfree||!cb.checked;notes.hidden=keyfree;input.placeholder=has?"Saved key available (replace only)":"(not filled) - "+name+" API key";help.textContent=has?"A key is saved. Leave blank to keep it, or paste a replacement.":"Not filled: no API key saved. No requests sent until enabled and saved.";remove.hidden=!has||keyfree;};
    const endpoint=library?"/api/catalog/key":"/api/websearch/key";
    const save=el("button",{type:"button",class:"go blue",text:"Save key",onclick:async()=>{if(save.disabled)return;if(!input.value.trim()){status.textContent="Paste a key first. Existing key kept.";return}const submitted=input.value;save.disabled=remove.disabled=true;save.textContent="Saving...";status.textContent="Saving key...";try{const r=await api(endpoint,{id,key:submitted});if(input.value===submitted)input.value="";has=r.has_key;refresh();document.dispatchEvent(new CustomEvent("cc-key-saved",{detail:{kind:"source",source:id,diagnostics:r.diagnostics}}))}catch(e){status.textContent=e.message}finally{save.disabled=remove.disabled=false;save.textContent="Save key"}}});
    const test=el("button",{type:"button",class:"go ghost",text:"Test connection",onclick:async()=>{if(test.disabled)return;if(!has){status.textContent="Save the matching provider key first. No request sent.";return}if(!(await CCDialog.confirm("Run one live search through "+name+"? This may use provider credits.",{title:"Test selected connection?",okText:"Run test"})))return;test.disabled=true;status.textContent="Testing "+name+"...";try{const r=await api("/api/websearch/test",{id,query:"habitat loss research"});card.dataset.state=r.ok&&r.items?.length?"tested":"failed";status.textContent=r.ok&&r.items?.length?name+" returned "+r.items.length+" results. This connection worked for this test, not a guarantee of future answers.":r.error||"The request returned no results. Connection not verified."}catch(e){status.textContent=e.message;card.dataset.state="failed"}finally{test.disabled=false}}});
    const remove=el("button",{type:"button",class:"go ghost",text:"Remove key",onclick:async()=>{if(remove.disabled)return;remove.disabled=save.disabled=true;status.textContent="Removing key...";try{const r=await api(endpoint,{id,clear:true});has=r.has_key;refresh()}catch(e){status.textContent=e.message}finally{remove.disabled=save.disabled=false}}});
    keyrow.append(input,save,remove);if(!library)keyrow.append(test);
    cb.addEventListener("change",async()=>{if(togglePending(cb))return;const before=set.has(id);cb.checked?set.add(id):set.delete(id);refresh();lockToggle(cb);try{await(library?persistLibraries():persistWeb())}catch(e){before?set.add(id):set.delete(id);cb.checked=before;refresh();status.textContent=e.message}finally{unlockToggle(cb)}});
    card.append(el("div",{class:"source-key-top"},el("label",{class:"check sw"},cb,el("b",{text:name})),badge),status,keyrow,notes);refresh();host.append(card);
  }
  const loaded=window.CCLoadedApp || await api("/api/config");
  const overview=window.CCSourceOverview||document.querySelector('.loaded-source-overview');if(overview)host.prepend(overview);
  SEARCH.forEach(p=>service(p.id,p.name,false,false,p.url));
  host.append(el("h3",{text:"Reference libraries"}));
  [["pubmed","PubMed"],["arxiv","arXiv"],["wikipedia","Wikipedia"],["crossref","Crossref"],["openalex","OpenAlex"]].forEach(([id,name])=>service(id,name,true,id!=="openalex","https://openalex.org/settings/api"));
  host.append(el("p",{class:"h",text:"Key-free libraries work without adding a secret. OpenAlex uses its own API key; check its pricing before enabling requests."}));
}

function boot() {
  if (!$("#pvbox") || !$("#menu a")) return setTimeout(boot, 200);
  modelGuide();
  const host=el("section",{class:"tile",id:"sec-search"});
  $("#sec-model").after(host);window.CCSettingsRefreshNavigation?.();codePanel(host);

  const io=new IntersectionObserver(es=>{for(const e of es)if(e.isIntersecting){$("#pvbox").hidden=false;document.querySelectorAll("#menu a").forEach(a=>a.classList.toggle("on",a.getAttribute("href")==="#sec-search"));}},{rootMargin:"-20% 0px -70% 0px"});io.observe(host);
}
boot();
})();
