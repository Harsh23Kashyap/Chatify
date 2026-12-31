(() => {
"use strict";
const $ = (s) => document.querySelector(s);
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") e.className = v; else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null) e.append(c.nodeType ? c : document.createTextNode(c));
  return e;
};
// Display-time mirror of the server-side plain_text(): retrieved titles and
// passages can carry raw markdown ("##", "**") and arXiv LaTeX ("$z>10$",
// "MgAl$_2$O$_4$"); the sources UI shows readable text, stored evidence stays raw.
const LATEX_SYMBOLS = {
  approx: "~", simeq: "~", cong: "~", sim: "~", propto: "~",
  geq: ">=", ge: ">=", leq: "<=", le: "<=", neq: "!=", ne: "!=",
  times: "\u00d7", pm: "\u00b1", mp: "-/+",
  to: "\u2192", rightarrow: "\u2192", leftarrow: "\u2190", Rightarrow: "=>",
  odot: "\u2299", circ: "\u00b0", deg: "\u00b0", cdot: "\u00b7",
  in: "in", infty: "infinity", sqrt: "sqrt",
  alpha: "\u03b1", beta: "\u03b2", gamma: "\u03b3", delta: "\u03b4", epsilon: "\u03b5",
  zeta: "\u03b6", eta: "\u03b7", theta: "\u03b8", iota: "\u03b9", kappa: "\u03ba",
  lambda: "\u03bb", mu: "\u03bc", nu: "\u03bd", xi: "\u03be", pi: "\u03c0", rho: "\u03c1",
  sigma: "\u03c3", tau: "\u03c4", phi: "\u03c6", chi: "\u03c7", psi: "\u03c8", omega: "\u03c9",
  Delta: "\u0394", Omega: "\u03a9", Sigma: "\u03a3", Pi: "\u03a0", Gamma: "\u0393",
  Lambda: "\u039b", Theta: "\u0398", Phi: "\u03a6", Psi: "\u03a8",
};
const LATEX_NAMES = Object.keys(LATEX_SYMBOLS).sort((a, b) => b.length - a.length);
const LATEX_KNOWN = new RegExp("\\\\(" + LATEX_NAMES.join("|") + ")(?![A-Za-z])", "g");
function plainText(t) {
  t = String(t || "").split("\n").filter((line) => !/^[A-Z_]+_FACTS_JSON:/.test(line.trim())).join("\n");
  t = t.replace(/\$\$([^$]+)\$\$/g, (m, c) => " " + c.trim() + " ");
  t = t.replace(/\$([^$\n]+)\$/g, (m, c) => c);
  // Bare legacy font switches carry no content: drop them ("M_{\rm UV}" ->
  // "M_{UV}", never "Mrm UV"). Mirrors the server plain_text.
  t = t.replace(/\\(?:rm|bf|it|sf|tt|cal)(?![A-Za-z])/g, "");
  for (const name of ["mathrm", "mathbf", "mathit", "mathsf", "mathtt", "text", "textbf", "textit", "boldsymbol"])
    t = t.replace(new RegExp("\\\\" + name + "\\{([^{}]*)\\}", "g"), (m, c) => c);
  t = t.replace(LATEX_KNOWN, (m, n) => LATEX_SYMBOLS[n]);
  t = t.replace(/\\([A-Za-z]+)/g, (m, run) => {
    const k = LATEX_NAMES.find((k) => run !== k && run.startsWith(k));
    return k ? LATEX_SYMBOLS[k] + run.slice(k.length) : run;
  });
  t = t.replace(/\\[,;:!]/g, " ").replace(/\\\s+/g, " ");
  // Scripts keep an explicit marker: flattening concatenated the script into
  // the base and corrupted magnitudes (10^{9} -> "109"). 10^{9} -> 10^9,
  // MgAl$_2$O$_4$ -> MgAl_2O_4. Mirrors the server plain_text.
  t = t.replace(/_\{([^{}]*)\}/g, (m, c) => "_" + c.trim()).replace(/\^\{([^{}]*)\}/g, (m, c) => "^" + c.trim());
  t = t.replace(/_(\S)/g, (m, c) => "_" + c).replace(/\^(\S)/g, (m, c) => "^" + c);
  t = t.replace(/[{}]/g, "");
  t = t.replace(/^\s{0,3}#{1,6}\s*/gm, "");
  t = t.replace(/\*\*(.+?)\*\*/g, "$1").replace(/__(.+?)__/g, "$1").replace(/\*(.+?)\*/g, "$1");
  t = t.replace(/`+([^`]*)`+/g, "$1");
  t = t.replace(/\[([^\]]*)\]\(([^)\s]*)\)/g, (m, a, u) => (a + " (" + u + ")").trim());
  t = t.replace(/[ \t]{2,}/g, " ");
  return t.trim();
}
// Weather sources bundle current conditions and three forecast days. Their
// structured facts let the display select the period that answers the question
// instead of a later paragraph that happens to repeat the place name.
function weatherEvidenceText(raw, question) {
  const records = [];
  for (const line of String(raw || "").split("\n")) {
    const match = line.trim().match(/^WEATHERAPI_FACTS_JSON:(.+)$/);
    if (!match) continue;
    try {
      const record = JSON.parse(match[1]);
      if (record && record.meta && Array.isArray(record.fields)) records.push(record);
    } catch (_) { /* Malformed optional metadata falls back to source prose. */ }
  }
  if (!records.length) return plainText(raw);
  const q = String(question || "").toLowerCase();
  let chosen = records;
  if (/\b(now|right now|currently|current conditions|at the moment)\b/.test(q)) {
    chosen = records.filter((r) => !r.meta.forecast);
  } else if (/\btomorrow\b/.test(q)) {
    const forecast = records.filter((r) => r.meta.forecast);
    chosen = /\btoday\b/.test(q) ? forecast.slice(0, 2) : forecast.length > 1 ? [forecast[1]] : forecast;
  } else if (/\btoday\b/.test(q)) {
    const forecast = records.filter((r) => r.meta.forecast);
    chosen = forecast.length ? [forecast[0]] : records.filter((r) => !r.meta.forecast);
  }
  if (!chosen.length) chosen = records;
  const first = chosen[0].meta;
  const lines = [];
  for (const [index, record] of chosen.entries()) {
    const meta = record.meta;
    const label = meta.forecast ? "Daily forecast" : "Current conditions reported by WeatherAPI";
    lines.push((index === 0 ? first.place + " " : "") + label + ", valid " + meta.valid + " (" + meta.timezone + "): " + record.fields.map((f) => f.label + ": " + f.value + " " + f.unit).join("; ") + (index === 0 ? "; retrieved " + first.retrieved : "") + ".");
  }
  if (first.place_note) lines.push(first.place_note);
  lines.push("Weather data by WeatherAPI.com (https://www.weatherapi.com/).");
  return lines.filter(Boolean).join(" ");
}
// Display-time mirror of the server-side match-span window: the evidence
// excerpt must show the span that supports the displayed answer, not the chunk
// head (design review 2026-10-25: the sources panel showed generic intro text
// while the answer quoted the matching passage further down).
const EXCERPT_STOP = new Set(("what which when where does about this that with from your have into tell more than then them they their there were will would could should " +
  "the and for are how why who is it of to in on a an do did can i me my mine we our us").split(" "));
// B3: the card shows one complete sentence, not a character window that can stop
// mid-word. Pick the sentence that carries the most question terms, and only cut
// inside it when a single sentence is longer than the space the card allows.
function excerptSentence(text, question, max) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return "";
  const parts = clean.match(/[^.!?]+[.!?]+(?=\s|$)|[^.!?]+$/g) || [clean];
  const terms = [...new Set(((question || "").toLowerCase().match(/[a-z0-9]{3,}/g) || []).filter((w) => !EXCERPT_STOP.has(w)))];
  let best = parts[0], score = -1;
  for (const part of parts) {
    const low = part.toLowerCase();
    const hits = terms.reduce((n, w) => n + (low.includes(w) ? 1 : 0), 0);
    if (hits > score) { score = hits; best = part; }
  }
  const sentence = best.trim();
  if (sentence.length <= max) return sentence;
  const cut = sentence.slice(0, max), at = cut.lastIndexOf(" ");
  return (at > 40 ? cut.slice(0, at) : cut).replace(/[,;:]$/, "") + "\u2026";
}
function excerptWindow(text, question, size) {
  const low = text.toLowerCase();
  const terms = [...new Set(((question || "").toLowerCase().match(/[a-z0-9]{3,}/g) || [])
    .filter((w) => !/^\d+$/.test(w) && !EXCERPT_STOP.has(w)))];
  const groups = [];
  for (const w of terms) {
    const ps = [];
    for (const v of excerptVariants(w)) {
      let i = -1;
      while ((i = low.indexOf(v, i + 1)) >= 0) {
        const before = i === 0 || !/[\p{L}\p{N}]/u.test(low[i - 1]);
        const after = i + v.length >= low.length || !/[\p{L}\p{N}]/u.test(low[i + v.length]);
        if (before && after) ps.push(i);
      }
    }
    if (ps.length) groups.push(ps);
  }
  if (!groups.length || text.length <= size) return text.slice(0, size) + (text.length > size ? "\u2026" : "");
  // Rarity-weighted hits, like the server: a term repeated all over the passage
  // must not outvote the few distinctive hits that actually answer the question.
  const hits = groups.flatMap((ps) => ps.map((p) => [p, 1 / ps.length]));
  // Only hits inside the reliably visible zone vote: a match near the right
  // edge is clipped by the final word-boundary truncation, so a window that
  // barely contains it displays intro prose instead of the supporting span.
  const visible = Math.floor(size * 0.85);
  let start = 0, bestScore = -1;
  for (const [h] of hits) {
    const s = Math.max(0, h - Math.floor(size / 3));
    const c = hits.reduce((a, [x, wt]) => a + (x >= s && x <= s + visible ? wt : 0), 0);
    // Ties go to the later cluster: a head tie means the opening merely
    // mentions the terms while a later span answers the question.
    if (c > bestScore || (c === bestScore && s > start)) { bestScore = c; start = s; }
  }
  if (start > 0) { const sp = text.indexOf(" ", start); if (sp >= 0 && sp < start + 40) start = sp + 1; }
  let win = text.slice(start, start + size);
  if (win.length === size) {
    // Prefer ending at a sentence boundary: cutting mid-clause strands the
    // reader at a topical cliff, right before the span that answers the question.
    let extended = false;
    for (let i = start + size; i < Math.min(text.length, start + size + 140); i++) {
      const ch = text[i], nx = text[i + 1], nn = text[i + 2];
      if ((ch === "." || ch === "!" || ch === "?") && (i + 1 >= text.length || ((nx === " " || nx === "\n") && (i + 2 >= text.length || /[A-Z]/.test(nn))))) {
        win = text.slice(start, i + 1); extended = true; break;
      }
    }
    if (!extended) win = win.replace(/\s+\S*$/, "");
  }
  return (start > 0 ? "\u2026" : "") + win + (start + win.length < text.length ? "\u2026" : "");
}
function excerptVariants(w) {
  // Cheap suffix variants so singular/plural/inflected forms of a word count
  // as the same topic word (mirror of the server's _gate_variants).
  const out = new Set([w]);
  if (w.length > 3 && !w.endsWith("s")) {
    out.add(w + "s");
    if (/(s|x|z|ch|sh)$/.test(w)) out.add(w + "es");
  }
  if (w.length > 4 && w.endsWith("ies")) out.add(w.slice(0, -3) + "y");
  if (w.length > 4 && w.endsWith("es")) out.add(w.slice(0, -2));
  return out;
}
const ICON = {
  clip: "M21 11.5l-8.6 8.6a5 5 0 01-7-7l9-9a3.3 3.3 0 014.7 4.7l-9 9a1.7 1.7 0 01-2.4-2.4l8.3-8.3",
  pin: "M12 17v5M9 3h6l-1 7 3 3v2H7v-2l3-3z",
  search: "M20 20l-5-5M17 10a7 7 0 11-14 0 7 7 0 0114 0",
  reading: "M4 20l6-16 6 16M6 15h8M18 10h4M20 10v10",
  connect: "M9 7V3M15 7V3M6 7h12v4a6 6 0 01-12 0V7zM12 17v4",
  trash: "M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3",
  edit: "M4 20h4L19 9l-4-4L4 16z",
  down: "M12 4v12M6 12l6 6 6-6",
  tray: "M12 3v11M7 10l5 5 5-5M5 20h14",
  topic: "M12 5v14M5 12h14",
  send: "M12 19V5M5 12l7-7 7 7",
  stop: "M7 7h10v10H7z",
  mic: "M12 15a3 3 0 003-3V6a3 3 0 00-6 0v6a3 3 0 003 3zM6 11a6 6 0 0012 0M12 17v4",
  temp: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2",
  user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0",
  up: "M12 20V8M6 12l6-6 6 6",
  menu: "M4 7h16M4 12h16M4 17h16",
  chats: "M4 6h16v10H9l-5 4V6z",
  collapse: "M15 5l-7 7 7 7",
  close: "M6 6l12 12M18 6L6 18",
  more: "M6 12h.01M12 12h.01M18 12h.01",
  bot: "M5 8h14v9a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM12 8V4M8 4h8M9 13h.01M15 13h.01",
};
const svg = (n) => { const e = document.createElementNS("http://www.w3.org/2000/svg", "svg"); e.setAttribute("viewBox", "0 0 24 24"); e.setAttribute("width", "18"); e.setAttribute("height", "18"); e.setAttribute("fill", "none"); e.setAttribute("stroke", "currentColor"); e.setAttribute("stroke-width", "2"); e.setAttribute("stroke-linecap", "round"); e.setAttribute("stroke-linejoin", "round"); const p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", ICON[n]); e.append(p); return e; };
const S = { view: "chat", scope: null, suggestions: null, cfg: null, chat: null, topic: null, newTopic: false, tab: "chats", sources: new Set(), turns: [], ratings: {}, temp: false, useProfile: localStorage.getItem("cc_profile_on") === "1", busy: false, token: localStorage.getItem("cc_token") || "" };

const TV = (k) => ((window.CCTheme && window.CCTheme.value) || {})[k] || "";
const PREVIEW = !!window.__ccPreview;
function avatar(kind) {
  const e = TV(kind === "bot" ? "emoji_bot" : "emoji_you"), a = S.cfg.app;
  return el("div", { class: "av " + kind + (e ? " emo" : "") },e?CCEmoji.node(e,TV((kind==="bot"?"emoji_bot":"emoji_you")+"_animated"),"",["calm","none"].includes(TV("motion"))):svg(kind==="bot"?"bot":"user"));
}
async function api(path, body) {
  const h = { "Content-Type": "application/json" };
  if (S.token) h.Authorization = "Bearer " + S.token;
  const r = await fetch(path, body === undefined ? { headers: h } : { method: "POST", headers: h, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && S.cfg && S.cfg.auth === "accounts" && !path.startsWith("/api/account/")) { location.reload(); return new Promise(() => {}); }
  if (r.status === 401 && S.cfg && S.cfg.auth === "token") {
    const t = await CCDialog.prompt("Access token","",{secret:true,title:"Access token",okText:"Continue"}); if (t) { S.token = t; localStorage.setItem("cc_token", t); return api(path, body); }
  }
  if (!r.ok) throw new Error(d.error || "Request failed");
  return d;
}
function centerToast(t) { const m = document.querySelector(".main"); if (m) { const r = m.getBoundingClientRect(); t.style.left = (r.left + r.width / 2) + "px"; } return t; }
// A chat id the server no longer knows means the workspace was reset under this
// page, which is what a free host restart does. It is not transient, so it must
// never be offered as something to retry.
function isChatGone(message) { return /chat not found/i.test(String(message || "")); }
function chatGoneNote() {
  // Say only what the reader can see. We cannot tell a restart from a browser
  // that lost its identity, so the copy must not name either cause.
  const retry = el("button", { type: "button", class: "chip", text: "Try again", onclick: () => retryInNewChat() });
  const fresh = el("button", { type: "button", class: "chip", text: "New chat", onclick: () => newChat() });
  return el("div", { class: "chat-gone-note", role: "status" },
    el("p", { text: "This chat is no longer available in this browser. What you see below is a read-only copy, and your question is still in the box." }),
    el("p", { text: "Send it in a new chat to keep going." }),
    el("div", { class: "chat-gone-actions" }, retry, fresh));
}
// The chat id is dead, so the question has to travel into a fresh chat rather
// than retry against the id the server no longer knows.
async function retryInNewChat() {
  const q = ($("#q").value || "").trim();
  await newChat();
  if (!q) return;
  $("#q").value = q; autosize(); await send();
}
function chatGoneTarget() {
  // The thread renders its turns inside .wrap; put the note where the turns live.
  const th = $("#thread");
  return th ? (th.querySelector(".wrap") || th) : null;
}
function markChatGone(chatId) {
  // A "chat not found" reply belongs to the chat that was open when the request
  // left. If the reader has since opened another chat or started a new one, the
  // reply is about a chat that is no longer on screen, so drop it instead of
  // marking the new chat gone. Without this, a slow reply lands after the click
  // and a brand new chat opens with the gone note on it.
  if (chatId !== undefined && chatId !== S.chat) return false;
  S.gone = true;
  const th = $("#thread"), target = chatGoneTarget();
  if (!th || !target) return;
  th.classList.add("chat-gone");
  if (!target.querySelector(".chat-gone-note")) { target.prepend(chatGoneNote()); th.scrollTop = 0; }
  // The saved list is server state too: showing rows that cannot open would just
  // be the same dead end one click later, so re-read it now.
  loadList();
  return true;
}
function toast(msg, actionLabel, action) {
  document.querySelectorAll(".toast").forEach(x=>x.dismissNotice ? x.dismissNotice() : x.remove());
  const message=el("span",{class:"toast-message",text:msg});
  const t=el("div",{class:"toast",role:"status","aria-live":"polite"},message);let timer,observer;
  const close=()=>{clearTimeout(timer);observer?.disconnect();window.removeEventListener("resize",place);t.remove()};t.dismissNotice=close;
  const place=()=>{t.style.bottom=(innerHeight-($(".composer")?.getBoundingClientRect().top||innerHeight-110)+16)+"px";centerToast(t)};
  if(action){const button=el("button",{type:"button",class:"toast-action",text:actionLabel,onclick:async()=>{if(button.disabled)return;button.disabled=true;try{await action();close()}catch(e){message.textContent=e.message||"Could not complete that action. Try again.";button.disabled=false}}});t.append(button)}
  t.append(el("button",{type:"button",class:"toast-dismiss","aria-label":"Dismiss notification",title:"Dismiss notification",onclick:close}, svg("close")));
  document.body.append(t);place();if(window.ResizeObserver&&$(".composer")){observer=new ResizeObserver(place);observer.observe($(".composer"))}window.addEventListener("resize",place);
  const lifetime=action?Math.max(10000,Math.min(16000,1500+String(msg).length*65)):Math.min(16000,Math.max(3500,1500+String(msg).length*65));
  const wait=()=>{clearTimeout(timer);timer=setTimeout(close,lifetime)};
  t.addEventListener("mouseenter",()=>clearTimeout(timer));t.addEventListener("mouseleave",wait);t.addEventListener("focusin",()=>clearTimeout(timer));t.addEventListener("focusout",wait);wait();return t;
}


function inline(parent, text, evidence, question) {
  // Safe inline markdown: **bold**, `code`, and [n] citations. Everything is text nodes.
  // A marker followed by punctuation becomes one unbreakable run (".cite-pair"), so the
  // full stop sits against the marker instead of behind its padding, and no line break
  // can separate them. The pair carries the punctuation as its own text node, which keeps
  // the button's accessible name to "[n]" and leaves copied text free of invisible joins.
  // Deduplicate before pairing punctuation: consuming the full stop first
  // would hide the sentence boundary and suppress the next sentence's source.
  const parts = [];
  const cited = new Set();
  for (const part of text.split(/(\*\*[^*]+\*\*|`[^`]+`|\[\d+\])/)) {
    const marker = part.match(/^\[(\d+)\]$/);
    if (marker && evidence.some(e => e.n === +marker[1])) {
      const n = +marker[1];
      if (cited.has(n)) {
        const previous = parts.pop().trimEnd();
        if (previous) parts.push(previous);
        continue;
      }
      cited.add(n);
    } else if (/[.!?]["'”’)]*(?:\s|$)/.test(part)) cited.clear();
    if (part) parts.push(part);
  }
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i]; let m;
    if ((m = p.match(/^\[(\d+)\]$/)) && evidence.some((e) => e.n === +m[1])) {
      const btn = el("button", { class: "cite", title: "Show source " + m[1], onclick: (ev) => showSources(evidence, +m[1], ev.currentTarget, question) }, "[" + m[1] + "]");
      const next = parts[i + 1] || "";
      if (/^[.,;:!?)]/.test(next)) {
        const pair = el("span", { class: "cite-pair" });
        pair.append(btn, document.createTextNode(next[0]));
        parent.append(pair);
        parts[i + 1] = next.slice(1);
      } else parent.append(btn);
    }
    else if (/^\*\*[^*]+\*\*$/.test(p)) parent.append(el("strong", { text: p.slice(2, -2) }));
    else if (/^`[^`]+`$/.test(p)) parent.append(el("code", { text: p.slice(1, -1) }));
    else if (p) parent.append(document.createTextNode(p));
  }
}
function renderAnswer(text, evidence, question) {
  const box = el("div", { class: "a" });
  let list = null, listType = null; const lines=text.split(/\n/);
  const cells=tableCells;
  for(let i=0;i<lines.length;i++) {
    const line=lines[i];
    if(/^\s*```/.test(line)){const buf=[];i++;while(i<lines.length&&!/^\s*```\s*$/.test(lines[i])){buf.push(lines[i]);i++}
      const wrap=el("div",{class:"codeblock-wrap"}),pre=el("pre",{class:"codeblock"}),code=el("code",{text:buf.join("\n")});pre.append(code);
      const cp=el("button",{type:"button",class:"codeblock-copy","aria-label":"Copy code",onclick:async(ev)=>{const b=ev.currentTarget;try{await navigator.clipboard.writeText(code.textContent);b.textContent="Copied";b.dataset.copied="true"}catch(e){b.textContent="Copy failed"}setTimeout(()=>{b.textContent="Copy";delete b.dataset.copied},1400)}},"Copy");
      wrap.append(cp,pre);box.append(wrap);list=null;continue}
    if(line.includes("|")&&i+1<lines.length&&/^\s*\|?\s*:?-{3,}/.test(lines[i+1])) {
      list=null;const head=cells(line), table=el("table",{class:"answer-table"}), top=el("tr"),body=el("tbody");
      head.forEach(t=>{const th=el("th",{scope:"col"});inline(th,t,evidence,question);top.append(th)});
      table.append(el("thead",{},top),body);i++;
      // A blank line between rows is a model habit, not the end of the table: the
      // rows after it used to escape as paragraphs with their pipes showing
      // (19 Dec review, FitChat). Only a line of prose ends the table.
      while(true){let n=i+1;while(n<lines.length&&!lines[n].trim())n++;
        if(n>=lines.length||!lines[n].includes("|"))break;
        if(/^\s*\|?\s*:?-{3,}/.test(lines[n])){i=n;continue}
        const row=cells(lines[n]);const tr=el("tr");head.forEach((_,k)=>{const td=el("td",{"data-label":head[k]});inline(td,row[k]||"",evidence,question);tr.append(td)});body.append(tr);i=n}
      box.append(el("div",{class:"answer-table-wrap",tabindex:"0","aria-label":"Answer table"},table));continue;
    }
    const li=line.match(/^\s*([-*]|\d+[.)])\s+(.*)/),h=line.match(/^#{1,3}\s+(.*)/);
    if(li){const type=/^\d/.test(li[1])?"ol":"ul";if(!list||listType!==type){list=el(type,type==="ol"?{start:String(parseInt(li[1],10))}:{});listType=type;box.append(list)}const x=el("li");inline(x,li[2],evidence,question);list.append(x);continue}
    list=null;if(!line.trim())continue;const p=el(h?"h4":"p");inline(p,h?h[1]:line,evidence,question);box.append(p);
  }
  return box;
}
// Parse escaped pipes as literal label text, not as another column.
function tableCells(line) {
  const text=line.trim().replace(/^\||(?<!\\)\|$/g, "");
  return text.split(/(?<!\\)\|/).map(x=>x.trim().replace(/\\\|/g,"|"));
}
function headlineCounts(evidence) {
  const counts=new Map(), seen=new Map();
  evidence.forEach(e=>{
    const key=String(e.source||"Source"), id=e.url||e.id||String(e.n);
    if(!seen.has(key))seen.set(key,new Set());
    if(!seen.get(key).has(id)){seen.get(key).add(id);counts.set(key,(counts.get(key)||0)+1)}
  });
  return counts;
}
function chartData(answer, evidence) {
  const lines=answer.split(/\n/), start=lines.findIndex((x,i)=>x.includes("|")&&i+1<lines.length&&/^\s*\|?\s*:?-{3,}/.test(lines[i+1]));
  if(start<0)return null; // No chart when the answer gives no supported count table.
  const headers=tableCells(lines[start]), counts=headlineCounts(evidence), rows=[], labels=new Set();
  if(headers.length!==3||!/^source$/i.test(headers[0])||!/^headline count$/i.test(headers[1])||!/^citations$/i.test(headers[2]))return null;
  for(let i=start+2;i<lines.length&&lines[i].includes("|");i++){
    const c=tableCells(lines[i]);
    if(c.length!==3||!/^\d+$/.test(c[1])||labels.has(c[0])||counts.get(c[0])!==Number(c[1]))return null;
    const cites=[...c[2].matchAll(/\[(\d+)\]/g)].map(m=>Number(m[1]));
    if(!cites.length||cites.some(n=>!evidence.some(e=>e.n===n&&String(e.source||"Source")===c[0])))return null;
    labels.add(c[0]);rows.push({label:c[0],value:Number(c[1])});
  }
  return rows.length&&rows.length<=20?rows:null;
}
function answerChart(answer, evidence) {
  const rows=chartData(answer,evidence);if(!rows)return null;
  const chart=el("figure",{class:"answer-chart","aria-label":"Retrieved headline count by source"}),max=Math.max(...rows.map(r=>r.value),1);
  chart.append(el("figcaption",{text:"Retrieved headline count by source"}));
  rows.forEach(r=>chart.append(el("div",{class:"answer-chart-row"},el("span",{text:r.label}),el("div",{class:"answer-chart-track"},el("div",{class:"answer-chart-bar",style:"width:"+(r.value/max*100)+"%"})),el("span",{text:String(r.value)}))));
  chart.append(el("small",{text:"Counts of unique retrieved headlines only. Not a real-world trend or topic breakdown."}));return chart;
}

function highlight(node, text, terms) {
  if (!terms.length) { node.textContent = text; return node; }
  const re = new RegExp("(" + terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|") + ")", "gi");
  text.split(re).forEach((p, i) => node.append(i % 2 ? el("mark", { text: p }) : document.createTextNode(p)));
  return node;
}
function chatTitleFrom(q, limit = 60) {
  q = q.trim();
  if (q.length <= limit) return q;
  if (q[limit] === " ") return q.slice(0, limit).replace(/[\s,;:]+$/, "");
  const cut = q.slice(0, limit).replace(/\s+\S*$/, "").replace(/[\s,;:]+$/, "");
  return cut.length >= 20 ? cut : q.slice(0, limit).trim();
}
function sendIcon(name, label) {
  const send = $("#send"); send.replaceChildren(name === "send" && TV("emoji_send") ? CCEmoji.node(TV("emoji_send"),TV("emoji_send_animated"),"",["calm","none"].includes(TV("motion"))) : svg(name)); send.setAttribute("aria-label", label); rdy();
  // The press feedback belongs to the glyph, not to the button. Animating the
  // button's own transform shrank its box to 41.8px inside a 44px slot and moved
  // it 1.1px for 150ms after every send, so the button under the pointer was not
  // where the click left it.
  const glyph = send.firstElementChild || send;
  if (motionAllowed() && glyph.animate) glyph.animate([{opacity:.5,transform:"scale(.95)"},{opacity:1,transform:"scale(1)"}],{duration:150,easing:"ease-out"});
}
function motionAllowed() { return !["none","calm"].includes(document.documentElement.dataset.motion) && !matchMedia("(prefers-reduced-motion: reduce)").matches; }
let sourceExit, sourceTrigger, sourceShield = new Map();
function quietSourceMotion(){
  if(motionAllowed())return;
  const closing=!!sourceExit;
  if(sourceExit){sourceExit.onfinish=null;sourceExit.cancel();sourceExit=null;}
  $("#sources")?.getAnimations({subtree:true}).forEach(a=>a.cancel());
  if(closing)$("#app").classList.remove("src");
}
matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change",quietSourceMotion);
new MutationObserver(quietSourceMotion).observe(document.documentElement,{attributes:true,attributeFilter:["data-motion"]});

function sourceModal(open) {
  const pane = $("#sources"), mobile = matchMedia("(max-width:860px)").matches;
  if (!open || !mobile) { for (const [n, value] of sourceShield) n.inert = value; sourceShield.clear(); pane.removeAttribute("role"); pane.removeAttribute("aria-modal"); return; }
  pane.setAttribute("role", "dialog"); pane.setAttribute("aria-modal", "true");
  for (const n of [$(".toolbar"),$("#side"),$(".main")]) if(n&&!sourceShield.has(n)){sourceShield.set(n,n.inert);n.inert=true}
  pane.querySelector("button")?.focus({preventScroll:true});
}
function closeSources() {
  const pane = $("#sources");
  sourceModal(false);
  if (sourceTrigger?.isConnected) sourceTrigger.focus({preventScroll:true});
  if (!motionAllowed() || !pane.animate) { $("#app").classList.remove("src"); return; }
  sourceExit = pane.animate([{opacity:1, transform:"translateX(0)"}, {opacity:0, transform:"translateX(12px)"}], {duration:160, easing:"ease-in"});
  sourceExit.onfinish = () => { $("#app").classList.remove("src"); sourceExit = null; };
}
function resetSources() {
  // The panel is bound to one answer; navigating or asking again must not
  // leave the previous answer's evidence beside the new one. No focus steal:
  // this runs on navigation/send, not on an explicit close.
  if (sourceExit) { sourceExit.onfinish = null; sourceExit.cancel(); sourceExit = null; }
  sourceModal(false); sourceTrigger = null;
  document.querySelectorAll(".cite-selected").forEach(x=>x.classList.remove("cite-selected"));
  $("#app").classList.remove("src"); $("#sources")?.replaceChildren();
}
const chatMissing = (e) => /Chat not found|Conversation not found/i.test(String(e?.message || e || ""));
function showSources(evidence, hl, trigger, question) {
  sourceTrigger = trigger || document.activeElement;
  const basis = question || (S.turns[S.turns.length - 1] || {}).standalone || "";
  const terms = [...new Set(basis.toLowerCase().match(/[a-z0-9]{4,}/g) || [])].slice(0, 8);
  const pane = $("#sources");
  if (sourceExit) { sourceExit.onfinish = null; sourceExit.cancel(); sourceExit = null; }
  const opening = !$("#app").classList.contains("src"); pane.replaceChildren();
  $("#app").classList.add("src");
  const types = [...new Set(evidence.map((e) => e.source))];
  const filters = el("div", { class: "filters" });
  const list = el("div");
  const draw = (only) => {
    list.replaceChildren(...evidence.filter((e) => !only || e.source === only).map((e) => el("div", { class: "src" + (e.n === hl ? " hl" : "") },
      el("b", { text: e.n + ". " + plainText(e.title) }),
      el("small", { text: [(e.authors || []).slice(0, 3).join(", "), e.year, e.venue, e.document, e.page ? "page " + e.page : e.section, e.attribution, e.date_src === "facts current as of" && e.year ? "facts current as of " + e.year : "", e.retrieved ? "fetched " + e.retrieved : "", e.ocr ? "OCR text, check original" : "", e.content_kind === "title_only" ? "Title only; no abstract or article text" : ""].filter(Boolean).join(" · ") }),
      highlight(el("p", {class:e.text ? "source-text" : "source-unavailable"}), e.text ? excerptWindow(weatherEvidenceText(e.text, basis), basis, 420) : "Source excerpt unavailable. This saved reference has no text to inspect.", terms),
      e.url ? el("a", { href: e.url, target: "_blank", rel: "noopener noreferrer", text: "Open source" }) : null)));
  };
  if (types.length > 1) types.forEach((t) => filters.append(el("button", { class: "chip", "aria-pressed":"false", onclick: (ev) => {
    const button=ev.currentTarget,on=button.classList.toggle("on"); filters.querySelectorAll(".chip").forEach(c=>{if(c!==button)c.classList.remove("on");c.setAttribute("aria-pressed",String(c===button&&on))}); draw(on ? t : null);
  } }, (S.cfg.sources.find((s) => s.id === t) || {}).label || t)));
  pane.append(el("button", { class: "icon", style: "float:right", "aria-label": "Close sources", title: "Close sources", onclick: closeSources }, svg("close")),
    el("h3", { text: "Sources" }), el("div", { class: "sub", text: evidence.length + " used for this answer" }), filters, list);
  draw(null); sourceModal(true);
  if (opening && motionAllowed() && pane.animate) pane.animate([{opacity:0, transform:"translateX(4px)"}, {opacity:1, transform:"translateX(0)"}], {duration:240, easing:"cubic-bezier(.2,.8,.2,1)"});
  const selected = list.querySelector(".hl");
  document.querySelectorAll(".cite-selected").forEach(x=>x.classList.remove("cite-selected"));
  if(trigger?.classList.contains("cite")) trigger.classList.add("cite-selected");
  if(trigger?.classList.contains("s")) trigger.classList.add("cite-selected");
  if (selected) {
    selected.scrollIntoView({block:"nearest", behavior:motionAllowed() ? "smooth" : "auto"});
    if (motionAllowed() && selected.animate) selected.animate([{opacity:.7, transform:"translateY(2px)"},{opacity:1, transform:"none"}],{duration:180,easing:"ease-out"});
  }
}

const unverifiedAnswerNote='Not independently verified. Citations point to retrieved sources, but do not prove every claim. Check the source passage for uncertainty and attribution before relying on it.';
function turnView(t, prev) {
  const nodes = [];
  if (prev && prev.chat !== t.chat) nodes.push(el("div", { class: "divider", text: "Earlier chat" }));
  // Only an explicitly linked regenerate is a Shorter or Deeper variant.
  // A normal Retry can have the same question and Quick/Deep style, so
  // question text and style alone must not hide its question bubble.
  const variant = !!t.variant_of && S.turns.some((x) => x.id === t.variant_of);
  if (variant) nodes.push(el("div", { class: "row variant" }, el("div", { class: "variant-label", text: t.style === "quick" ? "Shorter answer" : "Deeper answer" })));
  else nodes.push(el("div", { class: "row u" }, avatar("you"), el("div", { class: "bubble ub", text: t.question })));
  const failedStatus = ["unreachable", "invalid_answer", "cut", "no_key", "failed"].includes(t.model_status);
  // A failure block says what happened in one line and offers one action. The answer body
  // in that case is a generic restatement of the heading, so it is dropped rather than
  // shown twice; a withheld or refused answer keeps its own words.
  // Only the generic no-evidence sentence is dropped; an answer that says something the
  // cause line does not (a restored turn, a withheld explanation) keeps its own words.
  const genericNoEvidence = /^I could not find evidence for that in the configured sources\.?$/i.test((t.answer || "").trim());
  // The answer text carries the withheld sentence for exports and API readers; the note
  // under the heading says the same thing in the reader's words, so the sentence is
  // stripped here rather than shown twice.
  const withheldBody = t.withheld ? (t.answer || "").replace(/\n*Note: the model answer was withheld[^\n]*\.?\s*$/i, "").replace(/^I could not verify an answer from the retrieved sources\.\s*$/i, "").trim() : null;
  const dropBody = ((failedStatus || genericNoEvidence) && t.response_kind !== "question_refused" && !t.withheld) || (t.withheld && !withheldBody);
  const answerText = t.withheld ? withheldBody : t.answer;
  const bub = el("div", { class: "bubble bb" + (t.evidence.length ? "" : " none") }, dropBody ? null : renderAnswer(answerText, t.evidence, t.question));
  // A failure turn may still carry evidence (source cards for a withheld
  // answer, passages for a provider failure). Answer-only actions and
  // Related questions belong only to a usable answer; failure recovery is
  // a real Retry that retains the question, scope and depth. An abstention
  // is not a failure: its suggestions ("What the sources do cover") stay.
  // A labelled passage preview is not a usable answer even when its kind was
  // not persisted (older turns) or it arrived via the fallback path: no
  // Related, Copy/exports or Shorter/Deeper under quoted passages (A10).
  const previewBody = /^(Passages, not an answer|The answer could not be verified\. These are retrieved source passages|The AI model did not return an answer, so this is a source preview|The answer could not be fully checked\. Here are the cited source passages)/.test((t.answer || "").trim());
  const usable = !!t.evidence.length && !failedStatus && !previewBody && t.model_status !== "abstained" && t.response_kind !== "source_preview" && t.response_kind !== "question_refused";
  // Temporary turns have no saved id, so exports, variants, branch and delete
  // (all keyed by turn id on the server) cannot work for them. Copy and
  // Context are local and stay.
  const savedTurn = !S.temp && !!t.id;
  const canCopy = usable || (!!t.evidence.length && t.model_status === "output_limit");
  const prepareRetry = () => {
    if (S.busy) return toast("Wait for the current answer or stop it first");
    const draft = $("#q").value.trim();
    if (draft && draft !== t.question) return toast("Your new draft is still here. Send or clear it before retrying the earlier question.");
    if (t.scope) { S.scope = t.scope; scopeChip(); }
    if (t.style && [...$("#style").options].some((o) => o.value === t.style)) $("#style").value = t.style;
    $("#q").value = t.question; autosize(); rdy();
    return true;
  };
  const retryTurn = async () => {
    if (prepareRetry() === true) await send();
  };
  // The caveat belongs under the answer, not in front of it. A compact summary line keeps it
  // discoverable; the full sentence stays in the DOM for screen readers and in every export.
  let answerProvenance;
  // The caveat is honesty, not answer chrome: a quoted-passage preview keeps it even though
  // A10 removes Related, Copy and Shorter/Deeper from preview turns.
  if (canCopy || !!t.evidence.length) {
    const noteId = "asn-" + t.id;
    // The description sits outside the closed <details> so it is always available to a
    // screen reader, while the visible paragraph appears only when the summary is opened.
    answerProvenance = el("div", { class: "answer-provenance" },
      el("details", { class: "answer-status-note" + (t.model_status === "output_limit" ? " incomplete" : "") },
        el("summary", { "aria-describedby": noteId },
          t.model_status === "output_limit" ? "Incomplete answer: output limit reached" : "Not independently verified"),
        el("p", { text: unverifiedAnswerNote })),
      el("span", { class: "vh", id: noteId, text: unverifiedAnswerNote }));
  }
  if(/\b(chart|graph|plot)\b/i.test(t.question)){const chart=answerChart(t.answer,t.evidence);if(chart)bub.append(chart);}
  const failedSources = Object.entries(t.source_errors || {});
  const srcName = (id) => (S.cfg.sources.find((x) => x.id === id) || {}).label || id;
  if (failedSources.length) {
    const allFailed = failedSources.length >= ((S.cfg.sources || []).length || 1);
    // A sentence-valued error names the concrete cause (for example a missing free API
    // key); a bare exception type name stays behind the generic wording.
    const named = failedSources.map(([id, msg]) => typeof msg === "string" && msg.includes(" ") ? srcName(id) + ": " + msg : null).filter(Boolean);
    const note = named.length
      ? named.join(" ") + (allFailed || !usable ? "" : " Answered from the other sources.")
      : failedSources.map(([id]) => srcName(id)).join(", ") + " could not return usable results" + (allFailed || !usable ? " for this question." : " - answered from the other sources.");
    bub.append(el("div", { class: "src-note", role: "note", text: note }));
  }
  if (!t.evidence.length || failedStatus) {
    const ill = document.createElementNS("http://www.w3.org/2000/svg", "svg"); ill.setAttribute("viewBox", "0 0 96 96"); ill.setAttribute("class", "nf-ill"); ill.setAttribute("aria-hidden", "true");
    const symbol = t.response_kind === "question_refused" ? '<path d="M30 61H18V22H78V61H51L30 77Z M36 42H60"/>'
      : t.model_status === "invalid_answer" ? '<path d="M48 14L75 24V45Q75 68 48 82Q21 68 21 45V24Z M48 33V50 M48 60V61"/>'
      : failedStatus ? '<circle cx="48" cy="48" r="31"/><path d="M41 36V60 M55 36V60"/>'
      : null;
    ill.innerHTML = symbol ? '<g fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round">' + symbol + '</g>' : '<g fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M26 14h30l14 14v50H26z"/><path d="M56 14v15h14"/><path d="M36 42h24M36 52h18" opacity=".5"/><circle cx="58" cy="62" r="13" class="nf-lens"/><path d="m67 71 12 12"/></g>';
    bub.prepend(el("div", { class: "nf-h", text: t.response_kind === "question_refused" ? "Question not answered" : t.model_status === "invalid_answer" ? "Answer withheld" : t.model_status === "abstained" ? "Not covered by these sources" : t.model_status === "no_key" ? "No API key for this model" : failedStatus ? "Answer didn't finish" : "No evidence found" }));
    if (!t.evidence.length) bub.prepend(ill);
    const tip = (txt, fn, cls) => el("button", { class: "tip" + (cls ? " " + cls : ""), onclick: fn }, el("span", { text: txt }), el("span", { class: "go", "aria-hidden": "true", text: "\u203a" }));
    // A failed answer gets one line saying what happened and one action that answers it.
    // A list of generic tips under every failure asks the reader to pick a diagnosis they
    // cannot make, and the useful action ends up third.
    const cause = (text) => bub.append(el("p", { class: "nf-cause", text }));
    const only = (node) => bub.append(el("div", { class: "nf-tips" }, node));
    if (t.response_kind === "question_refused") {
      only(tip("Rephrase this question", () => {
        if (prepareRetry() === true) $("#q").focus();
      }));
    } else if (t.model_status === "no_key") {
      cause("No API key is saved for this model, so the question was not sent to it.");
      bub.append(el("div", { class: "nf-tips" },
        el("a", { class: "tip", href: (window.CC_APP_BASE || "") + "/settings.html#sec-model" }, el("span", { text: "Add a key in Configuration" }), el("span", { class: "go", "aria-hidden": "true", text: "\u203a" })),
        tip("Search the sources only", async () => { if (prepareRetry() === true) { S.previewOnce = true; await send(); } })));
    } else if (t.withheld) {
      // What happened, then why. The reason itself comes from the record the server sent,
      // so the line under the heading can never describe a cause that did not happen.
      cause(t.withheld.reason === "provider_error"
        ? "The answer was withheld because the check could not run: the model was unavailable."
        : "The answer was withheld because it did not pass the source check.");
      bub.append(withheldNote(t.withheld));
      if (t.scope?.document) {
        only(tip("Rephrase this question", () => {
          if (prepareRetry() === true) $("#q").focus();
        }));
      } else {
        only(tip("Choose a narrower scope to retry", () => {
          if (prepareRetry() === true) scopeDialog();
        }));
      }
    } else if (failedStatus) {
      // One sentence per failure, and none of them claims a cause that did not happen.
      cause(t.model_status === "unreachable"
        ? "The app could not reach the model, so no answer was written."
        : t.model_status === "cut"
          ? "The model stopped before the answer finished, so nothing from it was kept."
          : t.model_status === "invalid_answer"
            ? "The model's answer did not pass the source check, so it was not shown."
            : "The model stopped before the answer finished, so nothing from it was kept.");
      only(tip("Retry this question", retryTurn, "retry-tip"));
      if (["unreachable","failed"].includes(t.model_status) && !S.cfg.configuration_readonly) {
        bub.append(el("a", { class: "src-note", href: (window.CC_APP_BASE || "") + "/settings.html#sec-model", target: "_blank", rel: "noopener", text: "Check model and key", "aria-label": "Check model and key (opens in a new tab)" }));
      }
    } else {
      // The answer text already says no evidence was found; this line says where we looked,
      // so the reader can see the scope the question missed instead of reading the same
      // sentence twice.
      const scopeNames = (S.cfg.sources || []).map((src) => src.label || src.id).filter(Boolean);
      cause(failedSources.length
        ? failedSources.map(([id]) => srcName(id)).join(", ") + " could not return usable results for this question."
        : scopeNames.length
          ? "Searched " + (scopeNames.length > 3 ? scopeNames.length + " sources" : scopeNames.join(", ")) + "; no passage answered the question."
          : "No sources are configured for this chat, so there was nothing to search.");
      only(tip("Choose which documents to search", () => { scopeDialog(); }));
    }
  }
  const srcLabel = (e) => (S.cfg.sources.find((x) => x.id === e.source) || {}).label || e.source || "";
  function evidenceCard(e) {
    const title = plainText(e.title);
    const metadata = [e.venue || srcLabel(e), e.year || "No date", e.page ? "page " + e.page : e.section,
      e.attribution, e.retrieved ? "fetched " + e.retrieved : "", e.ocr ? "OCR text, check original" : "",
      e.content_kind === "title_only" ? "Title only; no abstract or article text" : "", e._demoted ? "loosely related" : ""
    ].filter(Boolean).join(" · ");
    const card = el("button", { class: "s", title, onclick: (ev) => showSources(t.evidence, e.n, ev.currentTarget, t.question) },
      el("span", { class: "n", text: "[" + e.n + "]" }),
      el("span", { class: "sx" },
        el("span", { class: "st" }, el("span", { class: "source-title", text: title }), el("span", { class: "go", "aria-hidden": "true" })),
        el("span", { class: "sm", text: metadata, title: metadata }),
        el("span", { class: "source-excerpt", text: e.text ? excerptSentence(weatherEvidenceText(e.text, t.question), t.question, 360) : "Source excerpt unavailable" })));
    if (!/^https?:\/\//i.test(e.url)) return card;
    const label = "Open " + title + " in a new tab";
    return el("div", { class: "linked-evidence" }, card,
      el("a", { href: e.url, target: "_blank", rel: "noopener noreferrer", title: label, "aria-label": label, text: "↗" }));
  }
  const srcs = !t.evidence.length ? null : el("div", { class: "srcs" },
    el("div", { class: "srcs-h", text: "Evidence for this answer" }), t.evidence.slice(0, 5).map(evidenceCard));
  nodes.push(el("div", { class: "row", "data-turn": t.id || "" }, avatar("bot"), bub));
  const meta = el("div", { class: "meta" });
  const weak = (t.ledger || []).filter((l) => !l.supported || (l.overlap !== undefined && l.overlap < 0.35));
  if (usable && weak.length) meta.append(el("button", { "data-more": "1", "data-group": "read", class: "chip warn", title: "Sentences without a valid citation or with little overlap with the cited text. Click to see them.", onclick: () => CCDialog.alert("Check these sentences:\n\n" + weak.map((l) => "- " + l.claim).join("\n"),{title:"Sentences to check"}) }, weak.length + " to check"));
  if (t.seconds !== undefined) meta.append(el("span", { "data-more": "1", "data-group": "read", class: "chip", title: t.withheld ? "Time before the answer was withheld" : "Time to answer" }, (t.withheld ? "withheld in " : "") + (t.seconds < 1 ? "<1s" : t.seconds + "s")));
  if (t.standalone && t.standalone !== t.question) meta.append(el("span", { class: "chip understood-as", title: "Understood as" }, "Understood as: " + t.standalone));
  if (t.scope) meta.append(el("span", {class:"chip scope-used", text:"Scoped: " + scopeLabel(t.scope)}));
  meta.append(el("button", { "data-more": "1", "data-group": "read", class: "chip", title: "How this answer was built", onclick: () => contextDialog(t) }, "Context"));
  const copiedAnswer = () => {
    const lines = [t.answer, "", unverifiedAnswerNote];
    if (t.evidence && t.evidence.length) {
      lines.push("", "Sources");
      for (const e of t.evidence) {
        const source = srcLabel(e) || e.source || "";
        const location = [e.document, e.page ? "page " + e.page : e.section, e.year].filter(Boolean).join(" · ");
        const details = [source, location].filter(Boolean).join(" · ");
        lines.push("[" + e.n + "] " + plainText(e.title) + (details ? " — " + details : ""));
        if (e.url) lines.push(e.url);
        const excerpt = String(e.text || "").replace(/\s+/g, " ").trim();
        if (excerpt) lines.push("Passage: " + excerpt.slice(0, 180) + (excerpt.length > 180 ? "…" : ""));
      }
    }
    return lines.join("\n");
  };
  let answerCopyStatus;
  if (canCopy) {
    const status=el("span",{class:"copy-status","role":"status",hidden:true});
    let copying=false,resetTimer;
    const copy=el("button",{class:"chip copy",onclick:async()=>{
      if(copying)return;copying=true;clearTimeout(resetTimer);copy.classList.remove("done");copy.textContent="Copying...";copy.setAttribute("aria-busy","true");status.hidden=true;
      try{
        if(!navigator.clipboard)throw Error("Clipboard unavailable. Select and copy the answer instead.");
        await navigator.clipboard.writeText(copiedAnswer());copy.textContent="Copied";copy.classList.add("done");status.textContent="Answer and source details copied.";status.hidden=false;
        resetTimer=setTimeout(()=>{copy.textContent="Copy";copy.classList.remove("done");status.hidden=true},1600);
      }catch(e){copy.textContent="Copy";copy.classList.remove("done");status.textContent=e.message||"Could not copy. Select and copy the answer instead.";status.hidden=false}
      finally{copying=false;copy.removeAttribute("aria-busy")}
    }},"Copy");
    meta.append(copy);answerCopyStatus=status;
  }
  if (canCopy && savedTurn) {
    meta.append(el("button", { "data-more": "1", "data-group": "export", class: "chip", onclick: () => download("/api/bibtex?turn=" + t.id, "references.bib") }, "BibTeX"));
    meta.append(el("button", {"data-more":"1","data-group":"export",class:"chip",onclick:()=>download("/api/answer-markdown?turn="+t.id,"answer.md")},"Markdown"));
    meta.append(el("button", { "data-more": "1", "data-group": "export", class: "chip", onclick: () => download("/api/pdf?turn=" + t.id, "answer.pdf") }, "PDF"));
    if (usable && savedTurn) for (const s of ["quick", "deep"]) if (S.cfg.styles.includes(s)) meta.append(el("button", { "data-more": "1", "data-group": "transform", class: "chip", onclick: (e) => regen(t.id, s, e.currentTarget) }, s === "quick" ? "Shorter" : "Deeper"));
  }
  if (answerProvenance) bub.append(answerProvenance);
  if (srcs) bub.append(srcs);
  bub.append(meta);if(answerCopyStatus)bub.append(answerCopyStatus);
  if ((usable || t.model_status === "abstained") && t.followups && t.followups.length) {
    const f = el("div", { class: "meta fu" });
    t.followups.forEach((x) => f.append(el("button", { class: "chip", onclick: () => { $("#q").value = x; send(); } }, x)));
    // After an abstention the suggestions are not a continuation of a question that
    // failed - they are what the sources do cover, so the label says that instead.
    nodes.push(el("div", { class: "fu-label", text: t.model_status === "abstained" ? "What the sources do cover" : "Related" }), f);
  }
  if (savedTurn) meta.append(el("button", { "data-more": "1", "data-group": "transform", class: "chip", onclick: () => branchQuestion(t) }, "Edit + branch"));
  if (savedTurn) meta.append(el("button", { "data-more": "1", "data-group": "danger", class: "chip del", title: "Delete this answer", onclick: async () => {
    await api("/api/delete-turn", { turn: t.id }); S.turns = S.turns.filter((x) => x.id !== t.id); drawThread();
    toast("Answer deleted.", "Undo", async () => { await api("/api/restore-turn", { turn: t.id }); S.turns = await api(S.view === "topic" && S.topic ? "/api/topic-turns?topic=" + S.topic : "/api/turns?chat=" + S.chat); drawThread(); }); } }, "Delete"));
  const more = [...meta.querySelectorAll("[data-more]")];
  if (more.length) { const d = el("details", { class: "more" }, el("summary", { class: "chip" }, usable ? "More" : "Details")); const box = el("div", { class: "more-box" }); keepMenuItemInView(box);
   // B4: one menu, three named groups and a danger tail. The groups stay flat - a rule on
   // the first item of each new group - because the menu is positioned by measuring its own
   // items, and wrapping them in containers would hide them from that measurement.
   const buckets = { read: [], transform: [], export: [], danger: [] };
   for (const item of more) (buckets[item.dataset.group] || buckets.read).push(item);
   for (const name of ["read", "transform", "export", "danger"])
    buckets[name].forEach((item, i) => {
     if (i === 0 && box.childElementCount) item.classList.add("grp-start");
     box.append(item);
    }); d.append(box);d.addEventListener('toggle',()=>{if(d.open)document.querySelectorAll('.more[open]').forEach(x=>{if(x!==d)x.open=false});positionAnswerMore(d);requestAnimationFrame(()=>positionAnswerMore(d))});box.addEventListener('click',e=>{if(e.target.closest('[data-more]'))d.open=false}); meta.append(d); }
  return nodes;
}
// The answer menu has to sit above everything else in the answer, including the
// related questions and the fixed toolbar and composer, and every item has to
// receive its own click. It is placed in the browser's top layer (popover) so no
// ancestor's clipping, transform or stacking order can cover it, and it is
// clamped to the band of the thread the reader can actually see.
function answerMoreBand(d){
  const thread=d.closest('.thread'),bar=document.querySelector('.composer');
  const tb=thread?thread.getBoundingClientRect():{top:0,bottom:window.innerHeight};
  const top=Math.max(tb.top,0);
  const bottom=Math.min(tb.bottom,window.innerHeight,bar?bar.getBoundingClientRect().top:tb.bottom);
  return {top,bottom:Math.max(bottom,top+120)};
}
// A menu capped to the space it has scrolls inside itself, so moving through it
// with the keyboard has to keep the focused action in that window; otherwise the
// next Tab moves focus to an action the reader cannot see.
function keepMenuItemInView(box){
  if(!box)return;
  box.addEventListener('focusin',(e)=>{
    const t=e.target;if(!t||t===box||!box.contains(t))return;
    const b=t.getBoundingClientRect(),bb=box.getBoundingClientRect();
    if(b.bottom>bb.bottom+1)box.scrollTop+=b.bottom-bb.bottom+6;
    else if(b.top<bb.top-1)box.scrollTop-=bb.top-b.top+6;
  });
}
function closeAnswerMore(d){
  const box=d.querySelector('.more-box');if(!box)return;
  if(box.matches(':popover-open')){try{box.hidePopover()}catch(e){}}
  // Opening in the flow of the answer scrolls the thread to reveal the menu, and
  // closing it shrinks the answer again. Put the reader back where they were,
  // unless they have scrolled somewhere else since, so the related questions
  // under the answer are in view again once the menu closes.
  const thread=d.closest('.thread'),restore=d._moreRestore,opened=box.getBoundingClientRect().height||0;
  delete d._moreRestore;
  box.style.cssText='';box.classList.remove('inline');
  if(thread&&restore)requestAnimationFrame(()=>{
    if(Math.abs(thread.scrollTop-restore.post)<=opened+40)thread.scrollTop=restore.pre;
  });
}
function positionAnswerMore(d){
  if(!d.open){closeAnswerMore(d);return;}
  const box=d.querySelector('.more-box'),summary=d.querySelector('summary'),thread=d.closest('.thread');if(!box||!thread)return;
  const band=answerMoreBand(d),r=summary.getBoundingClientRect();
  // Start from the element's normal place in the answer so it can be measured
  // and, if it has to, open in the flow of the answer again.
  if(box.matches(':popover-open')){try{box.hidePopover()}catch(e){}}
  box.removeAttribute('popover');box.classList.remove('inline');box.style.cssText='';
  const nat=box.getBoundingClientRect();
  const width=Math.min(Math.max(Math.round(nat.width)||180,180),Math.max(180,window.innerWidth-16));
  const need=Math.min(box.scrollHeight||nat.height||240,band.bottom-band.top-16);
  // The recovery links under a failed answer and the related questions under a
  // good one are what a reader uses next, so the menu stops before them instead
  // of landing on them.
  const bubble=d.closest('.bubble')||d.parentElement;
  const wrap=d.closest('.wrap')||bubble;
  const keep=[...wrap.querySelectorAll('.nf-tips,.fu-label,.meta.fu')].filter(x=>!x.closest('.more')).map(x=>x.getBoundingClientRect());
  const limitFor=(dir)=>{
    let space=dir==='up'?r.top-band.top-8:band.bottom-r.bottom-8;
    for(const k of keep){
      if(dir==='down'&&k.top>=r.bottom-1)space=Math.min(space,k.top-r.bottom-8);
      if(dir==='up'&&k.bottom<=r.top+1)space=Math.min(space,r.top-k.bottom-8);
    }
    return Math.max(0,space);
  };
  const room={up:limitFor('up'),down:limitFor('down')};
  let dir=room.up>=need?'up':(room.down>=need?'down':(room.up>=room.down?'up':'down'));
  // A menu capped by the space it has can cut an action so low that its centre is
  // outside the menu, and a click there lands on whatever sits behind it. Cut the
  // menu above an action only when its centre is out of reach; an action more than
  // half in view keeps its own click and stays where it is. The rest are reachable
  // by scrolling the menu.
  function fitToWholeActions(target){
    const bb=target.getBoundingClientRect();
    if(!(bb.height>0))return;
    const kids=[...target.children].filter(k=>k.getBoundingClientRect().height);
    const first=kids[0]?kids[0].getBoundingClientRect().height:0;
    for(const k of kids){
      const r=k.getBoundingClientRect();
      if(r.top>=bb.bottom-0.5)break;                 // starts below the cap: nothing cut
      if(r.bottom>bb.bottom+0.5&&r.top+r.height/2>bb.bottom+0.5){
        const trimmed=bb.height-(bb.bottom-r.top);   // the action's centre is out of reach
        if(trimmed>=first-0.5)target.style.maxHeight=trimmed+'px';
        break;
      }
    }
  }
  if(room[dir]<96){
    // No usable room on either side: open in the flow of the answer, where it
    // pushes the recovery links down instead of covering them, and scroll the
    // whole menu into the band the reader can see.
    box.dataset.placement='inline';
    box.classList.add('inline');box.style.cssText='';box.style.maxHeight=(band.bottom-band.top-16)+'px';box.style.overflowY='auto';box.style.boxSizing='border-box';
    requestAnimationFrame(()=>{if(!d.open||box.dataset.placement!=='inline')return;fitToWholeActions(box);
      // In the flow the menu pushes the answer down, so revealing it by scrolling the thread
      // takes the recovery links above it out of the band - and those links are what a reader
      // needs next on a failed answer. Cap the menu to the space it has and let it scroll
      // inside itself instead of moving the thread under the reader.
      const bb=box.getBoundingClientRect();
      const pre=thread.scrollTop;
      if(bb.top<band.top)thread.scrollTop-=Math.ceil(band.top-bb.top)+8;
      else if(bb.bottom>band.bottom)thread.scrollTop+=Math.ceil(bb.bottom-band.bottom)+8;
      if(thread.scrollTop!==pre)d._moreRestore={pre:(d._moreRestore?d._moreRestore.pre:pre),post:thread.scrollTop};});
    return;
  }
  if(typeof box.showPopover==='function'){
    box.setAttribute('popover','manual');
    if(!box.matches(':popover-open')){try{box.showPopover()}catch(e){}}
  }
  box.dataset.placement=dir;
  const height=Math.max(96,Math.min(need,room[dir]));
  const top=dir==='up'?r.top-8-height:r.bottom+8;
  const left=Math.max(8,Math.min(r.left,window.innerWidth-8-width));
  Object.assign(box.style,{position:'fixed',margin:'0',padding:'4px',boxSizing:'border-box',
    width:width+'px',maxHeight:height+'px',overflowY:'auto',overflowX:'hidden',
    left:left+'px',top:Math.max(8,Math.min(top,window.innerHeight-8-height))+'px',
    right:'auto',bottom:'auto',zIndex:'9999'});
  // A menu that opens upward should keep its first item under the trigger.
  if(dir==='up'&&box.scrollHeight>height)box.scrollTop=0;
  fitToWholeActions(box);
  setTimeout(()=>{if(d.open)fitToWholeActions(box);},240);
}
window.addEventListener('resize',()=>document.querySelectorAll('.more[open]').forEach(positionAnswerMore));
document.addEventListener('click',e=>{document.querySelectorAll('.more[open]').forEach(d=>{if(!d.contains(e.target))d.open=false})});
document.addEventListener('focusout',e=>{const d=e.target.closest?.('.more[open]');if(d&&e.relatedTarget&&!d.contains(e.relatedTarget))d.open=false});
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;const d=document.querySelector('.more[open]');if(!d)return;e.preventDefault();e.stopImmediatePropagation();d.open=false;d.querySelector('summary')?.focus()});
document.addEventListener('scroll',e=>{if(!e.target.classList?.contains('thread'))return;
  // A menu in the flow of the answer moves with the text it belongs to, and
  // re-measuring it on every scroll only makes the thread chase its own layout.
  e.target.querySelectorAll('.more[open]').forEach(d=>{const box=d.querySelector('.more-box');if(box&&box.dataset.placement==='inline')return;positionAnswerMore(d)})},true);
async function branchQuestion(t) {
  if (S.busy) return toast("Wait for the current answer or stop it first");
  if (S.temp || !t.id) return toast("Edit + branch needs a saved chat. Temporary chats stay unsaved.");
  const question = await CCDialog.prompt("Edit this question. A new branch keeps earlier context and leaves the original unchanged.", t.question, {title:"Edit + branch", multiline:true, okText:"Branch"});
  if (question == null || !question.trim()) return;
  try {
    const result = await api("/api/branch", {turn:t.id, question});
    await openChat(result.chat);
    $("#q").value = result.question; autosize(); rdy(); $("#q").focus();
    const notice = el("div", {class:"branch-notice"}, "New branch. Original unchanged. ", el("button", {class:"chip", onclick:()=>{$("#q").value="";autosize();rdy();openChat(result.original_chat)}}, "Open original"));
    $("#thread .wrap").prepend(notice);
    toast("Branch ready. Review and send your edited question.");
  } catch(e) { toast(e.message); }
}
async function download(path, name) {
  const h = S.token ? { Authorization: "Bearer " + S.token } : {};
  const r = await fetch(path, { headers: h }); if (!r.ok) { const failure = await r.json().catch(() => ({})); return toast(typeof failure.error === "string" ? failure.error : "Download failed"); }
  const a = el("a", { href: URL.createObjectURL(await r.blob()), download: name }); a.click();
}


// B8: the footer is one line and it says what is true right now: the active scope when
// there is one, that nothing is saved in a temporary chat, or the plain citation reminder.
function composerHint(){
  const line = $("#hint"); if (!line) return;
  const scope = S.scope ? scopeLabel(S.scope) : null;
  line.textContent = S.temp ? "Temporary chat; nothing here is saved."
    : scope ? "Scope: " + scope + ". Answers cite their sources."
    : (TV("txt_hint") || "Check the source before relying on it.");
}

function scopeLabel(scope){
  if (!scope) return "";
  if (scope.document) return scope.document;
  if (scope.source === "uploads") return "My uploads";
  const row = ((S.cfg && S.cfg.sources) || []).find((src) => src.id === scope.source);
  return (row && (row.label || row.id)) || scope.source;
}
function scopeChip() {
 const p=$("#scopeChip");p.replaceChildren();composerHint();
 $("#scopeBtn").setAttribute("aria-label","Source scope: "+(S.scope?("only "+scopeLabel(S.scope)):"all documents"));
 if (S.scope) p.append(el("span",{class:"scope-selected-label",text:"Only " + scopeLabel(S.scope),title:"Only " + scopeLabel(S.scope)}),el("button",{class:"chip",onclick:()=>{S.scope=null;scopeChip();focusBack($("#scopeBtn"),$("#toolsToggle"),$("#q"))}},"Clear"));
}

// B8: whichever control the reader actually pressed carries the busy state, the loading
// label, the error and the focus return: the chip when it is shown, the overflow item when
// the chip has moved into the menu.

// B8: one place holds each tool's state and every control bound to that tool reads it, so
// the chip and the overflow item cannot show different things. Handlers set state; the
// controls are painted from it.
const toolState = { scope: { busy: false, label: "", error: "" }, actions: { busy: false, label: "", error: "" } };
function toolControls(tool){ return tool === "scope" ? ["#scopeBtn", "#toolsScope"] : ["#actionsBtn", "#toolsActions"]; }
function setToolState(tool, patch){
  Object.assign(toolState[tool], patch);
  const st = toolState[tool];
  for (const sel of toolControls(tool)) {
    const n = $(sel); if (!n) continue;
    n.setAttribute("aria-busy", String(!!st.busy));
    n.dataset.running = st.busy ? "true" : "false";
    if (!n.dataset.own) n.dataset.own = n.textContent.trim();
    n.textContent = st.busy && st.label ? st.label : n.dataset.own;
    if (st.error) n.setAttribute("data-error", st.error); else n.removeAttribute("data-error");
  }
  const box = $(tool === "scope" ? "#scopeError" : "#actionsError");
  if (box) { box.textContent = st.error || ""; box.hidden = !st.error; }
  // The menu closes when an item is chosen, so the overflow trigger is the control still on
  // screen while the tool works. It carries the same state, or the reader gets no feedback.
  const trigger = $("#toolsToggle");
  if (trigger) {
    const busyTool = ["scope", "actions"].find(t => toolState[t].busy);
    trigger.setAttribute("aria-busy", String(!!busyTool));
    // The trigger keeps its own label and its own width: it reports busy, it does not become
    // the tool's name, so the row does not jump and the button stays recognisable.
    if (busyTool) trigger.dataset.busyLabel = toolState[busyTool].label; else delete trigger.dataset.busyLabel;
    const err = toolState.scope.error || toolState.actions.error;
    if (err) trigger.setAttribute("data-error", err); else trigger.removeAttribute("data-error");
  }
  return st;
}

function toolTrigger(chipSel, itemSel){
  const chip=$(chipSel), item=$(itemSel);
  if (chip && chip.getClientRects().length) return chip;
  if (item && item.getClientRects().length) return item;
  return chip || item;
}

function focusBack(...candidates) {
  /* Return focus to the first visible candidate: the chip row collapses into
     the overflow menu on small screens, so the original trigger may be hidden. */
  for (const n of candidates) if (n && n.isConnected && n !== document.body && n.getClientRects().length) { n.focus(); return; }
}
async function scopeDialog() {
 const origin=document.activeElement,trigger=toolTrigger("#scopeBtn","#toolsScope");if(toolState.scope.busy)return;const original=trigger.textContent,originalMinWidth=trigger.style.minWidth;trigger.style.minWidth=trigger.getBoundingClientRect().width+"px";setToolState("scope",{busy:true,label:"Loading...",error:""});
 try {
  const availableRows=await api("/api/scopes"),rows=S.temp?availableRows.filter(row=>row.source!=="uploads"):availableRows;const dialog=el("dialog",{class:"reading-dialog scope-dialog","aria-label":"Choose source scope"});
  dialog.append(el("header",{class:"reading-head"},el("h2",{text:"Choose source scope"})));
  const options=el("div",{class:"scope-options"});
  options.append(el("button",{class:"scope-add-sources",type:"button",onclick:()=>{dialog.close();setTimeout(()=>uploadDialog(),0)}},"Add files or web page"));
  for (const row of rows) {
   const choose=(doc)=>{S.scope={source:row.source,...(doc?{document:doc.name||doc,...(doc.id?{id:doc.id}:{})}:{})};scopeChip();dialog.close()};
   options.append(el("button",{class:"chip",onclick:()=>choose()},"Collection: "+row.label));
   row.documents.forEach(doc=>{const name=doc.name||doc,key=doc.id||doc;options.append(el("button",{class:"chip",onclick:()=>choose(doc)},name+(row.details&&row.details[key]?" \u00b7 "+row.details[key]:"")))});
  }
  if (S.temp) options.append(el("p",{class:"scope-note",text:"Saved uploads stay out of temporary chats. Add sources are saved to your workspace and are available in saved chats."}));
  else if (rows.some(row=>row.source==="uploads")) options.append(el("p",{class:"scope-note",text:"My uploads are ready to search. Pick the collection or one document to search only that, or Done to search everything including uploads."}));
  if (!rows.length) options.append(el("p",{class:"scope-empty",role:"status",text:"No configured sources"}));
  dialog.append(options,el("footer",{},el("button",{class:"reading-done",onclick:()=>dialog.close()},"Done")));
  dialog.addEventListener("close",()=>{
    dialog.remove();
    const toolsToggle=$("#toolsToggle"), scopeItem=$("#toolsScope");
    if(origin===toolsToggle&&toolsToggle&&scopeItem){
      if(toolsToggle.getAttribute("aria-expanded")!=="true")toolsToggle.click();
      scopeItem.focus({preventScroll:true});
      return;
    }
    focusBack(trigger,origin,$("#toolsScope"),toolsToggle,$("#q"));
  });document.body.append(dialog);dialog.showModal();
 } catch(e){setToolState("scope",{error:"Could not load sources: "+e.message+". Try Source scope again."})}finally{setToolState("scope",{busy:false,label:""});trigger.textContent=original;trigger.style.minWidth=originalMinWidth}
}
async function loadSuggestions() {
  if (PREVIEW) return;
  try { S.suggestions = await api("/api/suggestions", {temporary: S.temp}); if (!S.turns.length) drawThread(); }
  catch (_) { /* Configured examples remain usable if budget/provider is unavailable. */ }
}
function recentQuestions() {
  if (S.temp || !S.suggestions || !S.suggestions.recent.length) return null;
  const starters=TV("txt_examples")?TV("txt_examples").split("\n"):S.suggestions.questions;
  const shown=new Set(starters.map(x=>x.trim().toLocaleLowerCase()));
  const recent=S.suggestions.recent.filter(x=>!shown.has(x.trim().toLocaleLowerCase()));
  if(!recent.length)return null;
  return el("div", {class:"recent-questions"}, el("p", {class:"fu-label",text:"Your recent questions"}),
    el("div",{class:"ex"}, recent.map(x=>el("button",{onclick:()=>{$("#q").value=x;send();}},x))));
}
function gettingStarted() {
  if (PREVIEW || S.temp) return null;
  const cards = [
    ["1", "How do I ask my first question?", "Use a sample below, or type a question about your documents.", () => { $("#q").focus(); }],
    ["2", "How do I add my documents?", "Upload a PDF or text file, then ask about it.", uploadDialog],
    ["3", "How do I choose what to search?", "Limit the next answer to one collection or document.", scopeDialog],
    ["4", "How do I change the reading view?", "Choose your text size and answer width.", () => $("#readingBtn").click()],
  ];
  if (!S.cfg.configuration_readonly && document.querySelector('.common-nav a[href="/settings.html"]')) cards.push(
    ["5", "How do I connect an AI model?", "Demo is offline. Choose a provider and test it in Configuration.", () => { location.href=(window.CC_APP_BASE||"") + "/settings.html#sec-model"; }]);
  cards.push([String(cards.length+1), "How do I try an action?", "Preview a local note action. Nothing is saved until you confirm.", () => $("#actionsBtn").click()]);
  const box = el("section", {class:"getting-started", "aria-label":"Getting started"}, el("h2", {text:"Start here"}),
    el("p", {class:"getting-started-note",text:S.cfg.provider.type === "mock" ? "You're in offline Demo. Try the app first, then connect an AI model when you're ready." : "Follow these steps at your own pace. Your existing documents and chats stay unchanged."}));
  box.append(el("div", {class:"start-grid"}, cards.map(([n,title,detail,action]) => el("button", {class:"start-card",onclick:action},
    el("span", {class:"start-number",text:n}), el("span", {},el("b", {text:title}),el("small", {text:detail}))))));
  box.append(el("p", {class:"getting-started-note",text:"After an answer: click [1] to check its source. Use the download button to export your chat."}));
  return box;
}
function temporaryScene(){const n=el("div");n.innerHTML='<div class="temp-concept"><div class="ephemeral-scene" aria-hidden="true"><svg viewBox="0 0 540 230"><ellipse cx="270" cy="190" rx="165" ry="15" fill="#e5dfeb"/><g class="bubble bubble-one"><rect x="100" y="57" width="144" height="73" rx="18" fill="var(--soft)"/><path d="m126 130-13 15v-26"/><path d="M123 80h88M123 98h65" class="ink-line"/></g><g class="bubble bubble-two"><rect x="285" y="98" width="145" height="65" rx="18" fill="#e7edf0"/><path d="m399 163 12 14v-24"/><path d="M307 119h96M307 136h73" class="ink-line"/></g><g class="clock-loop"><circle cx="278" cy="65" r="29" fill="#fffdf7"/><path d="M278 47v19l12 7"/><path d="M250 63a28 28 0 0 1 47-19m-5-11 5 11-12-1"/></g><g class="paper-drift"><path d="M75 125h29l10 10v44H75zM104 125v10h10" fill="#fffdf7"/><path d="M83 145h23M83 154h18"/></g></svg><span class="scene-caption">Here for the conversation. Gone from your history.</span></div><span class="temp-eyebrow">A LITTLE LESS PERMANENT</span><h1>Temporary chat</h1><p>This conversation is not saved.<br>Your profile and uploaded sources stay out of it.</p><button type="button">Back to saved chats ↗</button></div>';n.querySelector("button").addEventListener("click",()=>document.querySelector("#tempPill").click());return n.firstChild;}
function playgroundLanding(a, exs) {
  const scene=el("div",{class:"playground-scene","aria-hidden":"true"});
  const custom=TV("logo"), emoji=TV("emoji_hero")||TV("emoji_bot");
  if(!custom&&!emoji){
  scene.innerHTML="<svg class=\"doc-scene\" viewBox=\"0 0 220 180\"><g class=\"doc-left\"><rect x=\"38\" y=\"37\" width=\"90\" height=\"115\" rx=\"13\" fill=\"#fffdf7\" stroke=\"#b9cbb8\"/><text x=\"54\" y=\"65\" fill=\"#173f35\">[1]</text><path d=\"M54 80h57M54 93h49M54 106h35\" stroke=\"#d3dfcc\" stroke-width=\"4\" stroke-linecap=\"round\"/></g><g class=\"doc-right\"><rect x=\"98\" y=\"22\" width=\"90\" height=\"115\" rx=\"13\" fill=\"#fffdf7\" stroke=\"#b9cbb8\"/><text x=\"114\" y=\"50\" fill=\"#173f35\">[2]</text><path d=\"M114 65h57M114 78h49M114 91h35\" stroke=\"#d3dfcc\" stroke-width=\"4\" stroke-linecap=\"round\"/></g></svg>";
  }
  if(custom)scene.prepend(el("img",{class:"playground-logo",src:custom,alt:""}));
  else if(emoji)scene.prepend(CCEmoji.node(emoji,TV((TV("emoji_hero")?"emoji_hero":"emoji_bot")+"_animated"),"",["calm","none"].includes(TV("motion"))));
  const actions=[
    ["up","Add documents","Upload your files",uploadDialog],
    ["search","Choose sources","Select existing sources",scopeDialog],
    ["reading","Reading view","Text size and width",()=>$("#readingBtn").click()]
  ];
  if(document.querySelector('.common-nav a[href="/settings.html"]'))actions.push(["connect","Connect a model","Choose an AI provider",()=>{location.href=(window.CC_APP_BASE||"") + "/settings.html#sec-model"}]);
  return el("section",{class:"hero playground"},
    el("div",{class:"playground-intro"},el("div",{class:"rise"},
      el("div",{class:"kicker","aria-hidden":"true"},document.createTextNode("Grounded in cited sources")),
      el("h1",{text:TV("txt_title")||((a.title==="Chatify")?"Ask the documents, get the receipts.":a.title)}),el("p",{class:"lede",text:TV("txt_tagline")||((a.title==="Chatify")?"Answers grounded in the sources you choose, with the passages shown so you can check them.":a.tagline)})),scene),
    exs.length?el("div",{class:"rise",style:"--rise-order:1"},el("h2",{class:"playground-label",text:"Follow your curiosity"}),
      el("div",{class:"playground-questions"},exs.map((x,i)=>el("button",{class:"playground-question",style:"--question-order:"+i,onclick:()=>{$("#q").value=x;send()}},el("span",{text:x}),el("b",{"aria-hidden":"true",text:"↗"}))))):null,
    el("div",{class:"rise",style:"--rise-order:2"},el("h2",{class:"playground-label shortcut-label",text:"Chat tools"}),el("div",{class:"playground-actions"},actions.map(([icon,title,detail,action])=>el("button",{class:"playground-action",onclick:action},el("em",{"aria-hidden":"true"},svg(icon)),el("b",{text:title}),el("small",{text:detail}))))),
    el("p",{class:"playground-quiet",text:S.cfg.provider.type==="mock"?"Demo uses built-in answers. No model or paid calls.":"Answers use your configured sources and model."}));
}
function heroView() {
  if(S.temp&&!PREVIEW)return temporaryScene();
  const a = S.cfg.app;
  const he = TV("emoji_hero") || TV("emoji_bot"), exs = TV("txt_examples") ? TV("txt_examples").split("\n").map((x) => x.trim()).filter(Boolean).slice(0, 8) : (S.suggestions ? S.suggestions.questions : a.examples);
  if(!PREVIEW)return playgroundLanding(a,exs);
  return el("div", { class: "hero" + (PREVIEW ? " mini" : "") }, TV("logo") ? el("img", { class: "hero-logo", src: TV("logo"), alt: "" }) : el("div", { class: "av bot" + (he ? " emo emo-"+TV((TV("emoji_hero")?"emoji_hero":"emoji_bot")+"_motion") : ""), },he?CCEmoji.node(he,TV((TV("emoji_hero")?"emoji_hero":"emoji_bot")+"_animated"),"",["calm","none"].includes(TV("motion"))):document.createTextNode((TV("txt_title")||a.title||"AI").replace(/[^A-Za-z]/g,"").slice(0,2))), el("div", {}, el("h1", { text: S.temp ? "Temporary chat" : TV("txt_title") || a.title }), el("p", { text: S.temp ? "This chat is not saved. Your profile and uploaded sources are not used." : TV("txt_tagline") || a.tagline }),
    el("div", { class: "ex" }, exs.map((x) => el("button", { onclick: () => { $("#q").value = x; send(); } }, x))), gettingStarted()));
}
function chartCard() {
  const parts = [["Group A", 46, "var(--brand)"], ["Group B", 31, "var(--lime)"], ["Group C", 23, "var(--mut)"]];
  let off = 0; const C = 2 * Math.PI * 15.9155;
  const ring = parts.map(([n, v, c]) => { const e = '<circle r="15.9155" cx="21" cy="21" fill="none" stroke="' + c + '" stroke-width="6" stroke-dasharray="' + (v * C / 100) + ' ' + C + '" stroke-dashoffset="' + (-off * C / 100) + '" transform="rotate(-90 21 21)"></circle>'; off += v; return e; }).join("");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", "0 0 42 42"); svg.setAttribute("class", "donut"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", "Sample chart: groups of documents"); svg.innerHTML = ring;
  return el("div", { class: "chartcard" }, el("b", { text: "Sample chart: groups of documents" }), el("div", { class: "chartrow" }, svg, el("ul", {}, parts.map(([n, v, c]) => el("li", {}, el("i", { style: "background:" + c }), n + " " + v + "%")))));
}
function composerSwap() {
  const s = $("#send"), m = $("#mic"); if (!s || !m) return;
  const sr = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
  if (!sr) { s.hidden = false; return; }
  if (S.busy) { s.hidden = false; m.hidden = true; return; }
  if (m.getAttribute("aria-pressed") === "true") { m.hidden = false; s.hidden = true; return; }
  const has = !!(($("#q") || {}).value || "").trim();
  s.hidden = !has; m.hidden = has;
}
function rdy() { const q = $("#q"), s = $("#send"); if (!q || !s) return; const on = !!q.value.trim(); s.disabled = !S.busy && !on; s.classList.toggle("idle", s.disabled); if (S.busy) return; if (on && !s.classList.contains("on")) { s.classList.add("ready"); setTimeout(() => s.classList.remove("ready"), 200); } s.classList.toggle("on", on); composerSwap(); }
function pinFollowing(th) {
  // Pin the reader to the bottom of a live answer. The assignment below uses the
  // scrollHeight at this instant, so anything that grows after it (re-wrapping, a
  // citation marker joining into one run, the thinking collapse) is height the pin
  // never saw and the reader sits short by that much. Re-check on the next frame
  // while still following, so one large update lands pinned too, not just a stream
  // of small ones.
  th.scrollTop = th.scrollHeight;
  requestAnimationFrame(() => {
    if (th.scrollHeight - th.scrollTop - th.clientHeight < 100) th.scrollTop = th.scrollHeight;
  });
}

function syncLatest() {
  const th = $("#thread"), jump = $("#jump"); if (!th || !jump) return;
  jump.style.bottom = ($(".composer")?.offsetHeight || 96) + 16 + "px";
  const away = th.scrollHeight - th.scrollTop - th.clientHeight > 100;
  th.classList.toggle("reading-earlier", away);
  if (!away) jump.dataset.reply = "";
  const ready = jump.dataset.reply === "ready";
  const incomplete = jump.dataset.reply === "output_limit";
  const showJump = away && !th.querySelector(".hero");
  jump.classList.toggle("show", showJump); jump.tabIndex = showJump ? 0 : -1;
  jump.setAttribute("aria-label", incomplete ? "Incomplete answer. Scroll to latest" : ready ? "Reply ready. Scroll to latest" : "Scroll to latest");
  jump.title = jump.getAttribute("aria-label");
  jump.classList.toggle("reply-ready", ready);
  jump.replaceChildren(svg("down"), ...(ready || incomplete ? [el("span", {text:incomplete ? "Incomplete answer" : "Reply ready"})] : []));
}
function anchorLatestAnswer() {
  // A long completed answer should land at its start, not at Evidence/Related.
  // Short answers already fit above the bottom anchor and are left alone.
  const th = $("#thread"), rows = th.querySelectorAll(".row.u"), row = rows[rows.length - 1];
  if (!row) return;
  const threadBox = th.getBoundingClientRect(), rowBox = row.getBoundingClientRect();
  // A short answer still fits with its provenance row and sources, so a reader who was
  // following the stream stays at the bottom of it; the blocks under the answer are added
  // after the last token and would otherwise leave the thread a block short of the end.
  if (rowBox.top >= threadBox.top) { th.scrollTop = th.scrollHeight; syncLatest(); return; }
  th.scrollTop += rowBox.top - threadBox.top - 12;
  if (th.scrollHeight - th.scrollTop - th.clientHeight > 100) $("#jump").dataset.reply = "ready";
  syncLatest();
}
function drawThread(resetScroll = false) {
  const th = $("#thread"), priorScroll = th.scrollTop, keep = !resetScroll && th.scrollHeight - th.scrollTop - th.clientHeight > 100; th.replaceChildren();
  const lastIncomplete = S.turns.at(-1)?.model_status === "output_limit";
  if (!S.busy && lastIncomplete) { const status=$("#pipelineStatus"); status.dataset.state="incomplete"; status.textContent="Incomplete answer: output limit reached"; status.hidden=false; }
  else if (!S.busy && $("#pipelineStatus").dataset.state === "incomplete") $("#pipelineStatus").hidden=true;
  const w = el("div", { class: "wrap" });
  if (!S.turns.length) {
    const a = S.cfg.app;
    const he = TV("emoji_hero") || TV("emoji_bot"), exs = TV("txt_examples") ? TV("txt_examples").split("\n").map((x) => x.trim()).filter(Boolean).slice(0, 8) : (S.suggestions ? S.suggestions.questions : a.examples);
    w.append(heroView()); const recent = recentQuestions(); if (recent) w.append(recent);
  } else { if (PREVIEW) w.append(heroView()); S.turns.forEach((t, i) => w.append(...turnView(t, S.turns[i - 1]))); if (PREVIEW) w.append(chartCard()); }
  { const rows = [...w.querySelectorAll(".row")], same = th.dataset.chat === String(S.chat), prev = same ? +th.dataset.n || 0 : 0; rows.forEach((r, i) => { if (i >= prev) r.classList.add("fresh"); }); th.dataset.chat = String(S.chat); th.dataset.n = rows.length; }
  th.append(w); if (S.gone) { th.classList.add("chat-gone"); const goneTarget = w.querySelector(".chat-gone-note") ? null : w; if (goneTarget) { goneTarget.prepend(chatGoneNote()); priorScroll = 0; keep = false; } } th.scrollTop = S.gone && th.querySelector(".chat-gone-note") ? 0 : (PREVIEW || !S.turns.length ? 0 : (keep ? priorScroll : th.scrollHeight));
  $("#pills").replaceChildren(); syncLatest();
}

function activateHistory(e,open){if(e.target!==e.currentTarget)return;if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}}
function dayLabel(ts) {
  const d = new Date(ts * 1000), n = new Date(), day = 86400000, start = new Date(n.getFullYear(), n.getMonth(), n.getDate()).getTime();
  if (d.getTime() >= start) return "Today"; if (d.getTime() >= start - day) return "Yesterday"; if (d.getTime() >= start - 7 * day) return "This week"; return "Earlier";
}
function otherSessionSeen(){ try { return localStorage.getItem("cc_other_session") === "1"; } catch (e) { return false; } }
function historyEmpty(text,search=false){
  // Custom app themes keep their existing stationary, text-only history states.
  if(document.documentElement.dataset.chatifyShell!=="true")return el("div",{class:"empty",text});
  const art=el("span",{class:"history-empty-art","aria-hidden":"true"});
  art.innerHTML=search?'<svg viewBox="0 0 88 64" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M17 12h35v40H17zM25 23h19M25 31h12"/><g><circle cx="55" cy="35" r="13"/><path d="m64 45 10 10"/></g></svg>':'<svg viewBox="0 0 88 64" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M13 12h42v29H31l-10 9v-9h-8z"/><g><path d="M40 29h34v25h-8v7l-9-7H40z" fill="var(--paper)"/><path d="M49 39h16M49 45h10"/></g><path d="M22 23h23M22 29h14"/></svg>';
  return el("div",{class:"empty history-empty"},art,el("span",{text}));
}
let historySkeletonTimer=0,historyShimmerTimer=0;
async function loadList() {
  const seq = (loadList.seq = (loadList.seq || 0) + 1); const list = $("#list"), tab = S.tab, query = $("#search").value.trim();if(list.querySelector(".history-state")?.contains(document.activeElement))$("#search").focus();
  clearTimeout(historySkeletonTimer);clearTimeout(historyShimmerTimer);list.querySelector(".history-skeleton")?.remove();list.setAttribute("aria-busy","true");list.querySelector(".history-state")?.remove();list.querySelector(".empty")?.remove();
  const state=el("div",{class:"history-state",role:"status",text:"Loading history..."});if(list.querySelector(".item"))list.append(state);else list.prepend(state);
  if(!list.querySelector(".item")){historySkeletonTimer=setTimeout(()=>{if(seq!==loadList.seq)return;const skeleton=el("div",{class:"history-skeleton","aria-hidden":"true"});for(let i=0;i<3;i++)skeleton.append(el("div",{class:"history-skeleton-row"},el("span"),el("span")));state.append(skeleton);historyShimmerTimer=setTimeout(()=>{if(seq===loadList.seq)skeleton.classList.add("slow")},750)},250)}
  try {
    if (tab === "chats") {
      const rows = await api("/api/chats?q=" + encodeURIComponent($("#search").value)); if (seq !== loadList.seq) return;delete list.dataset.topicsSignature;const missingVisible = !query && !S.temp && !S.gone && S.chat && S.turns.length && !rows.some(c=>c.id===S.chat);const signature=JSON.stringify([tab,query,rows,missingVisible ? S.chat : ""]);if(list.dataset.chatsSignature===signature&&list.querySelectorAll(".item").length===rows.length){const items=list.querySelectorAll(".item");rows.forEach((c,i)=>{items[i].classList.toggle("on",c.id===S.chat);if(c.id===S.chat)items[i].setAttribute("aria-current","true");else items[i].removeAttribute("aria-current")});return}list.dataset.chatsSignature=signature;list.replaceChildren();
      if (missingVisible) list.append(el("div",{class:"history-missing",role:"status"},el("span",{text:"The open chat isn't in your saved list, so it can't be continued or exported. Your unsent text stays in the composer."}),el("button",{type:"button",class:"history-retry",text:"Start a new chat",onclick:()=>newChat()})));
      if (!rows.length) list.append(historyEmpty(query ? "No chats match your search. Try another word or clear the search." : (otherSessionSeen() ? "Your chats from an earlier session are not listed in this browser. Open this app in the browser that created them, or start a new chat." : "Your conversations will appear here. Ask a question to start."),!!query));
      let lastGroup = "";
      const cnt = {}; rows.forEach((c) => { cnt[c.title] = (cnt[c.title] || 0) + 1; });
      rows.forEach((c) => { const g = c.pinned ? "Pinned" : dayLabel(c.created); if (g !== lastGroup) { list.append(el("div", { class: "group", text: g })); lastGroup = g; } list.append(el("div", { class: "item" + (c.id === S.chat ? " on" : ""), title: c.title, "aria-current":c.id===S.chat?"true":"false", role:"button",tabindex:"0","aria-label":"Open chat: "+c.title,onkeydown:e=>activateHistory(e,()=>openChat(c.id)), onclick: () => openChat(c.id) },
        el("span", { class: "t", text: c.title }), el("span", { class: "tm", text: new Date(c.created * 1000).toLocaleDateString([], { month: "short", day: "numeric" }) + " · " + new Date(c.created * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) }), c.pinned ? el("span", { class: "pinned", title: "Pinned" }, svg("pin")) : null,
        el("span", { class: "acts" },
          el("button", { class: "history-more", title: "Chat actions", "aria-label": "Chat actions for " + c.title, "aria-haspopup": "menu", "aria-expanded": "false", onclick: e => { e.stopPropagation(); openHistoryMenu(e.currentTarget, c); } }, svg("more"))))); });
    } else {
      const allRows = await api("/api/topics"); if (seq !== loadList.seq) return;const q=query.toLowerCase();const rows=q?allRows.filter(t=>(t.title+" "+(t.summary||"")).toLowerCase().includes(q)):allRows;delete list.dataset.chatsSignature;const signature=JSON.stringify([tab,query,rows]);if(list.dataset.topicsSignature===signature&&list.querySelectorAll(".item").length===rows.length){const items=list.querySelectorAll(".item");rows.forEach((t,i)=>{items[i].classList.toggle("on",t.id===S.topic);items[i].setAttribute("aria-current",String(t.id===S.topic))});return}list.dataset.topicsSignature=signature;list.replaceChildren();
      if (!rows.length) list.append(historyEmpty(query ? "No topics match your search. Try another word or clear the search." : "Conversations appear after your first question.",!!query));
      rows.forEach((t) => list.append(el("div", { class: "item" + (t.id === S.topic ? " on" : ""), role:"button",tabindex:"0","aria-current":t.id===S.topic?"true":"false","aria-label":"Open conversation: "+t.title,onkeydown:e=>activateHistory(e,()=>openTopic(t.id,t.title)),onclick: () => openTopic(t.id,t.title) },
        el("span", { class: "t" }, t.title, el("span", { class: "sub", text: (t.summary ? t.summary.slice(0, 70) : !t.turns ? "No questions yet" : t.turns + " question" + (t.turns === 1 ? "" : "s")) + (t.created ? " \u00b7 " + new Date(t.created * 1000).toLocaleDateString([], { month: "short", day: "numeric" }) + " " + new Date(t.created * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "") })),
        el("span", { class: "acts" }, el("button", { title: "Rename", "aria-label": "Rename " + t.title, onclick: e => { e.stopPropagation(); renameDialog(t, true); } }, svg("edit"))))));
    }
  } catch (e) { if(seq!==loadList.seq)return;clearTimeout(historySkeletonTimer);clearTimeout(historyShimmerTimer);state.replaceChildren(el("span",{text:"History could not load. " + e.message}),el("button",{type:"button",class:"history-retry",text:"Try again",onclick:e=>{e.stopPropagation();loadList()}})); }
  finally {if(seq===loadList.seq){clearTimeout(historySkeletonTimer);clearTimeout(historyShimmerTimer);list.removeAttribute("aria-busy");if(state.textContent==="Loading history...")state.remove()}}
}

function closeHistoryMenu() {
  document.querySelectorAll(".history-menu").forEach((m) => m.remove());
  document.querySelectorAll('#list .history-more[aria-expanded="true"]').forEach((b) => b.setAttribute("aria-expanded", "false"));
}
// One menu instead of three row buttons: three 36px targets in a 250px sidebar
// covered the row's centre, so a click aimed at the row hit Pin instead of
// opening the chat. The actions keep their names inside the menu.
function openHistoryMenu(anchor, c) {
  if (document.querySelector(".history-menu")) { closeHistoryMenu(); return; }
  const menu = el("div", { class: "history-menu", role: "menu", "aria-label": "Chat actions for " + c.title });
  const item = (label, run, cls) => {
    const b = el("button", { type: "button", role: "menuitem", class: cls || "", text: label, onclick: async (e) => { e.stopPropagation(); await run(b); } });
    menu.append(b); return b;
  };
  item(c.pinned ? "Unpin" : "Pin", async () => { closeHistoryMenu(); await api("/api/pin", { chat: c.id, pinned: !c.pinned }); loadList(); });
  item("Rename", async () => { closeHistoryMenu(); renameDialog(c, false); });
  item("Delete", async (button) => {
    if (button.dataset.running === "true") return;
    const row = [...document.querySelectorAll("#list .item")].find((n) => n.getAttribute("aria-label") === "Open chat: " + c.title);
    if (row && row.nextElementSibling?.classList.contains("history-action-error")) row.nextElementSibling.remove();
    button.dataset.running = "true"; button.setAttribute("aria-busy", "true");
    const wasOpen = S.chat === c.id;
    try {
      await api("/api/delete", { chat: c.id });
      drafts.delete(c.id);
      closeHistoryMenu();
      if (wasOpen) newChat();
      await loadList();
      toast("Chat deleted.", "Undo", async () => { await api("/api/restore", { chat: c.id }); await loadList(); if (wasOpen) await openChat(c.id); });
    } catch (error) {
      // Keep the menu open on failure so the retry is one Enter away.
      if (row) row.after(el("div", { class: "history-action-error", role: "status", text: "Could not delete chat: " + error.message + ". Try Delete again." }));
    } finally { button.dataset.running = "false"; button.removeAttribute("aria-busy"); button.focus(); }
  }, "danger");
  document.body.append(menu);
  const r = anchor.getBoundingClientRect();
  menu.style.top = Math.min(innerHeight - menu.offsetHeight - 8, r.bottom + 6) + "px";
  menu.style.left = Math.max(8, Math.min(r.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 8)) + "px";
  anchor.setAttribute("aria-expanded", "true");
  const first = menu.querySelector("button"); if (first) first.focus();
  const onDoc = (e) => { if (!menu.contains(e.target) && !anchor.contains(e.target)) { closeHistoryMenu(); document.removeEventListener("click", onDoc, true); } };
  setTimeout(() => document.addEventListener("click", onDoc, true), 0);
  menu.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeHistoryMenu(); anchor.focus(); return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); const items = [...menu.querySelectorAll("button")];
      const i = items.indexOf(document.activeElement);
      const next = e.key === "ArrowDown" ? (i + 1) % items.length : (i - 1 + items.length) % items.length;
      items[next].focus();
    }
  });
}
function renameDialog(row, topic = false) {
  const title = topic ? "Rename conversation" : "Rename chat";
  const back = el("div", {class:"modal-back"}), input = el("input", {id:"renameTitle",value:row.title,maxlength:"140",required:"",type:"text",autocomplete:"off"});
  const status = el("p", {role:"status","aria-live":"polite",class:"rename-error"});
  const cancel = el("button", {type:"button",class:"btn-out",text:"Cancel"});
  const save = el("button", {type:"submit",class:"btn-out",text:"Save name"});
  const form = el("form", {class:"modal rename-dialog",role:"dialog","aria-label":title}, el("h2",{text:title}),el("label",{for:"renameTitle",text:"Name"}),input,status,el("div",{class:"modal-act"},cancel,save));
  let pending=false;
  const close=()=>{if(!pending)back.remove()};back.ccDismiss=close;cancel.onclick=close;
  form.onsubmit=async e=>{e.preventDefault();if(pending)return;const name=input.value.trim();if(!name){status.textContent="Enter a name.";input.focus();return}pending=true;save.disabled=cancel.disabled=true;status.textContent="Saving name...";
    try{await api(topic?"/api/rename-topic":"/api/rename",topic?{topic:row.id,title:name}:{chat:row.id,title:name});if((topic&&S.view==="topic"&&S.topic===row.id)||(!topic&&S.chat===row.id)){ $("#chatTitle").textContent=name;document.title=name+" - "+S.cfg.app.title;}await loadList();back.remove();toast("Name saved.")}
    catch(error){status.textContent="Could not save name: "+error.message+". Try again.";input.focus()}
    finally{pending=false;save.disabled=cancel.disabled=false}
  };back.append(form);mountModal(back);input.focus();input.select();
}

// An unsent question belongs to the chat it was typed in. Switching between two saved
// chats used to carry the draft across: a draft typed in one showed up in another with
// no warning (19 Dec review, SpaceChat draft switching). Only that switch is isolated;
// carrying a question into a new chat, a topic or out of a temporary chat stays as it was.
const drafts = new Map();
function stashDraft() {
  const value = $("#q").value;
  if (S.chat && value.trim()) drafts.set(S.chat, value); else if (S.chat) drafts.delete(S.chat);
}
function restoreDraft() {
  const value = drafts.get(S.chat) || "";
  if ($("#q").value !== value) {
    const q = $("#q");
    q.value = value;
    if (value) { q.setSelectionRange(0, 0); q.scrollTop = 0; }
    autosize(); rdy();
  }
}
async function openChat(id) {
  if (!(await confirmTemporaryExit())) return;
  const fromSavedChat = !!S.chat && !S.temp;
  if (fromSavedChat) stashDraft();
  let turns, title;
  try {
    // Fetch before mutating state: a chat that no longer resolves for this
    // session must not strand the visible thread under a dead chat id.
    turns = await api("/api/turns?chat=" + id);
    title = (await api("/api/chats")).find((c) => c.id === id)?.title || "Chat";
  } catch (e) {
    loadList();
    // A chat that exists under another browser's visitor id is not a lost chat.
    // Say what happened and where it opens, instead of "Chat not found".
    if (/another browser session/i.test(String(e.message || ""))) {
      // Remember it on this browser only: the empty list below must not read as
      // "you never made anything" once this session has met a chat it cannot open.
      try { localStorage.setItem("cc_other_session", "1"); } catch (err) {}
      loadList();
      toast(e.message, "Start a new chat", async () => { await newChat(); });
      return;
    }
    toast(chatMissing(e) ? "That chat is no longer available in this session. The chat on screen is unchanged." : "Could not open that chat: " + e.message, "Start a new chat", async () => { await newChat(); });
    return;
  }
  $("#jump").dataset.reply = "";
  S.view = "chat";
  setTemp(false);
  S.gone = false;
  S.chat = id; S.newTopic = false;
  S.scope = null; if (S.sources) S.sources.clear(); if (typeof scopeChip === "function") scopeChip(); document.querySelectorAll?.(".pills .pill").forEach((p) => { p.style.opacity = 1; });
  S.turns = turns;
  try { S.ratings = await api("/api/ratings?chat=" + id); } catch (e) { S.ratings = {}; }
  S.topic = S.turns.length ? S.turns[S.turns.length - 1].topic : null;
  $("#chatTitle").textContent = title;
  document.title = $("#chatTitle").textContent + " - " + S.cfg.app.title;
  $("#app").classList.remove("menu-open"); resetSources(); drawThread(true); loadList(); if (fromSavedChat) restoreDraft(); $("#q").focus();
}
async function openTopic(id, title) {
  if (!(await confirmTemporaryExit())) return;
  let turns;
  try { turns = await api("/api/topic-turns?topic=" + id); }
  catch (e) {
    loadList();
    toast(chatMissing(e) ? "That conversation is no longer available in this session. The chat on screen is unchanged." : "Could not open that conversation: " + e.message, "Start a new chat", async () => { await newChat(); });
    return;
  }
  $("#jump").dataset.reply = "";
  S.view = "topic";
  setTemp(false);
  S.gone = false;
  S.topic = id; S.newTopic = false;
  S.scope = null; if (S.sources) S.sources.clear(); if (typeof scopeChip === "function") scopeChip(); document.querySelectorAll?.(".pills .pill").forEach((p) => { p.style.opacity = 1; });
  S.turns = turns;
  S.chat = S.turns.length ? S.turns[S.turns.length - 1].chat : null;
  $("#chatTitle").textContent = title || "Conversation"; document.title = $("#chatTitle").textContent + " - " + (S.cfg?.app?.title || "Chatify"); $("#app").classList.remove("menu-open"); resetSources(); drawThread(true); loadList(); $("#q").focus();
}
async function newChat() { if (!(await confirmTemporaryExit())) return; S.view = "chat"; setTemp(false); loadSuggestions(); S.gone = false; S.chat = null; S.topic = null; S.newTopic = false; S.turns = []; S.scope = null; if (S.sources) S.sources.clear(); if (typeof scopeChip === "function") scopeChip(); document.querySelectorAll?.(".pills .pill").forEach((p) => { p.style.opacity = 1; }); $("#chatTitle").textContent = "New chat"; $("#app").classList.remove("menu-open"); resetSources(); drawThread(); loadList(); $("#q").focus(); }

let aborter = null;
const FAILED_QUESTION_KEY = "cc_failed_question_v1";
function rememberFailedQuestion(question, error) {
  try { sessionStorage.setItem(FAILED_QUESTION_KEY, JSON.stringify({ question, error: String(error || "The request did not finish.").slice(0, 240), savedAt: Date.now() })); } catch (_) {}
}
function clearFailedQuestion() { try { sessionStorage.removeItem(FAILED_QUESTION_KEY); } catch (_) {} }
function restoreFailedQuestion() {
  let saved;
  try { saved = JSON.parse(sessionStorage.getItem(FAILED_QUESTION_KEY) || "null"); } catch (_) { clearFailedQuestion(); return; }
  if (!saved || typeof saved.question !== "string" || !saved.question.trim()) return;
  const question = saved.question.trim(), input = $("#q"), thread = $("#thread"), target = thread?.querySelector(".wrap") || thread;
  if (!input || !target) return;
  if (!input.value.trim()) { input.value = question; autosize(); rdy(); }
  if (target.querySelector(".failed-question-recovery")) return;
  const box = el("div", { class: "failed-question-recovery", role: "status" });
  box.append(el("p", { text: "Your last question did not finish, so no saved answer is available. The question is restored in the composer." }));
  if (saved.error) box.append(el("p", { class: "failed-question-detail", text: "Last attempt: " + saved.error }));
  const actions = el("div", { class: "failed-question-actions" });
  actions.append(el("button", { type: "button", class: "chip", text: "Retry question", onclick: async () => {
    if (input.value.trim() && input.value.trim() !== question) return toast("Your current draft is different. Clear it before retrying the restored question.");
    input.value = question; autosize(); clearFailedQuestion(); await send();
  }}));
  actions.append(el("button", { type: "button", class: "chip", text: "Dismiss", onclick: () => { clearFailedQuestion(); box.remove(); }}));
  box.append(actions); target.append(box);
}
async function stream(body, onEvent) {
  aborter = new AbortController();
  const h = { "Content-Type": "application/json" };
  if (S.token) h.Authorization = "Bearer " + S.token;
  const r = await fetch("/api/ask-stream", { method: "POST", headers: h, body: JSON.stringify(body), signal: aborter.signal });
  if (!r.ok) { const d = await r.json().catch(() => ({})); if (r.status === 429 && !d.error) throw new Error("This demo has reached its question limit for today. Try again tomorrow, or run your own copy."); throw new Error(d.error || ("The app returned an error (HTTP " + r.status + ")")); }
  const reader = r.body.getReader(), dec = new TextDecoder(); let buf = "";
  for (;;) {
    const { value, done } = await reader.read(); if (done) break;
    buf += dec.decode(value, { stream: true });
    let i; while ((i = buf.indexOf("\n")) >= 0) { const line = buf.slice(0, i).trim(); buf = buf.slice(i + 1); if (line) { let ev; try { ev = JSON.parse(line); } catch (e) { continue; } onEvent(ev); } }
  }
}
async function send() {
  if (PREVIEW) {
    const inp = $("#q"), text = inp.value.trim(); if (!text || S.busy) return;
    inp.value = ""; autosize(); rdy();
    ($("#thread .wrap") || $("#thread")).querySelector(".hero")?.remove();
    S.turns.push({ id: "p" + (S.turns.length + 1), chat: "p", question: text, answer: "This is a sample answer with a source citation [1].\n\nAdjust the appearance on the left to see it here. This preview does not contact your model or sources.", evidence: [{ n: 1, title: "Sample source for visual preview", text: "Preview sample only, not a retrieved document." }], ledger: [], seconds: 0 });
    drawThread();
    const t = $("#thread"); if (t) t.scrollTop = t.scrollHeight;
    return;
  }
  const q = $("#q").value.trim(); if (!q || S.busy) return;
  if (!S.temp) clearFailedQuestion();
  // A previous action toast (for example a stopped request's Retry or a newly
  // created branch) becomes misleading once a fresh request is actually sent.
  $(".toast")?.dismissNotice?.();
  const sentChat = S.chat; // the chat this question is against, for a late "not found"
  const status = $("#pipelineStatus"); status.hidden = true; status.dataset.state="working"; status.textContent = "Preparing your answer";
  resetSources();
  S.busy = true; clearTimeout(simTimer); $("#similar").replaceChildren(); sendIcon("stop", "Stop"); composerSwap(); $("#q").style.setProperty("min-block-size",$("#q").offsetHeight+"px","important"); $("#q").value = ""; autosize(); if (S.chat) drafts.delete(S.chat); S.lastQ = q;
  const w = $("#thread .wrap") || $("#thread");
  w.querySelector(".hero")?.remove();
  const live = el("div", { class: "a", id: "live" });
  const thinkSpin = el("span", { class: "cc-spin", "aria-hidden": "true" });
  thinkSpin.innerHTML = '<svg viewBox="0 0 88 88"><circle class="cc-spin-track" cx="44" cy="44" r="38"/><circle class="cc-spin-head" cx="44" cy="44" r="38"/></svg>';
  const skel = el("div", { class: "answer-sk", "aria-hidden": "true" }, el("span"), el("span"), el("span"));
  live.append(skel);
  w.querySelector(".recent-questions")?.remove();
  const waitNote = el("span", { class: "tt wait-note", id: "waitNote", text: "Answers can take 10-40 seconds. Use Stop in the composer to cancel." });
  w.append(el("div", { class: "row u user-arrive" }, el("div", { class: "bubble ub", text: q })), el("div", { class: "think", id: "think" }, thinkSpin, el("span", { class: "tt", id: "thinkTxt", text: "Preparing your answer" }), waitNote), live);
  const waitStarted = Date.now();
  const waitTimer = setInterval(() => { const n = $("#waitNote"); if (!n) { clearInterval(waitTimer); return; } const secs = Math.round((Date.now() - waitStarted) / 1000); if (secs >= 8) n.textContent = "Still working (" + secs + "s). Answers can take 10-40 seconds; use Stop in the composer to cancel."; }, 1000);
  const th = $("#thread"); $("#jump").dataset.reply = ""; resetSources(); th.scrollTop = th.scrollHeight; syncLatest();
  let text = "", result = null, err = null, limitMsg = null;
  const previewOnce = !!S.previewOnce; S.previewOnce = false;
  try {
    await stream({ preview_only: previewOnce, scope: S.scope, chat: S.temp ? null : S.chat, question: q, style: $("#style").value, topic: S.topic, new_topic: S.newTopic, sources: S.sources.size ? [...S.sources] : null, temporary: S.temp, history: S.temp ? S.turns.slice(-200).map((t) => ({ question: t.question, answer: t.answer })) : undefined, use_profile: S.useProfile && !S.temp }, (ev) => {
      if (ev.type === "progress") { status.textContent = ev.data.label; const tt = $("#thinkTxt"); if (tt) tt.textContent = ev.data.label; }
      else if (ev.type === "token") {
        const thinking = $("#think");
        if (thinking) {
          if (motionAllowed() && thinking.animate) {
            thinking.removeAttribute("id"); thinking.style.overflow = "hidden";
            const followCollapse = () => { if (th.scrollHeight - th.scrollTop - th.clientHeight < 100) th.scrollTop = th.scrollHeight; syncLatest(); };
            // Keep an already-following reader pinned as each collapse layout settles.
            // A reader more than 100px away keeps their position, including mid-collapse.
            const collapseResize = new ResizeObserver(followCollapse); collapseResize.observe(thinking);
            const fade = thinking.animate([{opacity:1,height:thinking.getBoundingClientRect().height+"px",padding:"4px 0"},{opacity:0,height:"0px",padding:"0px"}],{duration:120,easing:"ease-out"}); fade.onfinish = () => { collapseResize.disconnect(); const follow = th.scrollHeight - th.scrollTop - th.clientHeight < 100; thinking.remove(); if (follow) th.scrollTop = th.scrollHeight; syncLatest(); }; fade.oncancel = () => collapseResize.disconnect();
            live.classList.add("answer-arrive");
          } else thinking.remove();
        }
        text += ev.data; const follow = th.scrollHeight - th.scrollTop - th.clientHeight < 100; const rendered=renderAnswer(text, []); [...rendered.children].forEach(n=>n.classList.add("tk")); live.replaceChildren(...rendered.childNodes); if (follow) pinFollowing(th); syncLatest(); }
      else if (ev.type === "done") result = ev.data;
      else if (ev.type === "error") err = ev.data;
    });
  } catch (e) { err = e.name === "AbortError" ? "Stopped" : (e instanceof TypeError ? "Could not reach the app. Is it still running?" : e.message); }
  if (!result && !err) err = text ? "The answer was cut short" : "No answer came back";
  if (result) {
    if (!S.temp) clearFailedQuestion();
    if (!S.temp) { S.chat = result.chat; S.topic = result.topic; S.newTopic = false; }
    S.turns.push(result);
    if (S.turns.length === 1 && !S.temp) $("#chatTitle").textContent = chatTitleFrom(q);
  } else {
    // Temporary-chat questions are not retained across a reload, including
    // failed requests. Keep their text only in the live composer.
    if (!S.temp) rememberFailedQuestion(q, err);
    if (isChatGone(err) && markChatGone(sentChat)) { if (!$("#q").value.trim()) { $("#q").value=q; autosize(); } toast("This chat is no longer available in this browser. Your question is still in the box.", "New chat", () => newChat()); }
    else if (/disabled for this public preview|verified spending limit|daily limit reached|over the daily|question limit for today/i.test(err || "")) {
      // A limit is not the reader's mistake and it does not pass: keep it on screen
      // instead of a toast that fades. A first question in a fresh chat otherwise
      // leaves a send button that looks dead (2026-12-25, Paper Trail's 429).
      limitMsg = (err || "This demo has reached its limit.").replace(/[.?!]+$/, "") + ". Your question is fine - the limit is on the demo, not on what you asked.";
    }
    else toast((err || "Something went wrong").replace(/[.?!]+$/, "") + ".", "Retry", async () => { if(S.busy)throw Error("Wait for the current answer or stop it first."); if($("#q").value.trim() && $("#q").value.trim()!==q)throw Error("Your new draft is still here. Send or clear it before retrying the earlier question."); $("#q").value=q;await send(); });
  }
  clearInterval(waitTimer);
  status.dataset.state=result?"done":"error"; status.textContent = result ? (result.model_status === "output_limit" ? "Incomplete answer: output limit reached" : "Reply ready") : ""; status.hidden = !result; setTimeout(() => { if (!S.busy && result?.model_status !== "output_limit") status.hidden = true; }, 2500);
  const readingEarlier = th.scrollHeight - th.scrollTop - th.clientHeight > 100;
  if (result && readingEarlier) $("#jump").dataset.reply = result.model_status === "output_limit" ? "output_limit" : "ready";
  S.busy = false; applyIcons(); sendIcon("send", "Send"); drawThread(); if (result && !readingEarlier) anchorLatestAnswer(); loadList(); $("#q").focus({preventScroll:true});
  if (!result) {
    // A limit stays on screen: drawThread() above rebuilds the thread from the turns,
    // so the notice goes back in after it. A first question in a fresh chat otherwise
    // leaves a send button that looks dead (2026-12-25, Paper Trail's 429).
    if (limitMsg) {
      const w2 = $("#thread .wrap") || $("#thread");
      w2.querySelector(".hero")?.remove();
      w2.append(el("div", { class: "limit-notice", role: "status", text: limitMsg }));
      th.scrollTop = th.scrollHeight;
    }
    // keep what the user typed, and any text that did arrive, instead of losing both
    if (text && err !== "Stopped") { const w2 = $("#thread .wrap") || $("#thread"); w2.querySelector(".hero")?.remove(); w2.append(el("div", { class: "row u" }, el("div", { class: "bubble ub", text: q })), renderAnswer(text + "\n\n(Cut short. Use Retry to ask again.)", [])); }
    if (!$("#q").value) { $("#q").value = q; autosize(); }
  }
  $("#q").style.removeProperty("min-block-size"); autosize();
  syncLatest(); rdy();
}
// Overlay lifecycle shared by source, context and account dialogs.
function mountModal(back, dismiss = true) {
  const previous = document.activeElement, box = back.querySelector('[role="dialog"]');
  box.setAttribute('aria-modal', 'true'); box.tabIndex = -1;
  const saved = new Map();
  const shield = () => { for (const n of document.body.children) if (n !== back && !saved.has(n) && !(n.matches && n.matches('dialog[open]'))) { saved.set(n, n.inert); n.inert = true; } };
  const items = () => [...box.querySelectorAll('button,input,textarea,select,a[href],[tabindex="0"]')].filter(n => !n.disabled && n.getClientRects().length && !n.closest('[hidden]'));
  const modalDialogUp = () => !!document.querySelector('dialog:modal');
  const key = e => {
    if (modalDialogUp()) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); if (dismiss) {if(back.ccDismiss)back.ccDismiss();else back.remove();} }
    if (e.key === 'Tab') { const list = items(), first = list[0] || box, last = list.at(-1) || box;
      if (!box.contains(document.activeElement) || (e.shiftKey && document.activeElement === first) || (!e.shiftKey && document.activeElement === last)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); }
    }
  };
  const focus = e => { if (!modalDialogUp() && !box.contains(e.target)) (items()[0] || box).focus(); };
  const observer = new MutationObserver(() => { if (!back.isConnected) { observer.disconnect(); document.removeEventListener('keydown', key, true); document.removeEventListener('focusin', focus); for (const [n, value] of saved) n.inert = value; if (previous?.isConnected) previous.focus(); } else shield(); });
  document.body.append(back); shield(); observer.observe(document.body, {childList:true});
  document.addEventListener('keydown', key, true); document.addEventListener('focusin', focus); (items()[0] || box).focus();
}
async function uploadDialog() {
 const modal=el('div',{class:'modal-back'}),box=el('div',{class:'modal source-add-modal',role:'dialog','aria-label':'Add sources'}),files=el('input',{id:'sourceFiles',type:'file',multiple:'','aria-label':'Choose source files'}),url=el('input',{id:'sourceUrl',type:'url',placeholder:'https://example.com/article','aria-label':'Web address',inputmode:'url'}),fileStatus=el('div',{class:'source-entry-status',role:'status','aria-live':'polite'}),urlStatus=el('p',{class:'source-entry-status',role:'status','aria-live':'polite'});let pending=false;
 const closeFlow=async()=>{if(pending){urlStatus.textContent='Please wait for the current source to finish adding.';return}if(url.value.trim()&&!(await CCDialog.confirm('You typed a web address but have not added it yet. To add it, choose \"Add link\". Close and discard the address? Sources already added are kept.',{title:'Discard address?',okText:'Discard'})))return;modal.remove()};modal.ccDismiss=closeFlow;
 const close=el('button',{class:'btn-out',text:'Done',onclick:closeFlow}),addLink=el('button',{class:'btn-out',text:'Add link'});
 const setBusy=on=>{pending=on;files.disabled=on;url.disabled=on;addLink.disabled=on;close.disabled=on;box.setAttribute('aria-busy',String(on))};
 const upload=async()=>{if(pending)return;const selected=[...files.files];if(!selected.length)return;fileStatus.replaceChildren();setBusy(true);
  const tasks=selected.map(f=>{const row=el('div',{class:'source-upload-row','data-state':'queued'}),name=el('b',{text:f.name}),state=el('span',{class:'source-upload-state',text:'Waiting to add'});row.append(name,state);fileStatus.append(row);return {f,row,state}});
  for(const {f,row,state} of tasks){try{if(f.size>8e6)throw Error('File is over 8 MB');row.dataset.state='reading';state.textContent='Reading file';const bytes=new Uint8Array(await f.arrayBuffer());let bin='';for(let i=0;i<bytes.length;i+=8192)bin+=String.fromCharCode.apply(null,bytes.subarray(i,i+8192));row.dataset.state='saving';state.textContent='Adding source. Waiting for this server to finish.';const result=await api('/api/upload-file',{name:f.name,data:btoa(bin)});state.textContent='Added '+result.name+'. '+result.chars+' text characters. Ready to search: included unless you pick another source in Source scope, where it is listed under My uploads.';row.dataset.state='added'}catch(e){state.textContent='Could not add: '+e.message;row.dataset.state='error';if(/\.pdf$/i.test(f.name)&&/No readable text|may be a scan/i.test(e.message)){const help=el('details',{class:'source-pdf-ocr-help'});help.append(el('summary',{text:'Scanned PDF: local OCR option'}),el('p',{text:'This file was not added. Ordinary upload reads existing PDF text; it does not run OCR. You can instead add a reviewed text version, or configure a local-files source on the computer running this app with ocr: true.'}),el('p',{text:'Local OCR needs Poppler (pdftoppm), Tesseract and the documents extra installed there. Keep it off unless needed: processing can take minutes and uses that computer’s resources. No external OCR service is used.'}),el('p',{text:'The local-files route retains the original document name, file version, page number and OCR label. OCR can misread words and clause numbers. Check the original page before relying on a quote; it is not exact extracted text.'}),el('pre',{text:'sources:\n  - id: scanned-documents\n    type: local_files\n    path: /replace/with/your/reviewed/folder\n    ocr: true'}),el('p',{text:'Example only, not applied. Replace the folder path on the app server and review the source configuration before saving. This does not upload or retry the failed file.'}));row.append(help)}}}
  files.value='';setBusy(false);refreshAdded();if(box.isConnected&&(document.activeElement===document.body||document.activeElement===box))files.focus();
 };
 files.addEventListener('change',upload);addLink.onclick=async()=>{if(pending)return;const text=url.value.trim();let parsed;try{parsed=new URL(/^[a-zA-Z][a-zA-Z0-9+-]*:/.test(text)?text:'https://'+text)}catch{urlStatus.textContent='Enter a full web address, such as https://example.com/article.';url.setAttribute('aria-invalid','true');url.focus();return}if(!['https:','http:'].includes(parsed.protocol)){urlStatus.textContent='Use an HTTP or HTTPS web address.';url.setAttribute('aria-invalid','true');url.focus();return}url.setAttribute('aria-invalid','false');setBusy(true);urlStatus.textContent='Adding link...';try{const r=await api('/api/load-url',{url:parsed.href});urlStatus.textContent='Added '+r.name+'. Ready to search in saved chats; listed under My uploads in Source scope.';url.value=''}catch(e){urlStatus.textContent='Could not add this link: '+e.message+'. Check the address and try again.';url.setAttribute('aria-invalid','true')}finally{setBusy(false);refreshAdded();if(box.isConnected&&(document.activeElement===document.body||document.activeElement===box))addLink.focus()}};
 const fileGroup=el('section',{class:'source-entry-group'},el('h3',{text:'Upload files'}),el('p',{class:'mut',text:'PDF, Word, text and spreadsheets. Up to 8 MB per file.'}),el('label',{for:'sourceFiles',text:'Choose source files'}),files,fileStatus,el('p',{class:'mut',text:'Images use text recognition, not visual analysis.'}));
 const addedList=el('div',{class:'source-upload-list'});
 const refreshAdded=async()=>{addedList.replaceChildren();let rows=[];try{rows=await api('/api/uploads')}catch(e){addedList.append(el('p',{class:'mut',text:'Could not load added sources: '+e.message}));return}
  if(!rows.length){addedList.append(el('p',{class:'mut',text:'No files added yet.'}));return}
  for(const u of rows){const row=el('div',{class:'source-upload-row','data-state':'added'}),state=el('span',{class:'source-upload-state',text:u.chars+' text characters'});
   const rm=el('button',{class:'btn-out',type:'button',text:'Remove','aria-label':'Remove '+u.name,onclick:async()=>{rm.disabled=true;try{const gone=await api('/api/remove-upload',{id:u.id});if(S.scope&&S.scope.source==='uploads'&&(S.scope.id?S.scope.id===u.id:S.scope.document===u.name)){S.scope=null;scopeChip()}await refreshAdded();toast(gone&&gone.removed===false?'That file was already removed. The list is up to date.':'Removed '+u.name)}catch(e){rm.disabled=false;toast('Could not remove: '+e.message)}}});
   row.append(el('b',{text:u.name}),state,rm);addedList.append(row)}};
 refreshAdded();
 const addedGroup=el('section',{class:'source-entry-group'},el('h3',{text:'Added files'}),el('p',{class:'mut',text:'Remove a file to stop it being searchable.'}),addedList);
 const linkGroup=el('section',{class:'source-entry-group'},el('h3',{text:'Add a web page'}),el('label',{for:'sourceUrl',text:'Web address'}),url,addLink,urlStatus);
 const content=el('div',{class:'source-add-content'},el('p',{class:'mut',text:S.temp?'Added sources are saved, but not used in temporary chats.':'Each source is saved when added. Done closes this dialog.'}),fileGroup,addedGroup,linkGroup);box.append(el('h2',{text:'Add sources'}),content,el('div',{class:'modal-act'},close));modal.append(box);mountModal(modal);files.focus();
}

// Why an answer was withheld, in the reader's words. The reason comes from the
// verification that failed, not from the model's own account of itself.
const WITHHELD_WHY = {
  provider_error: "the repair could not be checked because the model was unavailable",
  invalid_contract: "the repaired answer broke the answer format",
  short_candidate: "the repair dropped too much of the answer to trust",
  no_selected_evidence: "no cited source passage survived the check",
  local_ledger_rejected: "the repaired answer still had sentences without a usable citation",
  recheck_rejected: "the sources still did not support the answer",
  no_citations: "the answer did not cite any retrieved sources"
};
function withheldNote(w) {
  const box = el("div", { class: "withheld-note", role: "note" });
  box.append(el("p", { class: "withheld-why", text: "Why: " + (WITHHELD_WHY[w.reason] || "the answer did not pass the source check") + "." }));
  if (w.claim) box.append(el("p", { class: "withheld-claim", text: "Claim that failed the check: " + w.claim }));
  return box;
}
function contextDialog(t) {
  // A withheld, uncovered or unfinished answer was not answered, so the context
  // says what happened instead of reporting how long an answer took.
  const sourcesUsed = (n) => n + " source" + (n === 1 ? "" : "s") + " used";
  const took = t.seconds === undefined ? "" : (t.seconds < 1 ? "under 1s" : t.seconds + "s");
  const failed = ["unreachable", "invalid_answer", "cut", "no_key", "failed"].includes(t.model_status);
  const n = (t.evidence || []).length;
  let outcome;
  if (t.response_kind === "question_refused") outcome = "The question was not answered.";
  else if (failed && t.withheld) outcome = "The answer was withheld" + (took ? " in " + took : "") + ", because " + (WITHHELD_WHY[t.withheld.reason] || "it did not pass the source check") + ".";
  else if (failed) outcome = "No answer was returned" + (took ? " after " + took : "") + ".";
  else if (t.model_status === "abstained") outcome = "These sources did not cover the question" + (took ? "; checked in " + took : "") + ".";
  else if (!n) outcome = "No source was used, so there was nothing to answer from.";
  else outcome = sourcesUsed(n) + (took ? ", answered in " + took : "") + ".";
  const m = el("div", { class: "modal-back", onclick: (e) => e.target === m && m.remove() }, el("div", { class: "modal", role: "dialog", "aria-label": "Answer context" },
    el("h2", { text: "How this answer was built" }),
    el("p", { text: "You asked: " + t.question }),
    el("p", { text: "Understood as: " + (t.standalone || t.question) }),
    el("p", { text: outcome }),
    ...(t.withheld && t.withheld.claim ? [el("p", { class: "withheld-claim", text: "Claim that failed the check: " + t.withheld.claim })] : []),
    el("div", { class: "modal-act" }, el("button", { class: "btn-out", onclick: () => m.remove() }, "Close"))));
  mountModal(m);
}
// Inside the viewport is not the same as visible: the composer is sticky over the
// bottom of the thread, so a row scrolled to the viewport edge sits behind it.
function scrollClear(el) {
  el.scrollIntoView({ block: "center" });
  const composer = document.querySelector(".composer");
  const limit = (composer ? composer.getBoundingClientRect().top : window.innerHeight) - 12;
  const box = el.getBoundingClientRect();
  const delta = box.bottom > limit ? box.bottom - limit : (box.top < 8 ? box.top - 8 : 0);
  if (!delta) return;
  let sc = el.parentElement;
  while (sc && sc !== document.body && !(sc.scrollHeight > sc.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(sc).overflowY))) sc = sc.parentElement;
  if (sc && sc !== document.body) sc.scrollTop += delta; else window.scrollBy(0, delta);
}
const regenInFlight = new Set();
async function regen(turn, style, from) {
  // One click must show it is working: a pending row where the variant will
  // land, in view, removed when the variant lands (drawThread rebuilds the
  // thread) or the call fails. Live report 2026-12-21: the row was appended
  // past the Related suggestions and below the fold, and the open menu hid it,
  // so the click looked like nothing happened.
  // One variant at a time per turn. A second activation while the first is being
  // written used to queue a second request, and the reply landed twice.
  if (regenInFlight.has(turn)) return toast("That variant is already being written.");
  regenInFlight.add(turn);
  const wrap = $("#thread .wrap");
  document.querySelectorAll("details.more[open]").forEach((d) => { d.open = false; });
  const pending = wrap ? el("div", { class: "row variant pending", id: "regenPending" },
    el("div", { class: "variant-label", text: (style === "quick" ? "Shorter answer" : "Deeper answer") + " - writing..." })) : null;
  if (pending) {
    const row = from && from.closest ? from.closest(".row") : null;
    if (row && row.parentNode === wrap) row.after(pending); else wrap.append(pending);
    scrollClear(pending);
  }
  const control = from && from.closest ? from.closest("button, a") : null;
  if (control) { control.setAttribute("aria-disabled", "true"); control.dataset.regenBusy = "1"; }
  try { const r = await api("/api/regenerate", { turn, style });
    // The variant belongs under the answer it rewrites, not at the end of
    // the thread past later questions. A repeat inside the server window
    // returns the same variant: show it once, do not push a duplicate.
    if (!S.turns.some((x) => x.id && x.id === r.id)) {
      const at = S.turns.findIndex((x) => x.id === turn);
      if (at >= 0) S.turns.splice(at + 1, 0, r); else S.turns.push(r);
    }
    resetSources(); drawThread();
    const row = document.querySelector('.row[data-turn="' + r.id + '"]');
    if (row) scrollClear(row); else anchorLatestAnswer(); }
  catch (e) { if (pending) pending.remove(); toast(e.message); }
  finally { regenInFlight.delete(turn); }
}
let autosizeTimer = 0;
const contentSized = (() => { try { return typeof CSS !== "undefined" && CSS.supports && CSS.supports("field-sizing", "content"); } catch (_) { return false; } })();
const autosize = () => {
  const q = $("#q"); if (!q) return;
  const cap = 140; // the CSS max-height; asking for more would be clamped anyway
  const fit = () => { q.style.height = "auto"; q.style.height = Math.min(q.scrollHeight, cap) + "px"; };
  // Only correct a box that is actually hiding text. A settled composer must not
  // move on its own: the geometry a reader (or a test) sees has to stay put.
  // Never re-flow the composer while a request is in flight: the send button is the
  // Stop button then, and it must not move under the pointer between the click and
  // the settled state. A clipped draft at rest is still corrected.
  const fitIfClipped = () => { if (S.busy) return; if (q.scrollHeight > q.clientHeight + 1) fit(); };
  // Where the engine can size a textarea from its own content, let it: the box
  // then grows in the same layout pass as the text, so a draft is never clipped
  // for a frame and nothing has to be measured or corrected from here.
  // "auto" is the inline statement that the box follows its content; with
  // field-sizing the engine does the sizing in the same layout pass.
  if (contentSized) { q.style.height = "auto"; return; }
  fit();
  // Fallback for engines without field-sizing: the first fit can read
  // scrollHeight before the browser has re-wrapped the new text, so force the
  // reflow and re-fit inside the same input event when the box is clipped.
  if (q.scrollHeight > q.clientHeight + 1) { void q.offsetHeight; fit(); }
  // The width can settle after the first measurement: a notice appears, the thread
  // reflows, a webfont lands. That re-wraps the draft and grows it past the height
  // we just set, which cut the last line mid-word in a 390 wide composer.
  requestAnimationFrame(fitIfClipped);
  clearTimeout(autosizeTimer);
  autosizeTimer = setTimeout(fitIfClipped, 120);
};

function updateModelBadge() {
  const providerNames = {mock:"Demo",openai:"OpenAI",claude:"Claude",gemini:"Gemini",ollama:"Ollama",openai_compatible:"Custom provider",openrouter:"OpenRouter",deepseek:"DeepSeek",groq:"Groq",mistral:"Mistral",minimax:"MiniMax",mimo:"Xiaomi MiMo"};
  const badge=$("#modelBadge"), demo=S.cfg.provider.type === "mock";
  const noKey = !demo && S.cfg.provider.key_present === false;
  const modelName = providerNames[S.cfg.provider.type] || S.cfg.provider.type;
  badge.textContent = demo ? "Demo · offline" : modelName + (S.cfg.provider.model ? " · " + S.cfg.provider.model : "") + (noKey ? " · no key" : "");
  badge.title = demo ? "Offline Demo: built-in answers from your documents. No AI model or paid calls. Choose a provider in Configuration to use AI." : noKey ? "No API key is available in this session. Add a key in Configuration; saved answers keep their original status." : "Configured AI provider and model. Open Model and key in Configuration.";
  badge.classList.toggle("badge-warn", noKey);
  badge.setAttribute("aria-label", demo ? "Model status: Demo, offline. Open Model and key." : noKey ? "Model status: " + modelName + ", no API key. Add a key in Model and key." : "Model status: " + modelName + (S.cfg.provider.model ? ", " + S.cfg.provider.model : "") + ". Open Model and key.");
  // The header carries the state, so the full-width banner is only for windows where the
  // header hides the badge; showing both says the same thing twice.
  const badgeHidden = window.matchMedia("(max-width:480px)").matches;
  let bar = $("#keyBar");
  if (noKey && badgeHidden && !bar) {
    bar = el("div", { id: "keyBar", class: "key-bar", role: "note" },
      el("span", { text: "No API key is available in this session. New requests cannot use this AI provider. New answers use only the saved sources, not the AI model, until a key is added. Saved answers keep their original status. " }),
      el("a", { href: (window.CC_APP_BASE || "") + "/settings.html#sec-model", text: "Add a key in Configuration" }));
    const main = document.querySelector("main") || document.body;
    main.prepend(bar);
  } else if ((!noKey || !badgeHidden) && bar) bar.remove();
}
async function refreshModelBadge() { try { const cfg = await api("/api/config"); S.cfg.provider = cfg.provider; updateModelBadge(); } catch (_) {} }
window.addEventListener("focus", refreshModelBadge);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshModelBadge(); });
window.addEventListener("storage", (e) => { if (e.key === "cc_config_changed") refreshModelBadge(); });
window.addEventListener("resize", () => { try { updateModelBadge(); } catch (_) {} });

// A start failure must not leave the reader with one raw sentence on a blank page.
// The page keeps its own brand and palette, says the cause in plain words, and offers
// the three things that can help: retry, home, configuration. The class of failure
// picks the wording; exception text never reaches the page.
const START_FAIL = {
  network: ["Cannot reach the server", "The page could not reach its server. Check your connection, then try again.", "ERROR NETWORK"],
  expired: ["This workspace is no longer running", "It was stopped, restarted, or never started on this address. Nothing was lost; your saved draft is still in the builder.", "ERROR 404"],
  server: ["The server could not start this app", "Something failed on the server while it loaded this workspace. Trying again usually works.", "ERROR 500"],
  other: ["This app did not start", "The server answered with something this page could not use. Trying again usually works.", "ERROR"]
};
function startFailure(kind) { return Object.assign(new Error("start failed"), { startKind: kind }); }
async function loadConfig() {
  let r;
  try { r = await fetch("/api/config", { headers: { "Content-Type": "application/json", ...(S.token ? { Authorization: "Bearer " + S.token } : {}) } }); }
  catch (_) { throw startFailure("network"); }
  if (r.status === 404) throw startFailure("expired");
  if (!r.ok) throw startFailure(r.status >= 500 ? "server" : "other");
  try { return await r.json(); } catch (_) { throw startFailure("server"); }
}
function renderStartFailure(kind) {
  const [title, msg, code] = START_FAIL[kind] || START_FAIL.other;
  const boot = document.getElementById("cc-boot");
  const name = (boot && boot.querySelector(".cc-boot-name") || {}).textContent || "Chatify";
  boot?.remove();
  document.body.classList.add("start-failed");
  const retry = el("button", { type: "button", class: "btn-dark txt", id: "startRetry", text: "Retry" });
  retry.addEventListener("click", () => location.reload());
  const main = el("main", { class: "start-fail", role: "alert" },
    el("a", { class: "start-fail-brand", href: "/" }, el("img", { src: "/icons/chatify.svg", alt: "" }), el("span", { text: name })),
    el("p", { class: "start-fail-code", text: code }),
    el("h1", { class: "start-fail-title", text: title }),
    el("p", { class: "start-fail-msg", text: msg }),
    el("div", { class: "start-fail-acts" }, retry,
      el("a", { class: "btn-out", href: "/", text: "Home" }),
      el("a", { class: "btn-out", href: "/settings.html", text: "Configuration" })));
  if (kind === "expired") main.append(el("p", { class: "start-fail-rebuild" }, el("a", { href: "/build.html", text: "Rebuild from your saved draft" })));
  document.body.append(main);
  document.title = title;
  retry.focus();
}
async function init() {
  S.cfg = await loadConfig();
  if (S.cfg.auth === "accounts" && !PREVIEW) await accountGate();
  { const h = S.cfg.app.accent.replace("#", ""), v = [0, 2, 4].map((i) => parseInt(h.substr(i, 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    const L = 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; document.documentElement.style.setProperty("--on-accent", L > 0.5 ? "#000" : "#fff"); }
  const a = S.cfg.app;
  const syncShellPalette=()=>{document.documentElement.dataset.chatifyShell=String(!!window.CCIsShellTheme?.(window.CCTheme?.value))};
  syncShellPalette();window.addEventListener('cc-theme-applied',syncShellPalette); document.title = a.title;
  $("#brand").textContent = a.title; $("#sideTitle").textContent = "Conversations"; $("#noteName").textContent = a.title; $("#noteText").textContent = a.footer; $("#noteName").closest(".note").hidden = false; $("#tempPill").addEventListener("click", toggleTemp); $("#themeBtn").addEventListener("click", () => { const dark = document.documentElement.dataset.theme === "dark"; localStorage.setItem("cc_mode", dark ? "light" : "dark"); CCTheme.apply(CCTheme.value); });
  updateModelBadge();
  $("#themeBtn").title = "Switch between light and dark theme";
  const modeHelp={quick:"2 to 4 sentences.",standard:"Short paragraphs.",deep:"More detail, with sections and caveats."};
  S.cfg.styles.forEach((s) => $("#style").append(el("option", {title:(modeHelp[s] || "Answer style: "+s)+" Changes answer length, not model or source quality.", "data-description":modeHelp[s] || "", value: s === "standard" ? s : s, ...(s === "standard" ? { selected: "" } : {}) }, s[0].toUpperCase() + s.slice(1))));
  if (S.cfg.sources.length > 1) {
    const f = el("div", { class: "pills" });
    S.cfg.sources.forEach((s) => f.append(el("button", { class: "pill", onclick: (e) => { S.sources.has(s.id) ? S.sources.delete(s.id) : S.sources.add(s.id); e.target.style.opacity = S.sources.has(s.id) || !S.sources.size ? 1 : .45; [...f.children].forEach((c, i) => c.style.opacity = !S.sources.size || S.sources.has(S.cfg.sources[i].id) ? 1 : .45); } }, s.label)));
    $(".composer").prepend(f);
  }
  $("#scopeBtn").onclick=scopeDialog;
  const toolsT = $("#toolsToggle"), toolsM = $("#toolsMenu");
  if (toolsT && toolsM) {
    const dictateItem = $("#toolsDictate"), srOk = !!(window.SpeechRecognition || window.webkitSpeechRecognition);
    if (srOk && dictateItem) dictateItem.hidden = false; else document.documentElement.classList.add("no-sr");
    const syncDictate = () => { if (dictateItem) dictateItem.textContent = $("#mic").getAttribute("aria-pressed") === "true" ? "Stop dictation" : "Dictate a question"; };
    const visibleItems = () => [...toolsM.querySelectorAll("button")].filter((b) => !b.hidden && b.offsetWidth > 0);
    const setTools = (open) => { toolsM.hidden = !open; toolsT.setAttribute("aria-expanded", String(open)); if (open) { syncDictate(); visibleItems()[0]?.focus(); } };
    toolsT.addEventListener("click", (e) => { e.stopPropagation(); setTools(toolsM.hidden); });
    toolsM.addEventListener("click", (e) => { e.stopPropagation(); if (e.target.id === "toolsScope" || e.target.id === "toolsActions") { const chosen = e.target.id; setTools(false); const visible = $("#toolsToggle"); if (visible) visible.focus(); $(chosen === "toolsScope" ? "#scopeBtn" : "#actionsBtn").click(); } if (e.target.id === "toolsDictate") { setTools(false); const m = $("#mic"); m.click(); (m.offsetWidth > 0 ? m : toolsT).focus(); } });
    toolsM.addEventListener("keydown", (e) => { const items = visibleItems(); const i = items.indexOf(document.activeElement); if (!items.length) return; if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); setTools(false); toolsT.focus(); } if (e.key === "ArrowDown") { e.preventDefault(); items[(i + 1) % items.length].focus(); } if (e.key === "ArrowUp") { e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); } });
    document.addEventListener("click", () => { if (!toolsM.hidden) setTools(false); });
  }
  $("#q").addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();send()}});
  $("#actionsBtn").onclick=async()=>{
   const trigger=toolTrigger("#actionsBtn","#toolsActions");if(toolState.actions.busy)return;const original=trigger.textContent,originalMinWidth=trigger.style.minWidth;trigger.style.minWidth=trigger.getBoundingClientRect().width+"px";setToolState("actions",{busy:true,label:"Wait...",error:""});
   try {
    const catalog=await api('/api/actions');const dialog=el('dialog',{class:'reading-dialog action-dialog','aria-label':'Review an action'});
    dialog.append(el('header',{class:'reading-head'},el('h2',{text:'Review an action'})));
    const content=el('div',{class:'action-body'});dialog.append(content);
    for(const tool of catalog) content.append(el('button',{class:'reading-done',onclick:()=>{
     const inputs={},labels={title:'Note title',text:'Note text'};
     const form=()=>{content.replaceChildren(el('h3',{text:tool.label}));
      for(const [name,spec] of Object.entries(tool.fields)){const id='action-field-'+name,input=el(name==='text'?'textarea':'input',{id,maxlength:spec.maxLength,'aria-label':labels[name]||name});input.value=inputs[name]?.value||'';inputs[name]=input;content.append(el('label',{for:id,text:labels[name]||name}),input)}
      const error=el('p',{class:'action-error',role:'status'});content.append(error);
      const preview=el('button',{class:'reading-done',text:'Preview action',onclick:async()=>{if(preview.disabled)return;preview.disabled=true;preview.textContent='Preparing...';error.textContent='';
       try{const args=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value])),review=await api('/api/actions/prepare',{tool:tool.id,args});
        const focusReview=dialog.open&&(document.activeElement===document.body||document.activeElement===dialog||content.contains(document.activeElement));content.replaceChildren(el('h3',{text:review.label}),el('p',{text:review.mode==='write'?'This will save a note in this app.':'This will show your notes in this app.'}));
        for(const [name,value] of Object.entries(review.args))content.append(el('section',{class:'action-value'},el('h4',{text:labels[name]||name}),el('p',{text:value})));
        content.append(el('p',{text:'Saved under this app identity. Shared-login modes share notes. Review expires in 5 minutes.'}));
        const failure=el('p',{class:'action-error',role:'status'}),back=el('button',{class:'chip',text:'Back to edit',onclick:form});
        const confirm=el('button',{class:'reading-done',text:'Confirm action',onclick:async()=>{if(confirm.disabled)return;confirm.disabled=true;back.disabled=true;confirm.textContent='Working...';
         try{const result=await api('/api/actions/execute',{ticket:review.ticket}),focusResult=dialog.open&&(document.activeElement===document.body||document.activeElement===dialog||content.contains(document.activeElement));content.replaceChildren(el('h3',{text:result.saved?'Note saved':'Your notes'}));
          if(result.saved)content.append(el('p',{text:'Your note was saved in this app.'}));
          else if(Array.isArray(result.notes)){if(!result.notes.length)content.append(el('p',{class:'action-empty',role:'status',text:'No notes saved yet.'}));for(const note of result.notes)content.append(el('section',{class:'action-value'},el('h4',{text:note.title}),el('p',{text:note.text})))}
          else content.append(el('p',{text:'Action complete.'}));const heading=content.querySelector('h3');heading.tabIndex=-1;if(focusResult)heading.focus();
         }catch(err){failure.textContent=err.message+' Return to the form to review a fresh action. If the connection was interrupted, check your notes before saving again.';confirm.textContent='Action not confirmed';back.disabled=false;if(dialog.open&&(document.activeElement===document.body||document.activeElement===dialog||document.activeElement===confirm))back.focus()}
        }});content.append(failure,back,confirm);if(focusReview)back.focus();
       }catch(err){error.textContent=err.message;preview.disabled=false;preview.textContent='Preview action';if(dialog.open&&(document.activeElement===document.body||document.activeElement===dialog||document.activeElement===preview))preview.focus()}
      }});content.append(preview);(Object.values(inputs)[0]||preview).focus();
     };form();
    }},tool.label));
    if(!catalog.length){
      // A dead end that only said "No actions enabled" told the reader nothing: what an
      // action is, or why this app has none (19 Dec review, Chat Actions).
      content.append(el('h3',{text:'No actions are enabled in this app.'}),
        el('p',{class:'action-empty',role:'status',text:'Actions let a question save or show a note inside this app. An app switches them on in its configuration; until then there is nothing to review here.'}),
        el('p',{class:'h',text:S.cfg?.configuration_readonly?'This copy is read-only, so actions cannot be switched on here. Run your own copy to add them.':'This app\'s configuration lists which actions it allows. Nothing here can change your files until an action is enabled and you confirm it.'}));
    }
    dialog.append(el('footer',{},el('button',{class:'chip',onclick:()=>dialog.close()},'Close')));dialog.addEventListener('close',()=>{dialog.remove();focusBack($('#actionsBtn'),$('#toolsActions'),$('#toolsToggle'),$('#q'))});document.body.append(dialog);dialog.showModal();
   }catch(err){setToolState('actions',{error:'Could not load actions: '+err.message+'. Try Actions again.'})}finally{setToolState('actions',{busy:false,label:''});trigger.textContent=original;trigger.style.minWidth=originalMinWidth;}
  };
  composerHint();
  $("#q").addEventListener("input", autosize);
  $("#q").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  $("#exportChat").addEventListener("click", async () => {
    if (S.temp && S.turns.length) return toast("Temporary chats are not saved, so there is no export. Copy the answer instead.");
    if (!S.chat || !S.turns.length) return toast("Nothing to export yet");
    const headers = S.token ? { Authorization: "Bearer " + S.token } : {};
    const exportedChat = S.chat;
    let r; try { r = await fetch("/api/export?chat=" + exportedChat, { headers }); } catch (_) { return toast("Could not reach the app, so nothing was exported."); }
    if (r.status === 404) { if (!markChatGone(exportedChat)) return; return toast("This chat is no longer on the server, so there is nothing to export.", "New chat", () => newChat()); }
    if (!r.ok) { const failure = await r.json().catch(() => ({})); return toast(typeof failure.error === "string" ? failure.error : "Download failed"); }
    const a = el("a", { href: URL.createObjectURL(await r.blob()), download: "chat.md" }); a.click();
  });
  $("#q").addEventListener("input", rdy); rdy(); $("#send").addEventListener("click", () => (S.busy ? aborter && aborter.abort() : send())); $("#newChat").addEventListener("click", newChat);
  const sidebarOverlay = () => matchMedia("(max-width:860px)").matches || document.documentElement.dataset.sidebar === "hidden";
  const syncSidebar = () => {
    const open = sidebarOverlay() ? $("#app").classList.contains("menu-open") : !$("#app").classList.contains("side-collapsed");
    const menu = $("#menu"), docked = !sidebarOverlay();
    if(menu.dataset.docked !== String(docked)){menu.dataset.docked=String(docked);menu.replaceChildren(svg(docked?"collapse":"chats"));}
    $("#menu").setAttribute("aria-expanded", String(open));
    $("#menu").setAttribute("aria-label", open ? "Close chats" : "Open chats");
    $("#menu").title = open ? "Close chats" : "Open chats";
    $("#side").inert = !open;
  };
  $("#menu").setAttribute("aria-controls", "side");
  const navT = $("#navToggle");
  if (navT) {
    const setNavOpen = (open) => { document.body.classList.toggle("nav-open", open); navT.setAttribute("aria-expanded", String(open)); navT.title = open ? "Close navigation" : "Open navigation"; navT.setAttribute("aria-label", navT.title); const main = $("#app"); if (main) main.inert = open; };
    navT.addEventListener("click", (e) => { e.stopPropagation(); setNavOpen(!document.body.classList.contains("nav-open")); });
    document.addEventListener("click", (e) => { if (document.body.classList.contains("nav-open") && !e.target.closest(".common-nav") && !e.target.closest("#navToggle")) setNavOpen(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && document.body.classList.contains("nav-open") && !document.querySelector('.more[open],.history-menu,.acct-menu:not([hidden])') && $("#toolsMenu")?.hidden !== false && !$("#app").classList.contains("src")) { e.preventDefault(); e.stopImmediatePropagation(); setNavOpen(false); navT.focus(); } });
  }
  $("#menu").addEventListener("click", () => { $("#app").classList.toggle(sidebarOverlay() ? "menu-open" : "side-collapsed"); syncSidebar(); });
  $("#sideClose").addEventListener("click", () => { $("#app").classList.remove("menu-open"); if (!sidebarOverlay()) $("#app").classList.add("side-collapsed"); $("#menu").focus(); syncSidebar(); });
  new MutationObserver(syncSidebar).observe($("#app"), {attributes:true, attributeFilter:["class"]});
  new MutationObserver(syncSidebar).observe(document.documentElement, {attributes:true, attributeFilter:["data-sidebar"]});
  matchMedia("(max-width:860px)").addEventListener("change", syncSidebar);
  syncSidebar();
  $("#search").addEventListener("input", () => loadList());
  const historyTabs = [...document.querySelectorAll(".tabs [role=tab]")];
  historyTabs.forEach((b, index) => { b.addEventListener("click", () => { historyTabs.forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-selected", String(x === b)); x.tabIndex = x === b ? 0 : -1; }); $("#list").setAttribute("aria-labelledby", b.id); S.tab = b.dataset.tab; const searchLabel = S.tab === "topics" ? "Search topics" : "Search chats and answers"; $("#search").placeholder = searchLabel; $("#search").setAttribute("aria-label", S.tab === "topics" ? searchLabel : "Search chat titles, questions, and answers"); loadList(); }); b.addEventListener("keydown", e => { let next; if(e.key === "ArrowRight") next=(index+1)%historyTabs.length; else if(e.key === "ArrowLeft") next=(index+historyTabs.length-1)%historyTabs.length; else if(e.key === "Home") next=0; else if(e.key === "End") next=historyTabs.length-1; else return; e.preventDefault(); historyTabs[next].focus(); historyTabs[next].click(); }); });
  document.addEventListener("keydown", (e) => {
    if ($("#app").classList.contains("src")) {
      if (e.key === "Escape" && !document.querySelector('dialog[open],.more[open],.history-menu,.acct-menu:not([hidden])') && $("#toolsMenu")?.hidden !== false) { e.preventDefault(); e.stopImmediatePropagation(); closeSources(); return; }
      if (e.key === "Tab" && $("#sources").getAttribute("aria-modal") === "true") {
        const controls = [...$("#sources").querySelectorAll("button,a[href]")].filter(n=>n.getClientRects().length), first=controls[0], last=controls.at(-1);
        if((e.shiftKey&&document.activeElement===first)||(!e.shiftKey&&document.activeElement===last)){e.preventDefault();(e.shiftKey?last:first)?.focus()}
      }
    } else if (e.key === "Escape" && !document.querySelector('dialog[open],.more[open],.history-menu,.acct-menu:not([hidden])') && $("#toolsMenu")?.hidden !== false && !document.body.classList.contains("nav-open")) {
      // Only claim Escape when there is something of ours to close. A native
      // <dialog> cancels its own Escape via the keydown default action, so an
      // unconditional preventDefault here leaves every modal open forever.
      if (!$("#app").classList.contains("menu-open")) return;
      e.preventDefault(); e.stopImmediatePropagation(); $("#app").classList.remove("menu-open");
    }
  });
  matchMedia("(max-width:860px)").addEventListener("change",()=>sourceModal($("#app").classList.contains("src")));
  const th = $("#thread"), jump = $("#jump");
  th.addEventListener("scroll", syncLatest);
  new ResizeObserver(syncLatest).observe($(".composer"));
  jump.addEventListener("click", () => th.scrollTo({ top: th.scrollHeight, behavior: motionAllowed()?"smooth":"auto" }));
  $("#menu").replaceChildren(svg($("#menu").dataset.docked==="true"?"collapse":"chats")); $("#upload").replaceChildren(svg("clip")); $("#exportChat").replaceChildren(svg("tray")); $("#newTopic").replaceChildren(svg("topic")); $("#newTopic").onclick = () => { S.newTopic = true; S.topic = null; toast("Next question starts a new conversation"); }; $("#send").replaceChildren(svg("send")); $("#jump").replaceChildren(svg("down"));
  $("#upload").addEventListener("click", uploadDialog);
  document.addEventListener("keydown", (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "k") { e.preventDefault(); $("#search").focus(); } });
  $("#tempBtn").replaceChildren(svg("temp")); $("#readingBtn")?.replaceChildren(svg("reading")); $("#navToggle")?.replaceChildren(svg("menu")); $("#sideClose")?.replaceChildren(svg("close")); $("#profileBtn").replaceChildren(svg("user")); $("#prevQ").replaceChildren(svg("up")); $("#nextQ").replaceChildren(svg("down"));
  $("#tempBtn").addEventListener("click", toggleTemp); $("#profileBtn").addEventListener("click", profileDialog);
  $("#prevQ").addEventListener("click", () => jumpQ(-1)); $("#nextQ").addEventListener("click", () => jumpQ(1));
  setupMic(); setupSimilar(); setupResizer();
  document.addEventListener("keydown", (e) => { const t = e.target.tagName; if (["INPUT", "TEXTAREA", "SELECT"].includes(t) || e.metaKey || e.ctrlKey || e.altKey) return; if (e.key === "j") jumpQ(1); else if (e.key === "k") jumpQ(-1); });
  applyWording(); applyIcons();
  if (PREVIEW) { previewMode(); return; }
  drawThread(); loadList(); restoreFailedQuestion(); loadSuggestions().finally(restoreFailedQuestion);
  if (new URLSearchParams(location.search).get("temporary") === "1" && !S.temp) toggleTemp();
  tour();
}
init().then(()=>window.CCLoading?.ready()).catch((e) => { window.CCLoading?.ready();renderStartFailure(e && e.startKind || "other"); });

document.addEventListener("keydown", (e) => {
  const t = e.target.tagName;
  if (t === "INPUT" || t === "TEXTAREA" || t === "SELECT" || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "/") { e.preventDefault(); const s = document.getElementById("search"); if (s) s.focus(); }
  else if (e.key === "n") { e.preventDefault(); const b = document.getElementById("newChat"); if (b) b.click(); }
  else if (e.key === "?") { toast("Shortcuts: / search, n new chat, Enter send, Shift+Enter new line, Esc close"); }
});
document.addEventListener("click", (e) => {
  const app = document.getElementById("app");
  if (app && app.classList.contains("menu-open") && !e.target.closest(".side") && !e.target.closest(".toast") && !e.target.closest("#menu")) app.classList.remove("menu-open");
});

// ---- temporary chat, profile, mic, similar questions, question navigation, resizer, tour ----
async function confirmTemporaryExit() {
  if (!S.temp) return true;
  if (S.busy) { toast("Wait for the temporary reply or stop it before leaving."); return false; }
  return !S.turns.length || (await CCDialog.confirm("Leave this temporary conversation? Its questions and replies are not saved and will be cleared. Your unsent question stays in the composer.",{title:"Leave temporary conversation?",okText:"Leave",danger:true}));
}
function setTemp(on) {
  S.temp = on; document.body.classList.toggle("temp", on);
  const b = $("#tempBtn"); if (b) b.setAttribute("aria-pressed", String(on)); $("#tempPill").setAttribute("aria-pressed", String(on)); $("#tempPill").title = on ? "Leave temporary mode" : "Start a chat that is not saved"; $("#q").placeholder = on ? "Ask without saving this chat" : "Ask a question";
  composerHint();
}
function toggleTemp() {
  if (S.temp) { newChat(); return; }
  S.chat = null; S.topic = null; S.turns = []; S.newTopic = false; S.scope = null; S.sources.clear(); scopeChip(); setTemp(true); $("#app").classList.remove("menu-open"); resetSources();
  $("#chatTitle").textContent = "Temporary chat"; drawThread();
  const t = $("#thread .hero"); if (t) { t.querySelector("h1").textContent = "Temporary chat"; t.querySelector("p").textContent = "Nothing here is saved, and your profile and uploads are not used. Closing the chat clears it."; }
  $("#q").focus();
}
async function profileDialog() {
  let fields=[];try{const r=await api("/api/profile");fields=r.fields||(r.text?[{label:"Background",value:r.text}]:[])}catch(e){toast(e.message);return}
  const previous=document.activeElement,rows=el("div",{class:"profile-fields"}),on=el("input",{type:"checkbox",id:"useProfile","aria-label":"Use in saved chats"}),count=el("span",{text:"0 / 3,000 characters"});on.checked=S.useProfile;
  const updateCount=()=>{const n=[...rows.querySelectorAll("input,textarea")].reduce((n,e)=>n+e.value.length,0);count.textContent=n.toLocaleString()+" / 3,000 characters"};
  const add=(f={label:"",value:""})=>{if(rows.children.length>=20){toast("Use at most 20 fields");return}const id="profile-field-"+Math.random().toString(36).slice(2),label=el("input",{id,type:"text",placeholder:"e.g. Goals, interests, preferences",maxlength:60,"aria-label":"What should it know?",oninput:updateCount}),value=el("textarea",{id:id+"-value",rows:2,placeholder:"Tell it what matters to you…",maxlength:1000,"aria-label":"Details",oninput:updateCount});label.value=f.label;value.value=f.value;const row=el("div",{class:"profile-field"},el("div",{class:"profile-field-head"},el("label",{for:id,text:"What should it know?"}),el("button",{type:"button",class:"profile-remove",text:"Remove",onclick:()=>{row.remove();updateCount()}})),label,el("label",{for:id+"-value",text:"Details"}),value);rows.append(row);updateCount();return label};
  fields.forEach(add);if(!fields.length)add();const close=()=>{back.remove();previous?.focus()};const save=async()=>{try{const fields=[...rows.children].map(r=>({label:r.querySelector("input").value,value:r.querySelector("textarea").value}));await api("/api/profile",{fields});S.useProfile=on.checked&&fields.some(f=>f.value.trim());localStorage.setItem("cc_profile_on",S.useProfile?"1":"0");toast("Profile saved");close();drawThread()}catch(e){toast(e.message)}};
  const box=el("div",{class:"modal profile-design",role:"dialog","aria-modal":"true","aria-label":"My profile"},el("header",{},el("div",{},el("h2",{text:"My profile"})),el("button",{type:"button",class:"profile-close","aria-label":"Close profile",title:"Close profile",text:"×",onclick:close})),el("p",{class:"profile-intro",text:"A little background for better replies. Not evidence. Never used in temporary chats. Up to 20 details."}),rows,el("button",{type:"button",class:"profile-add",text:"+ Add another detail",onclick:()=>add()?.focus()}),el("div",{class:"profile-use"},el("div",{},el("b",{text:"Use in saved chats"}),el("span",{text:"Stored on this server. You can change it anytime."})),on),el("footer",{},count,el("div",{},el("button",{type:"button",class:"profile-cancel",text:"Cancel",onclick:close}),el("button",{type:"button",class:"profile-save",text:"Save profile",onclick:save}))));
  const back=el("div",{class:"modal-back",onclick:e=>e.target===back&&close()},box);
  mountModal(back);rows.querySelector("input").focus();
}
function setupMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition; const m = $("#mic");
  if (!SR || !m) return;
  m.hidden = false; m.replaceChildren(svg("mic")); composerSwap();
  let rec = null;
  const reset = active => { if (rec !== active) return; rec = null; m.classList.remove("rec"); m.setAttribute("aria-label", "Dictate"); m.title = "Dictate a question"; m.setAttribute("aria-pressed", "false"); };
  m.title = "Dictate a question"; m.setAttribute("aria-pressed", "false");
  m.addEventListener("click", () => {
    if (rec) { const active = rec; active.stop(); reset(active); return; }
    const active = new SR(); rec = active; active.lang = (S.cfg.app.language || "en"); active.interimResults = true; active.continuous = false;
    const base = $("#q").value;
    active.onstart = () => { if (rec !== active) return; m.classList.add("rec"); m.setAttribute("aria-label", "Stop dictation"); m.title = "Listening. Click to stop dictation"; m.setAttribute("aria-pressed", "true"); };
    active.onresult = (e) => { if (rec !== active) return; let t = ""; for (const r of e.results) t += r[0].transcript; $("#q").value = (base ? base + " " : "") + t; autosize(); rdy(); };
    active.onerror = (e) => { if (rec !== active) return; reset(active); if (e.error === "aborted") return; const messages = {"not-allowed":"Microphone access was denied. Allow it in your browser settings, or type your question.","service-not-allowed":"Your browser blocked dictation. Check microphone and speech permissions, or type your question.","audio-capture":"No microphone was found. Connect one, or type your question.","no-speech":"No speech was heard. Try again, or type your question.","network":"Dictation could not connect. Check your connection, or type your question."}; toast(messages[e.error] || "Dictation could not start. Try again, or type your question."); };
    active.onend = () => { if (rec !== active) return; reset(active); $("#q").focus({preventScroll:true}); };
    try { active.start(); } catch (e) { reset(active); toast("Dictation could not start. Try again, or type your question."); }
  });
}
let simTimer = null;
function setupSimilar() {
  $("#q").addEventListener("input", () => {
    clearTimeout(simTimer);
    const q = $("#q").value.trim(), box = $("#similar");
    if (S.temp || q.split(/\s+/).length < 3) { box.replaceChildren(); return; }
    simTimer = setTimeout(async () => {
      try {
        const r = await api("/api/similar?q=" + encodeURIComponent(q));
        if (S.busy || $("#q").value.trim() !== q) return;
        if (!r.length) { box.replaceChildren(); return; }
        const history = el("details", {class:"similar-history"}, el("summary", {text:"Related saved questions (" + r.length + ")"}));
        history.append(el("p", {class:"mut",text:"From earlier chats. Open one to revisit it; your current question stays separate."}), ...r.map((x) => el("button", {class:"pill", title:"Open the saved chat", onclick:()=>{box.replaceChildren();openChat(x.chat);}},x.question)));
        box.replaceChildren(history);
      } catch (e) { /* ignore */ }
    }, 500);
  });
}
function jumpQ(dir) {
  const qs = [...document.querySelectorAll("#thread .row.u")]; if (!qs.length) return;
  const th = $("#thread"), top = th.getBoundingClientRect().top + 8;
  const idx = qs.findIndex((n) => n.getBoundingClientRect().top > top + 4);
  let target = dir > 0 ? qs[idx === -1 ? qs.length - 1 : idx] : qs[(idx === -1 ? qs.length : idx) - 2] || qs[0];
  if (dir < 0 && idx === -1) target = qs[Math.max(0, qs.length - 2)];
  target.scrollIntoView({ behavior: motionAllowed()?"smooth":"auto", block: "start" });
}
function setupResizer() {
  const r = $("#resizer"), app = $("#app"); if (!r) return;
  const saved = parseInt(localStorage.getItem("cc_side") || "0", 10); if (saved) document.documentElement.style.setProperty("--side-w", saved + "px");
  r.addEventListener("pointerdown", (e) => {
    e.preventDefault(); r.setPointerCapture(e.pointerId);
    const move = (ev) => { const w = Math.min(460, Math.max(200, document.documentElement.dataset.sidebar === "right" ? app.getBoundingClientRect().right - ev.clientX : ev.clientX - app.getBoundingClientRect().left)); document.documentElement.style.setProperty("--side-w", w + "px"); localStorage.setItem("cc_side", String(w)); };
    const up = () => { r.removeEventListener("pointermove", move); r.removeEventListener("pointerup", up); };
    r.addEventListener("pointermove", move); r.addEventListener("pointerup", up);
  });
  r.addEventListener("dblclick", () => { document.documentElement.style.setProperty("--side-w", (window.CCTheme?.value.sidebar_width || 250) + "px"); localStorage.removeItem("cc_side"); });
}
async function accountGate() {
  const post = (p, b) => api("/api/account/" + p, b);
  let me = await api("/api/account/me");
  while (!me.user) {
    me = await new Promise((resolve) => {
      let mode = "in";
      const back = el("div", { class: "modal-back" }), err = el("div", { id:"signin-error",class: "auth-err", role: "alert" });
      const email = el("input", { type: "email", placeholder: "Email", autocomplete: "email", "aria-label": "Email" });
      const name = el("input", { type: "text", placeholder: "Your name (optional)", autocomplete: "name", "aria-label": "Name" });
      const pw = el("input", { type: "password", placeholder: "Password (8+ characters)", autocomplete: "current-password", "aria-label": "Password" });
      const go = el("button", { class: "chip on" }, "Sign in"), sw = el("button", { class: "linkbtn", type: "button" });
      const invalid=(input,message)=>{input.setAttribute("aria-invalid","true");input.setAttribute("aria-describedby","signin-error");err.textContent=message;input.focus()};
      for(const input of [email,pw])input.addEventListener("input",()=>{const valid=input===email?input.value.trim()&&input.checkValidity():input.value&&(mode==='in'||input.value.length>=8);if(valid){input.removeAttribute("aria-invalid");input.removeAttribute("aria-describedby");if(![email,pw].some(n=>n.getAttribute("aria-invalid")==="true"))err.textContent=""}});
      const draw = () => {
        name.hidden = mode === "in"; go.textContent = mode === "in" ? "Sign in" : "Create account";
        sw.textContent = mode === "in" ? "New here? Create an account" : "Have an account? Sign in"; sw.hidden = mode === "in" && !me.signup;
        pw.autocomplete = mode === "in" ? "current-password" : "new-password"; err.textContent = "";for(const input of [email,pw]){input.removeAttribute("aria-invalid");input.removeAttribute("aria-describedby")}
      };
      const submit = async () => {
        if(go.disabled)return;if(!email.value.trim()||!pw.value){invalid(!email.value.trim()?email:pw,'Enter your email and password.');return}if(!email.checkValidity()){invalid(email,'Enter a valid email address.');return}if(mode==='up'&&pw.value.length<8){invalid(pw,'Use at least eight characters for your password.');return}go.disabled = true;sw.disabled=true;go.textContent=mode==='in'?'Signing in...':'Creating account...';
        try { resolve(await post(mode === "in" ? "login" : "signup", { email: email.value, name: name.value, password: pw.value }).then(() => post("me"))); back.remove(); }
        catch (e) { err.textContent = e.message; go.disabled = false;sw.disabled=false;go.textContent=mode==='in'?'Sign in':'Create account'; }
      };
      go.addEventListener("click", submit); pw.addEventListener("keydown", (e) => e.key === "Enter" && submit());
      sw.addEventListener("click", () => { mode = mode === "in" ? "up" : "in"; draw(); });
      back.append(el("form", { class: "modal auth", onsubmit: (e) => e.preventDefault(), role: "dialog", "aria-modal": "true", "aria-label": "Sign in" },
        el("h2", { text: S.cfg.app.title }), el("p", { class: "mut", text: "Sign in to keep your chats private to you." }), email, name, pw, err, el("div", { class: "modal-act" }, sw, go)));
      mountModal(back, false); draw(); email.focus();
    });
  }
  S.user = me.user;
  const tb = $(".toolbar"), menu = el("div", { class: "acct-menu", hidden: "" });
  const btn = el("button", { class: "acct-btn", "aria-haspopup": "true", "aria-expanded":"false", "aria-label": "Account" }, el("span", { class: "acct-dot", text: (me.user.name || "?")[0].toUpperCase() }), el("span", { text: me.user.name }));
  const closeAccount=()=>{menu.hidden=true;btn.setAttribute("aria-expanded","false")};
  const item = (t, f) => el("button", { class: "acct-item", onclick: () => { closeAccount();btn.focus({preventScroll:true});f(); } }, t);
  menu.append(el("div", { class: "acct-mail mut", text: me.user.email }),
    item("Change password", () => {
      const o = el("input", { type: "password", placeholder: "Current password", "aria-label": "Current password", autocomplete: "current-password" }), n = el("input", { type: "password", placeholder: "New password (8+ characters)", "aria-label": "New password", autocomplete: "new-password" });
      const e = el("div", {id:"password-error",class: "auth-err", role: "alert" }), back = el("div", { class: "modal-back" });
      const invalid=(input,message)=>{input.setAttribute("aria-invalid","true");input.setAttribute("aria-describedby","password-error");e.textContent=message;input.focus()};
      for(const input of [o,n])input.addEventListener("input",()=>{if(input.value&&(input===o||input.value.length>=8)){input.removeAttribute("aria-invalid");input.removeAttribute("aria-describedby");if(![o,n].some(x=>x.getAttribute("aria-invalid")==="true"))e.textContent=""}});
      const save = el("button", { class: "chip on", onclick: async () => {if(save.disabled)return;if(!o.value||n.value.length<8){invalid(!o.value?o:n,!o.value?'Enter your current password.':'Use at least eight characters for the new password.');return}save.disabled=true;save.textContent='Saving...';try { await post("password", { old: o.value, new: n.value }); back.remove(); toast("Password changed. Other devices were signed out."); } catch (x) { e.textContent = x.message; }finally{save.disabled=false;save.textContent='Save'} } }, "Save");
      back.append(el("div", { class: "modal auth", role: "dialog", "aria-modal": "true", "aria-label": "Change password" }, el("h2", { text: "Change password" }), o, n, e, el("div", { class: "modal-act" }, el("button", { class: "chip", onclick: () => back.remove() }, "Cancel"), save)));
      mountModal(back); o.focus();
    }),
    item("Sign out", async () => { await post("logout", {}); location.reload(); }));
  const openAccount=()=>{menu.hidden=false;btn.setAttribute("aria-expanded","true")};
  const accountItems=()=>[...menu.querySelectorAll("button:not(:disabled)")];
  btn.addEventListener("click", (e) => { e.stopPropagation();if(menu.hidden)openAccount();else closeAccount(); });
  btn.addEventListener("keydown",e=>{if(["ArrowDown","ArrowUp"].includes(e.key)){e.preventDefault();openAccount();const items=accountItems();(e.key==="ArrowUp"?items.at(-1):items[0])?.focus()}});
  menu.addEventListener("keydown",e=>{const items=accountItems(),at=items.indexOf(document.activeElement);if(["ArrowDown","ArrowUp","Home","End"].includes(e.key)){e.preventDefault();(e.key==="Home"?items[0]:e.key==="End"?items.at(-1):items[(at+(e.key==="ArrowDown"?1:items.length-1))%items.length])?.focus()}});
  document.addEventListener("keydown",e=>{if(e.key==="Escape"&&!menu.hidden){e.preventDefault();e.stopImmediatePropagation();closeAccount();btn.focus({preventScroll:true})}});
  document.addEventListener("click",e=>{if(!menu.contains(e.target)&&!btn.contains(e.target))closeAccount()});
  document.addEventListener("focusin",e=>{if(!menu.hidden&&!menu.contains(e.target)&&!btn.contains(e.target))closeAccount()});
  $("#themeBtn").parentElement.insertBefore(el("div", { class: "acct" }, btn, menu), $("#themeBtn"));
}
function applyWording() {
  const a = S.cfg.app;
  { const b = $("#brand"); b.replaceChildren(el("img",{class:"tb-logo",src:"/icons/chatify.svg",alt:""}),el("span",{class:"tb-title",text:TV("txt_title")||a.title}));b.title="Workspace: "+(TV("txt_title")||a.title); } document.title = TV("txt_title") || a.title;
  $("#noteName").textContent = TV("txt_title") || a.title; $("#noteText").textContent = S.cfg.configuration_readonly ? a.footer : (TV("txt_footer") || a.footer); $("#noteName").closest(".note").hidden = false;
  $("#q").placeholder = TV("txt_placeholder") || "Ask a question"; composerHint();
  // A passages-only app answers with records, never with a model, so the composer must
  // not promise a written answer. Say what the button does.
  if (S.cfg.preview_only) {
    const label = "Search records";
    for (const [sel, attr] of [["#send", "aria-label"], ["#q", "aria-label"], ["#q", "placeholder"]]) { const node = $(sel); if (node) node.setAttribute(attr, attr === "placeholder" ? label + " in this app" : label); }
    const send = $("#send"); if (send) send.title = "Search the saved records";
  }
  const d = document.querySelector(".cmeta span:last-child"); if (d) d.textContent = TV("txt_disclaimer") || "Check the source before relying on it.";
  $("#sideTitle").textContent = TV("txt_sidebar") || "Chats";
}
function applyIcons() {
  for (const [id, key, name] of [["#send", "emoji_send", "send"], ["#upload", "emoji_attach", "clip"], ["#tempBtn", "emoji_temp", "temp"]]) {
    const b = $(id); if (!b) continue; const e = TV(key); if (id === "#send" && S.busy) continue; b.classList.remove("emo-bounce","emo-pulse","emo-wiggle");if(e&&["bounce","pulse","wiggle"].includes(TV(key+"_motion")))b.classList.add("emo-"+TV(key+"_motion"));const supported=e&&(CCEmoji.assets[e]||CCEmoji.staticAssets[e]||CCEmoji.staticAssets[e+"\ufe0f"]);b.replaceChildren(supported ? CCEmoji.node(e,TV(key+"_animated"),"",["calm","none"].includes(TV("motion"))) : svg(name));
  }
}
function updatePreviewAvatars() {
  for(const kind of ["bot","you"]){
    const key=kind==="bot"?"emoji_bot":"emoji_you",emoji=TV(key);
    document.querySelectorAll(".row>.av."+kind).forEach(node=>{
      const signature=JSON.stringify([emoji,TV(key+"_animated"),TV("motion")]);
      if(node.dataset.iconValue===signature)return;node.dataset.iconValue=signature;
      node.classList.toggle("emo",!!emoji);
      node.replaceChildren(emoji?CCEmoji.node(emoji,TV(key+"_animated"),"",["calm","none"].includes(TV("motion"))):document.createTextNode(kind==="bot"?(TV("txt_title")||S.cfg.app.title||"AI").replace(/[^A-Za-z]/g,"").slice(0,2):"You"));
    });
  }
}
function pvBottom() { const t = $("#thread"); if (t) { t.style.scrollBehavior = "auto"; t.scrollTop = 0; } }
function previewMode() {
  let demoAnimation=null;window.ccStopPreviewMotion=()=>{if(demoAnimation){demoAnimation.cancel();demoAnimation=null}};window.ccPreviewMotion=(t)=>{window.ccStopPreviewMotion();const node=[...document.querySelectorAll('.row:not(.u)')].at(-1);if(!node)return;if(matchMedia('(prefers-reduced-motion:reduce)').matches||['calm','none'].includes(t.motion)||t.entrance==='none')return;const frames=t.entrance==='slide'?[{opacity:0,transform:'translateY(18px)'},{opacity:1,transform:'none'}]:t.entrance==='pop'?[{opacity:0,transform:'scale(.94)'},{opacity:1,transform:'none'}]:[{opacity:0},{opacity:1}];demoAnimation=node.animate(frames,{duration:(t.motion==='subtle'?180:420)*100/t.speed,easing:'ease-out'})};
  document.querySelectorAll("input,textarea,select,button").forEach(control => { control.disabled=true; control.tabIndex=-1; });
  for (const id of ["q", "send", "menu", "sideClose", "jump"]) { const n = document.getElementById(id); if (n) { n.disabled = false; n.tabIndex = 0; } }
  $("#q").placeholder = TV("txt_placeholder") || "Ask a sample question";
  $("#q").value="";
  // The empty draft hides the send button, so the icons sample could never show it.
  { const s = $("#send"); if (s) { s.hidden = false; s.classList.remove("idle"); } }
  document.documentElement.classList.add("preview");
  S.turns = [{ id: "p1", chat: "p", question: "How will answers look in this app?", answer: "This is a sample answer with a source citation [1].\n\nAdjust the appearance on the left to see it here. This preview does not contact your model or sources.", evidence: [{ n: 1, title: "Sample source for visual preview", text: "Preview sample only, not a retrieved document." }], ledger: [], seconds: 0 }];
  S.chat = "p"; drawThread(); pvBottom(); $("#chatTitle").textContent = "Sample conversation";
  const list = $("#list"); list.replaceChildren(...["Sample conversation", "Another conversation"].map((t, i) => el("div", { class: "item" + (i ? "" : " on") }, el("span", { text: t }))));
  const previewCopy = () => JSON.stringify(["txt_title","txt_tagline","txt_examples","logo"].map(TV));
  let lastCopy = previewCopy();
  window.addEventListener("message", (e) => { if (e.origin === location.origin && e.data && e.data.ccTheme) {
    if(["calm","none"].includes(TV("motion"))||matchMedia("(prefers-reduced-motion:reduce)").matches)window.ccStopPreviewMotion();
    const thread = $("#thread"), scroll = thread.scrollTop, copy = previewCopy();
    applyWording(); applyIcons(); updatePreviewAvatars();
    if (copy !== lastCopy) { drawThread(); thread.scrollTop = scroll; lastCopy = copy; }
    $("#q").placeholder = TV("txt_placeholder") || "Ask a sample question"; $("#chatTitle").textContent = "Sample conversation";
  } });
}
function tour(replay=false) {
  CCTour.chat(replay, () => $("#q").focus());
}
$("#chatGuide")?.addEventListener("click", () => tour(true));

})();

document.getElementById("sideClose")?.addEventListener("click", () => document.getElementById("app").classList.remove("menu-open"));
(() => { const c = document.querySelector(".composer"); if (!c) return; const set = () => document.documentElement.style.setProperty("--composer-h", Math.ceil(c.getBoundingClientRect().height + (window.innerHeight - c.getBoundingClientRect().bottom)) + "px"); set(); window.addEventListener("resize", set); if (window.ResizeObserver) new ResizeObserver(set).observe(c); })();


// if saving is not possible (disk full, read-only folder) the server keeps answering; say so once
try { fetch("/api/health").then((r) => r.json()).then((h) => { if (h && h.degraded && typeof toast === "function") toast(h.degraded); }).catch(() => {}); } catch (e) { /* notice only */ }
